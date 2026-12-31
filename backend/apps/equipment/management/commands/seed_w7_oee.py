"""生成 W7 的 OEE 演示数据：运行状态流水 + 报工 + OEE 日记录。

为什么要这个命令：
    中期答辩被问到的一件事是「演示数据规模不足，看板数值偏小」。
    OEE 页如果打开是一片 0，看起来像功能没做完；实际是没数据。
    每台设备单独生成带标记的演示流水和报工。快照取该报工的良品与不良数量。

用法：
    python manage.py seed_w7_oee                  # 最近 7 天，计入 OEE 的设备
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

同设备同日已有业务数据或来源不明的历史流水时，保留原数据并提示跳过。
"""
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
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
        parser.add_argument('--reset', action='store_true', help='重建本命令生成的演示记录，保留业务数据')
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

        total_logs = 0
        total_reports = 0
        records = 0
        for date in dates:
            protected = self._reported_equipment(date)
            for eq in equipments:
                result = self._seed_day(eq, date, protected, options['reset'])
                if result is None:
                    continue
                n_log, n_rep = result
                total_logs += n_log
                total_reports += n_rep
                records += 1

        summary = services.oee_summary(dates[-1], days=days)
        self.stdout.write(self.style.SUCCESS(
            f'\n完成：{len(equipments)} 台 × {days} 天'
            f' | 状态流水 {total_logs} 条 | 报工 {total_reports} 条 | OEE 记录 {records} 条'
        ))
        self.stdout.write(f'全库区间（含保留记录） {summary["date_from"]} ~ {summary["date_to"]}'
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

    def _reported_equipment(self, date):
        """保护真实报工所指设备。无设备归属时保护能分摊该工序的全部设备。"""
        from apps.equipment.models import EquipmentCapability

        reports = services._day_reports(date).exclude(
            code__startswith='DEMO-OEE-', work_order_id__isnull=True)
        operations = services._operation_equipment_map(reports)
        ids, steps = set(), set()
        for wo, seq, step in reports.values_list('work_order_id', 'operation_seq', 'step_type'):
            op = operations.get((wo, seq))
            if op and op['is_equipment_free']:
                continue
            if op and op['equipment_id']:
                ids.add(op['equipment_id'])
            else:
                steps.add(step)
        ids.update(EquipmentCapability.objects.filter(
            step_type__in=steps, is_active=True).values_list('equipment_id', flat=True))
        return ids

    @transaction.atomic
    def _seed_day(self, eq, date, protected, reset):
        start, end = services._day_window(date)
        logs = EquipmentStatusLog.objects.filter(equipment=eq, started_at__lt=end).filter(
            Q(ended_at__isnull=True) | Q(ended_at__gt=start))
        records = OeeRecord.objects.filter(equipment=eq, stat_date=date)
        reports = WorkReport.objects.filter(code=services.oee_demo_code(eq, date))
        marker = dict(source='demo_seed', remark='seed_w7_oee')
        report_marker = dict(remark='seed_w7_oee', work_order_id__isnull=True)
        if (eq.pk in protected or logs.exclude(**marker).exists()
                or records.exclude(qty_source='DEMO_SEED').exists()
                or reports.exclude(**report_marker).exists()):
            self.stdout.write(self.style.WARNING(
                f'跳过 {eq.code} {date}，已保留业务数据或未标记的历史记录。'))
            return None

        logs.filter(**marker).delete()
        reports.filter(**report_marker).delete()
        if reset:
            records.filter(qty_source='DEMO_SEED').delete()
        n_log, n_rep, output, good = self._one_day(eq, date)
        services.build_oee_record(eq, date, output_qty=output, good_qty=good,
                                  qty_source='DEMO_SEED')
        return n_log, n_rep

    def _one_day(self, eq, date):
        """造一台设备一天：先写状态流水，再写报工（报工决定产量）。"""
        profile = DEFAULT_PROFILE
        for prefix, cfg in EQUIPMENT_PROFILE.items():
            if eq.code.startswith(prefix):
                profile = cfg
                break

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
                source='demo_seed', remark='seed_w7_oee',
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
        report = WorkReport.objects.create(
            code=services.oee_demo_code(eq, date),
            name=f'OEE 演示报工 {eq.name}'[:64], remark='seed_w7_oee',
            step_type=cap.step_type,
            good_qty=Decimal(str(round(good, 3))),
            defect_qty=Decimal(str(round(output - good, 3))),
            work_hours=Decimal(str(round(run / 60.0, 2))),
            start_time=shift_start,
            end_time=shift_start + timedelta(minutes=run),
            status='normal',
        )
        return n_log, 1, report.good_qty + report.defect_qty, report.good_qty


def _avg(rows, field):
    if not rows:
        return 0.0
    return sum(float(r[field]) for r in rows) / len(rows)
