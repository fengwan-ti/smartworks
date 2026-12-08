# -*- coding: utf-8 -*-
"""敏感性分析升级：龙卷风图 / 蒙特卡洛 / 多因素实验。

当前 `changeover_sensitivity` 只做单因素（换型）三档；本命令在同一张 MPS 上
支持三类更完整的分析：

1. tornado    ：换型、标准工时、需求分别 ±20%，按 makespan 摆幅排序；
2. monte_carlo：三个因素按三角分布抽样，输出 makespan 的 P10/P50/P90；
3. factorial  ：2×2×2 全因子实验，输出主效应，观察因素组合。

所有排产在同一个事务里执行，最后整体回滚，不污染演示数据。

用法：
    python manage.py sensitivity_analysis --date 2026-11-23 --mode tornado
    python manage.py sensitivity_analysis --date 2026-11-23 --mode monte_carlo --runs 100
    python manage.py sensitivity_analysis --date 2026-11-23 --mode factorial
"""
import json
import random
import statistics
from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.order.models import Mps
from apps.order.services import mps_from_orders
from apps.planning import services


class Command(BaseCommand):
    help = '敏感性分析：tornado / monte_carlo / factorial'

    def add_arguments(self, parser):
        parser.add_argument('--mps', type=int, default=None)
        parser.add_argument('--date', default=None)
        parser.add_argument('--mode', default='tornado',
                            choices=['tornado', 'monte_carlo', 'factorial'])
        parser.add_argument('--runs', type=int, default=100)
        parser.add_argument('--seed', type=int, default=42)

    def handle(self, *args, **options):
        with transaction.atomic():
            if options['mps']:
                mps = Mps.objects.get(pk=options['mps'])
            else:
                d = date.fromisoformat(options['date']) if options['date'] else date.today()
                mps = mps_from_orders(d)
            self.stdout.write(f'MPS: {mps.code}（{mps.items.count()} 个产品）')
            data = {
                'tornado': self.tornado,
                'monte_carlo': self.monte_carlo,
                'factorial': self.factorial,
            }[options['mode']](mps, options)
            transaction.set_rollback(True)

        self.stdout.write('')
        self.stdout.write(json.dumps(data, ensure_ascii=False, indent=2))

    def _run(self, mps, **kwargs):
        plan = services.run_schedule(mps.id, solver='rule', **kwargs)
        kpi = dict(plan.kpi)
        return {
            'makespan_h': float(kpi.get('makespan_hours') or 0),
            'on_time': float(kpi.get('on_time_rate') or 0),
            'changeover': int(kpi.get('changeover_count') or 0),
        }

    def tornado(self, mps, options):
        base = self._run(mps)
        factors = [
            ('换型时间', 'changeover_scale', 0.8, 1.2),
            ('标准工时', 'std_hours_scale', 0.8, 1.2),
            ('需求数量', 'demand_scale', 0.8, 1.2),
        ]
        rows = []
        for name, key, low, high in factors:
            lo = self._run(mps, **{key: low})
            hi = self._run(mps, **{key: high})
            swing = abs(hi['makespan_h'] - lo['makespan_h'])
            rows.append({
                'factor': name, 'low': low, 'high': high,
                'makespan_low': lo['makespan_h'],
                'makespan_high': hi['makespan_h'],
                'swing_h': round(swing, 2),
                'swing_pct': round(swing / base['makespan_h'] * 100, 2) if base['makespan_h'] else 0,
            })
        rows.sort(key=lambda r: r['swing_h'], reverse=True)
        return {'mode': 'tornado', 'baseline': base, 'rows': rows}

    def monte_carlo(self, mps, options):
        rng = random.Random(options['seed'])
        runs = max(10, min(int(options['runs']), 1000))
        base = self._run(mps)
        rows = []
        for _ in range(runs):
            # 三角分布：low/mode/high；比均匀分布更符合“估算值”的直觉
            co = rng.triangular(0.5, 1.0, 1.5)
            hours = rng.triangular(0.8, 1.0, 1.2)
            demand = rng.triangular(0.8, 1.0, 1.2)
            rows.append(self._run(
                mps, changeover_scale=co, std_hours_scale=hours,
                demand_scale=demand))
        makespans = sorted(r['makespan_h'] for r in rows)
        n = len(makespans)

        def pct(p):
            idx = min(n - 1, max(0, int(round((p / 100) * (n - 1)))))
            return round(makespans[idx], 2)

        return {
            'mode': 'monte_carlo', 'baseline': base, 'runs': runs,
            'seed': options['seed'],
            'makespan': {
                'min': round(makespans[0], 2),
                'p10': pct(10), 'p50': pct(50), 'p90': pct(90),
                'max': round(makespans[-1], 2),
                'mean': round(statistics.mean(makespans), 2),
                'stdev': round(statistics.pstdev(makespans), 2),
            },
            'on_time_mean': round(statistics.mean(r['on_time'] for r in rows), 2),
        }

    def factorial(self, mps, options):
        base = self._run(mps)
        levels = {
            'changeover_scale': (0.8, 1.2),
            'std_hours_scale': (0.9, 1.1),
            'demand_scale': (0.9, 1.1),
        }
        rows = []
        for co in levels['changeover_scale']:
            for hours in levels['std_hours_scale']:
                for demand in levels['demand_scale']:
                    r = self._run(
                        mps, changeover_scale=co, std_hours_scale=hours,
                        demand_scale=demand)
                    rows.append({
                        'changeover_scale': co, 'std_hours_scale': hours,
                        'demand_scale': demand, **r,
                    })

        effects = {}
        for key, (low, high) in levels.items():
            lo = [r['makespan_h'] for r in rows if r[key] == low]
            hi = [r['makespan_h'] for r in rows if r[key] == high]
            effects[key] = round(statistics.mean(hi) - statistics.mean(lo), 2)
        return {
            'mode': 'factorial', 'baseline': base,
            'levels': levels, 'rows': rows, 'main_effects_h': effects,
        }

