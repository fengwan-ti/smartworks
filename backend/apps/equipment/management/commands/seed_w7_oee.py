"""生成 W7 的 OEE 演示数据：运行状态流水 + 报工 + OEE 日记录。

为什么要这个命令：
    中期答辩被问到的一件事是「演示数据规模不足，看板数值偏小」。
    OEE 页如果打开是一片 0，看起来像功能没做完；实际是没数据。
    这个命令一次把「状态流水 → 报工 → OEE」整条链路的数据补齐，
    并且**链路是通的**：OEE 的产量不是硬写进去的，是从报工表摊过来的。

用法：
    python manage.py seed_w7_oee                  # 最近 7 天，8 台设备
    python manage.py seed_w7_oee --days 14
    python manage.py seed_w7_oee --reset           # 先清掉本命令生成的数据再重来
    python manage.py seed_w7_oee --equipment EQ-CNC-01   # 只做一台

数据模型（为什么这么造）：
    每个班次 8:00-20:00 共 720 分钟，按「运行 → 换型 → 运行 → 故障 → 运行」排，
    四类时间的比例因设备而异（老机床故障多、清洗机换型少），
    这样 OEE 页的设备对比才有高低差，不是一排完全相同的条。

        run    420~600 分钟
        setup   20~60 分钟（换型）
        down    0~120 分钟（故障）
        idle    0~90 分钟（待料）

可重复执行：同一天同一设备的状态流水与 OEE 记录会被覆盖，不会翻倍。
"""
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.equipment import services
from apps.equipment.constants import EquipmentRunStatus, StopReason
from apps.equipment.models import Equipment, EquipmentStatusLog, OeeRecord
from apps.production.models import WorkReport

# 每台设备的「性格」：故障倾向、换型倾向、待料倾向（0~1，越大越差）
# 键是设备编码前缀，按**从长到短**匹配（EQ-MC 比 EQ-M 更具体，别写反）
EQUIPMENT_PROFILE = {
    'EQ-CNC':    {'down': 0.55, 'setup': 0.45, 'idle': 0.30, 'perf': 0.72},
    'EQ-GR':     {'down': 0.40, 'setup': 0.35, 'idle': 0.25, 'perf': 0.80},
    'EQ-DR':     {'down': 0.30, 'setup': 0.30, 'idle': 0.35, 'perf': 0.86},
    'EQ-MC':     {'down': 0.45, 'setup': 0.50, 'idle': 0.20, 'perf': 0.76},
    'EQ-CL':     {'down': 0.15, 'setup': 0.15, 'idle': 0.40, 'perf': 0.90},
    'EQ-DEBURR': {'down': 0.10, 'setup': 0.10, 'idle': 0.50, 'perf': 0.80},
}
DEFAULT_PROFILE = {'down': 0.35, 'setup': 0.35, 'idle': 0.30, 'perf': 0.80}


