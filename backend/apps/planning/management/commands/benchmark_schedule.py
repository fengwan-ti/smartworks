# -*- coding: utf-8 -*-
"""对比规则排产与 CP-SAT 优化排产。

用法：
    python manage.py benchmark_schedule --mps 2 --time-limit 10
    python manage.py benchmark_schedule --date 2026-11-23 --time-limit 10

输出：rule / cpsat 的 makespan、准时率、换型次数、设备数、求解状态、耗时。
"""
import json
import time
from datetime import date

from django.core.management.base import BaseCommand

from apps.order.models import Mps
from apps.order.services import mps_from_orders
from apps.planning import services
from apps.planning.optimization import validate_plan


class Command(BaseCommand):
    help = '对比规则排产与 OR-Tools CP-SAT 的 KPI（同一张 MPS）'

    def add_arguments(self, parser):
        parser.add_argument('--mps', type=int, default=None)
        parser.add_argument('--date', default=None, help='没有 --mps 时按该日期从已确认订单生成')
        parser.add_argument('--time-limit', type=int, default=10)

    def handle(self, *args, **options):
        if options['mps']:
            mps = Mps.objects.get(pk=options['mps'])
        else:
            d = date.fromisoformat(options['date']) if options['date'] else date.today()
            mps = mps_from_orders(d)
        self.stdout.write(f'MPS: {mps.code}（{mps.items.count()} 个产品）')

        t0 = time.perf_counter()
        rule = services.run_schedule(mps.id, solver='rule')
        rule_ms = (time.perf_counter() - t0) * 1000
        rule_kpi = dict(rule.kpi)
        rule_errors = validate_plan(rule)

        t0 = time.perf_counter()
        opt = services.run_schedule(
            mps.id, solver='cpsat', time_limit=options['time_limit'])
        opt_ms = (time.perf_counter() - t0) * 1000
        opt_kpi = dict(opt.kpi)
        opt_errors = validate_plan(opt)

        rows = [
            ('rule', rule_kpi, rule_ms, rule_errors),
            ('cpsat', opt_kpi, opt_ms, opt_errors),
        ]
        self.stdout.write('')
        self.stdout.write('| 求解器 | makespan(h) | 准时率 | 换型 | 设备 | 耗时(ms) | solver | 校验 |')
        self.stdout.write('|---|---|---|---|---|---|---|---|')
        for name, kpi, ms, errors in rows:
            self.stdout.write(
                f"| {name} | {kpi.get('makespan_hours')} | {kpi.get('on_time_rate')}% | "
                f"{kpi.get('changeover_count')} | {kpi.get('equipment_used')} | "
                f"{ms:.1f} | {kpi.get('solver', 'rule')} | {'OK' if not errors else 'FAIL'} |")
        self.stdout.write('')
        self.stdout.write('| 求解器 | 状态 | 目标值 | 下界 | solver用时(s) |')
        self.stdout.write('|---|---|---|---|---|')
        for name, kpi, ms, errors in rows:
            info = kpi.get('solver_info') or {}
            self.stdout.write(
                f"| {name} | {info.get('status', '-')} | {info.get('objective', '-')} | "
                f"{info.get('best_bound', '-')} | {info.get('wall_time_s', '-')} |")
        if rule_errors:
            self.stdout.write('rule errors: ' + '; '.join(rule_errors))
        if opt_errors:
            self.stdout.write('cpsat errors: ' + '; '.join(opt_errors))
        self.stdout.write('')
        self.stdout.write('JSON: ' + json.dumps(
            {'mps': mps.code, 'rule': rule_kpi, 'cpsat': opt_kpi},
            ensure_ascii=False,
        ))
