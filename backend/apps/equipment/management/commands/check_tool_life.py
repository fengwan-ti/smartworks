"""按刀具寿命扫描并自动开换刀工单（W7 的「告警与换刀工单闭环」）。

闭环长什么样：
    状态流水累计运行小时 → 超过额定寿命 → 开预防性换刀工单(priority=2)
    → 指派 → 维修中 → 完工 → 回填 last_tool_change_at → 寿命重新计时

幂等：同一台设备已有未完成的换刀工单时不会重复开。

用法：
    python manage.py check_tool_life --init          # 先给 8 台设备配寿命（只补没配的）
    python manage.py check_tool_life                 # 扫描并自动开单
    python manage.py check_tool_life --dry-run       # 只看会不会超，不开单
    python manage.py check_tool_life --equipment EQ-CNC-01
    python manage.py check_tool_life --reset         # 清掉本命令开的换刀工单与计时起点

寿命取值说明（写进报告时要注明是估计值）：
    硬质合金车刀/铣刀按 8 小时班折算，粗加工取 30~60 h；
    砂轮按修整周期，取 120 h；清洗机不切削，不跟踪（0）。
    这些是**工程估计**，不是实测磨损曲线。真实产线要用刀具磨损传感器或
    按加工件数记账，第一代先按运行小时近似。
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.equipment import services
from apps.equipment.models import Equipment, MaintenanceOrder

# 设备编码前缀 → 额定寿命（小时）。0 = 不跟踪
# 注意：实际编码是 EQ-DB-01（去毛刺台），不是 EQ-DEBURR——前缀按库里真实的写
TOOL_LIFE = {
    'EQ-CNC': Decimal('80.00'),     # 数控车床，车刀
    'EQ-MC': Decimal('75.00'),      # 加工中心，铣刀
    'EQ-GR': Decimal('200.00'),     # 磨床，砂轮（按修整周期，不是磨粒寿命）
    'EQ-DR': Decimal('60.00'),      # 钻床，钻头
    'EQ-CL': Decimal('0'),          # 清洗机，不切削
    'EQ-DB': Decimal('0'),          # 去毛刺台，人工辅助
}
DEFAULT_LIFE = Decimal('80.00')


class Command(BaseCommand):
    help = '按刀具寿命扫描设备，到点自动开预防性换刀工单'

    def add_arguments(self, parser):
        parser.add_argument('--equipment', default='', help='只处理指定设备编码')
        parser.add_argument('--init', action='store_true', help='先给未配置的设备写入寿命')
        parser.add_argument('--dry-run', action='store_true', help='只检查不开单')
        parser.add_argument('--reset', action='store_true', help='清掉换刀工单与计时起点')

    def handle(self, *args, **options):
        if options['init']:
            self._init()

        if options['reset']:
            self._reset(options['equipment'])
            # reset 只负责清理，不顺手开单——否则「重置」完立刻又多一张，没法从干净状态演示
            return

        result = services.scan_tool_life(
            options['equipment'] or None,
            auto_ticket=not options['dry_run'],
        )

        if result['checked'] == 0:
            self.stdout.write(self.style.WARNING(
                '没有配置刀具寿命的设备。先跑：manage.py check_tool_life --init'))
            return

        self.stdout.write(f'\n扫描 {result["checked"]} 台 | 超寿命 {result["overdue"]} 台 '
                          f'| 新开工单 {result["created"]} 张\n')
        self.stdout.write(f'{"设备":<14}{"额定":>7}{"已用":>8}{"剩余":>8}{"使用率":>8}  状态')
        for row in result['rows']:
            if not row['tracked']:
                continue
            flag = '超寿命' if row['overdue'] else ''
            if row['created']:
                flag = '超寿命 → 已开单'
            elif row['order_code'] and row['overdue']:
                flag = f'超寿命 → 已有 {row["order_code"]}'
            self.stdout.write(
                f'{row["equipment_code"]:<14}'
                f'{row["life_hours"]:>7.1f}'
                f'{row["used_hours"]:>8.1f}'
                f'{row["remaining_hours"]:>8.1f}'
                f'{row["usage_ratio"] * 100:>7.1f}%  {flag}'
            )

    # ------------------------------------------------------------------
    def _init(self):
        updated = 0
        for eq in Equipment.objects.filter(is_active=True):
            life = DEFAULT_LIFE
            for prefix, value in TOOL_LIFE.items():
                if eq.code.startswith(prefix):
                    life = value
                    break
            eq.tool_life_hours = life
            eq.save(update_fields=['tool_life_hours', 'updated_at'])
            updated += 1
            self.stdout.write(f'  {eq.code:<14}{eq.name:<10} 寿命 {life} h')
        self.stdout.write(self.style.SUCCESS(f'已配置 {updated} 台设备的刀具寿命'))

    def _reset(self, equipment_code=''):
        qs = MaintenanceOrder.objects.filter(is_tool_change=True)
        if equipment_code:
            qs = qs.filter(equipment__code=equipment_code)
        n = qs.count()
        qs.delete()
        eqs = Equipment.objects.filter(is_active=True)
        if equipment_code:
            eqs = eqs.filter(code=equipment_code)
        eqs.update(last_tool_change_at=None)
        self.stdout.write(f'已清理换刀工单 {n} 张，并重置计时起点')