class Command(BaseCommand):
    help = '生成 W7 的 OEE 演示数据（状态流水 + 报工 + OEE 日记录）'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=7, help='生成最近几天，默认 7')
        parser.add_argument('--equipment', default='', help='只处理指定设备编码')
        parser.add_argument('--reset', action='store_true', help='先删除这些天已有的流水与记录')
        parser.add_argument('--seed', type=int, default=20261130, help='随机种子，保证可复现')

    def handle(self, *args, **options):
        random.seed(options['seed'])
        days = max(1, min(int(options['days']), 60))
        today = timezone.localdate()

        qs = Equipment.objects.filter(is_active=True, oee_excluded=False)
        if options['equipment']:
            qs = qs.filter(code=options['equipment'])
        equipments = list(qs)
        if not equipments:
            self.stdout.write(self.style.ERROR('没有可用设备，先跑 seed_equipments'))
            return

        dates = [today - timedelta(days=i) for i in range(days)][::-1]

        if options['reset']:
            with transaction.atomic():
                logs = EquipmentStatusLog.objects.filter(
                    equipment__in=equipments,
                    started_at__date__gte=dates[0], started_at__date__lte=dates[-1],
                ).delete()
                recs = OeeRecord.objects.filter(
                    equipment__in=equipments,
                    stat_date__gte=dates[0], stat_date__lte=dates[-1],
                ).delete()
            self.stdout.write(f'已清理：流水 {logs[0]} 条 / OEE 记录 {recs[0]} 条')

        total_logs = 0
        total_reports = 0
        produced = {}                 # (equipment, date) -> (output, good)
        for date in dates:
            for eq in equipments:
                n_log, n_rep, out_qty, good_qty = self._one_day(eq, date)
                total_logs += n_log
                total_reports += n_rep
                produced[(eq.id, date)] = (out_qty, good_qty)

        # 全部造完再统一算 OEE
        # 产量**显式传入**，不走 allocate_day_output 的分摊：
        # 演示数据是「按产能×性能系数」人造的，如果让它假装成从报工摊过来，
        # 同一种工序有多台设备时总量会翻倍（每台都造了一条报工），P 直接冲到 130%。
        # 分摊路径（allocate_day_output）仍然保留给真实数据用，两边的口径写在函数注释里。
        records = 0
        for date in dates:
            for eq in equipments:
                out_qty, good_qty = produced[(eq.id, date)]
                services.build_oee_record(
                    eq, date, output_qty=out_qty, good_qty=good_qty, save=True,
                    qty_source='DEMO_SEED')
                records += 1

        summary = services.oee_summary(dates[-1], days=days)
        self.stdout.write(self.style.SUCCESS(
            f'\n完成：{len(equipments)} 台 × {days} 天'
            f' | 状态流水 {total_logs} 条 | 报工 {total_reports} 条 | OEE 记录 {records} 条'
        ))
        self.stdout.write(f'区间 {summary["date_from"]} ~ {summary["date_to"]}'
                          f' | 时间加权整体 OEE = {summary["overall_oee"]:.2%}')
        self.stdout.write('逐设备（区间平均）：')
        by_eq = {}
        for row in summary['rows']:
            by_eq.setdefault(row['equipment_code'], []).append(row)
        for code, rows in sorted(by_eq.items(), key=lambda kv: -_avg(kv[1], 'oee')):
            name = rows[0]['equipment_name']
            self.stdout.write(
                f'  {code:<12} {name:<10} '
                f'OEE {_avg(rows, "oee"):.1%}  '
                f'A {_avg(rows, "availability"):.1%}  '
                f'P {_avg(rows, "performance"):.1%}  '
                f'Q {_avg(rows, "quality"):.1%}'
            )

    # ------------------------------------------------------------------
    def _one_day(self, eq, date):
        """造一台设备一天：先写状态流水，再写报工（报工决定产量）。"""
        profile = DEFAULT_PROFILE
        for prefix, cfg in EQUIPMENT_PROFILE.items():
            if eq.code.startswith(prefix):
                profile = cfg
                break

        EquipmentStatusLog.objects.filter(equipment=eq, started_at__date=date).delete()

        tz = timezone.get_current_timezone()
        shift_start = timezone.make_aware(datetime.combine(date, time(8, 0)), tz)
        shift_minutes = 720                      # 8:00 - 20:00

        # 今天只造到「现在」为止：造到 20:00 会出现未来时间的运行流水，
        # OEE 里凭空多出几小时，换刀计时也会算到未来去
        now = timezone.now()
        if now <= shift_start:
            return 0, 0, Decimal('0'), Decimal('0')
        elapsed = int((now - shift_start).total_seconds() // 60)
        shift_minutes = min(shift_minutes, elapsed)
        # 门槛放到 15 分钟：早班刚开始就演示的场合（8:10 打开页面），
        # 原来卡 60 分钟会让「今天」整天没有数据，页面一片 0.0%，像功能坏了。
        if shift_minutes < 15:
            return 0, 0, Decimal('0'), Decimal('0')

        # 四段时长：先定份额，再换算成分钟，最后补到 720
        down = int(shift_minutes * random.uniform(0, 0.16) * profile['down'] / 0.55)
        setup = int(shift_minutes * random.uniform(0, 0.10) * profile['setup'] / 0.5)
        idle = int(shift_minutes * random.uniform(0, 0.12) * profile['idle'] / 0.5)
        run = shift_minutes - down - setup - idle

        blocks = []
        if setup:
            blocks.append((EquipmentRunStatus.SETUP, StopReason.CHANGEOVER, setup))
        if down:
            blocks.append((EquipmentRunStatus.DOWN, StopReason.FAULT, down))
        if idle:
            blocks.append((EquipmentRunStatus.IDLE, StopReason.MATERIAL, idle))
        # 运行拆成若干段插进去，看起来像真实的一天，而不是「先干 8 小时再坏」
        pieces = random.choice([1, 2, 2, 3])
        base = run // pieces
        run_blocks = [(EquipmentRunStatus.RUN, '', base)] * pieces
        run_blocks[-1] = (EquipmentRunStatus.RUN, '', run - base * (pieces - 1))

        seq = list(run_blocks)
        for blk in blocks:
            seq.insert(random.randint(0, len(seq)), blk)

        cursor = shift_start
        n_log = 0
        for status, reason, minutes in seq:
            if minutes <= 0:
                continue
            end = cursor + timedelta(minutes=minutes)
            EquipmentStatusLog.objects.create(
                equipment=eq, run_status=status, stop_reason=reason,
                started_at=cursor, ended_at=end, duration_minutes=minutes,
                source='sensor',
            )
            cursor = end
            n_log += 1

        # 报工：产量 = 运行时长 × 产能 × 性能系数，良品率 92%~99%
        # 产能必须和 build_oee_record 取同一个口径（能力表里最大的那个），
        # 否则「造数用 30 件/时、算 OEE 用 20 件/时」，P 会算出 150% 这种假象。
        caps = list(eq.capabilities.filter(is_active=True))
        if not caps:
            return n_log, 0, Decimal('0'), Decimal('0')
        cap = max(caps, key=lambda c: float(c.capacity_per_hour or 0))
        hourly = float(cap.capacity_per_hour or 0)
        if hourly <= 0:
            return n_log, 0, Decimal('0'), Decimal('0')

        output = run / 60.0 * hourly * profile['perf'] * random.uniform(0.92, 1.0)
        good = output * random.uniform(0.92, 0.995)
        WorkReport.objects.filter(
            code__startswith=f'DEMO-OEE-{date:%Y%m%d}-{eq.code}').delete()
        WorkReport.objects.create(
            code=f'DEMO-OEE-{date:%Y%m%d}-{eq.code}'[:32],
            name=f'OEE 演示报工 {eq.name}',
            step_type=cap.step_type,
            good_qty=Decimal(str(round(good, 3))),
            defect_qty=Decimal(str(round(output - good, 3))),
            work_hours=Decimal(str(round(run / 60.0, 2))),
            start_time=shift_start,
            end_time=shift_start + timedelta(minutes=run),
            status='normal',
        )
        return n_log, 1, Decimal(str(round(output, 3))), Decimal(str(round(good, 3)))


def _avg(rows, field):
    if not rows:
        return 0.0
    return sum(float(r[field]) for r in rows) / len(rows)
