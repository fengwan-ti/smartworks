"""初始化系统基础数据：超级管理员、角色、菜单、数据字典。

用法： python manage.py init_core
可重复执行，不会重复创建。
"""
from django.core.management.base import BaseCommand

from apps.core.models import DataDict, Department, Menu, Position, Role, Shift, User

# 13 个岗位
POSITIONS = [
    ('PLANT_MGR', '厂长'),
    ('PROD_MGR', '生产经理'),
    ('PMC', '计划员'),
    ('ENGINEER', '工艺员'),
    ('DISPATCHER', '调度员'),
    ('TEAM_LEADER', '班组长'),
    ('OPERATOR', '操作工'),
    ('INSPECTOR', '质检员'),
    ('KEEPER', '仓管员'),
    ('MAINTAINER', '设备维护员'),
    ('BUYER', '采购员'),
    ('SALES', '销售'),
    ('ADMIN', '系统管理员'),
]

# 菜单：code, name, type, path, icon, sort, parent_code, permission_code
# permission_code 为空表示不单独控制（目录节点一般不放权限码）
MENUS = [
    ('dashboard', '工作台', 'menu', '/dashboard', 'HomeFilled', 1, None),
    ('system', '系统管理', 'dir', '/system', 'Setting', 90, None),
    ('system_user', '用户管理', 'menu', '/system/users', 'User', 91, 'system',
     'system:user'),
    ('system_role', '角色管理', 'menu', '/system/roles', 'Avatar', 92, 'system',
     'system:role'),
    ('system_menu', '菜单管理', 'menu', '/system/menus', 'Menu', 93, 'system'),
    ('system_dict', '数据字典', 'menu', '/system/dicts', 'Collection', 94, 'system'),
    ('system_log', '操作日志', 'menu', '/system/logs', 'Tickets', 95, 'system'),
    ('system_notify', '通知', 'menu', '/system/notifications',
     'Bell', 96, 'system'),
    # 人员技能（A 负责，B 的排产派工校验要用）
    ('planning', '计划管理', 'dir', '/planning', 'DataLine', 60, None, ''),
    # ---- 生产执行（C）。页面早就在仓库里，但一直没注册菜单，界面上看不见 ----
    ('production', '生产执行', 'dir', '/production', 'Operation', 65, None, ''),
    ('production_wip', '在制品看板', 'menu', '/production/wip',
     'Files', 66, 'production', 'production:wip'),
    ('production_report', '报工记录', 'menu', '/production/reports',
     'EditPen', 67, 'production', 'production:report'),
    ('production_mobile', '移动报工', 'menu', '/production/mobile-report',
     'Iphone', 68, 'production', 'production:mobile'),
    ('production_anomaly', '异常记录', 'menu', '/production/anomalies',
     'WarningFilled', 69, 'production', 'production:anomaly'),
    ('production_trace', '批次追溯', 'menu', '/production/traceability',
     'Connection', 70, 'production', 'production:trace'),

    # ---- 质量管理（C）。任务 4/5 的唯一界面入口就在这里 ----
    ('quality', '质量管理', 'dir', '/quality', 'Stamp', 72, None, ''),
    ('quality_vision', '视觉检测', 'menu', '/quality/vision',
     'Camera', 73, 'quality', 'quality:vision'),
    ('quality_inspection', '检验单', 'menu', '/quality/inspections',
     'DocumentChecked', 74, 'quality', 'quality:inspection'),
    ('quality_defect', '缺陷记录', 'menu', '/quality/defects',
     'CircleClose', 75, 'quality', 'quality:defect'),
    ('quality_spc', 'SPC 控制图', 'menu', '/quality/spc',
     'TrendCharts', 76, 'quality', 'quality:spc'),
    ('quality_standard', '质量标准', 'menu', '/quality/standards',
     'List', 77, 'quality', 'quality:standard'),

    ('planning_skill', '员工技能', 'menu', '/planning/skills',
     'UserFilled', 61, 'planning', 'planning:skill'),
    ('planning_schedule', '排产甘特', 'menu', '/planning/schedule',
     'Calendar', 62, 'planning', 'planning:schedule'),
    ('planning_board', '生产看板', 'menu', '/planning/dashboard',
     'Odometer', 63, 'planning', 'planning:board'),

    # ---- 订单管理（B）。前端页面早已实现，此前漏登记菜单，答辩点不到 ----
    ('order', '订单管理', 'dir', '/order', 'ShoppingCart', 40, None, ''),
    ('order_sales', '销售订单', 'menu', '/order/sales',
     'Tickets', 41, 'order', 'order:sales'),
    ('order_mps', '主生产计划', 'menu', '/order/mps',
     'Calendar', 42, 'order', 'order:mps'),
    ('order_forecast', '订单预测', 'menu', '/order/forecast',
     'TrendCharts', 43, 'order', 'order:forecast'),
    ('md', '主数据', 'dir', '/masterdata', 'Files', 10, None),
    ('md_product', '产品', 'menu', '/masterdata/products', 'Box', 11, 'md',
     'masterdata:product'),
    ('md_material', '物料', 'menu', '/masterdata/materials', 'Goods', 12, 'md',
     'masterdata:material'),
    ('md_workshop', '车间工位', 'menu', '/masterdata/workshops', 'OfficeBuilding', 13, 'md',
     'masterdata:workshop'),
    # 工艺配置（B 负责的模块，入口由 A 统一维护）
    ('process', '工艺配置', 'dir', '/process', 'SetUp', 20, None),
    ('process_template', '工序模板', 'menu', '/process/templates', 'Tickets', 21, 'process'),
    ('process_route', '工艺路线', 'menu', '/process/routes', 'Share', 22, 'process'),
    ('process_bom', 'BOM 管理', 'menu', '/process/boms', 'Document', 23, 'process'),
    ('process_changeover', '换型矩阵', 'menu', '/process/changeovers',
     'Refresh', 24, 'process'),

    # ---- 设备管理（D）----
    ('equipment', '设备管理', 'dir', '/equipment', 'Cpu', 30, None, ''),
    # D 的 W4 交付：告警页。元组按他给的原文，一字不改
    ('equipment_alarm', '设备告警', 'menu', '/equipment/alarms',
     'Warning', 33, 'equipment', 'equipment:alarm'),
    ('equipment_list', '设备台账', 'menu', '/equipment/list',
     'Monitor', 31, 'equipment', 'equipment:list'),
    ('equipment_monitor', '设备状态监测', 'menu', '/equipment/monitor',
     'Odometer', 32, 'equipment', 'equipment:monitor'),
    ('equipment_maintain', '维修工单', 'menu', '/equipment/maintain',
     'Tools', 33, 'equipment', 'equipment:maintain'),
    ('equipment_oee', 'OEE 分析', 'menu', '/equipment/oee',
     'TrendCharts', 34, 'equipment', 'equipment:oee'),

    # ---- 物流管理（D）----
    ('logistics', '物流管理', 'dir', '/logistics', 'Van', 40, None, ''),
    ('logistics_agv', 'AGV 台账', 'menu', '/logistics/agvs',
     'Files', 41, 'logistics', 'logistics:agv'),
    ('logistics_task', '搬运任务', 'menu', '/logistics/tasks',
     'Guide', 42, 'logistics', 'logistics:task'),
    ('logistics_dispatch', '调度工作台', 'menu', '/logistics/dispatch',
     'Operation', 43, 'logistics', 'logistics:dispatch'),
    # W6 的 AGV 地图动画（D）：调度方案下发后在这页回放走位
    ('logistics_agv_map', 'AGV 地图', 'menu', '/logistics/agv-map',
     'MapLocation', 45, 'logistics', 'logistics:agv-map'),
    # 任务 3 路径规划（A 负责的算法 + 页面，挂进 D 的物流管理目录）
    ('logistics_path', '路径规划', 'menu', '/logistics/path',
     'Position', 44, 'logistics', 'logistics:path'),

    # ---- 仓储管理（C 管原料、D 管成品；父菜单由 A 维护）----
    # code 与 path 一律与 C 的 seed_c_menus.py 对齐（2026-12-14 归一）：
    # 否则两边各插一套「同路径不同 code」的菜单，侧边栏会出现两条一样的入口。
    ('inventory', '仓储管理', 'dir', '/inventory', 'Box', 50, None, ''),
    ('inventory_warehouse', '仓库管理', 'menu', '/inventory/warehouses',
     'House', 51, 'inventory', 'inventory:warehouse'),
    ('inventory_location', '库位管理', 'menu', '/inventory/locations',
     'Grid', 52, 'inventory', 'inventory:location'),
    ('inventory_inbound', '入库单', 'menu', '/inventory/inbounds',
     'Download', 53, 'inventory', 'inventory:inbound'),
    ('inventory_outbound', '出库单', 'menu', '/inventory/outbounds',
     'Upload', 54, 'inventory', 'inventory:outbound'),
    # 库存台账：C 的页面是 /inventory/stock（她的 17 页之一），
    # 旧路径 /inventory/ledger 也是我早期那版，两套并存时以 C 的为准
    ('inventory_stock', '库存台账', 'menu', '/inventory/stock',
     'Notebook', 55, 'inventory', 'inventory:stock'),
    ('inventory_transaction', '出入库流水', 'menu', '/inventory/transactions',
     'Sort', 56, 'inventory', 'inventory:transaction'),
    # 盘点的旧路径是 stock-taking（单数），C 的页面是 stock-takings（复数）
    ('inventory_taking', '库存盘点', 'menu', '/inventory/stock-takings',
     'Finished', 57, 'inventory', 'inventory:taking'),
    ('inventory_finished_in', '成品入库', 'menu', '/inventory/finished-in',
     'Download', 58, 'inventory', 'inventory:finished-in'),
    ('inventory_aging', '库龄分析', 'menu', '/inventory/aging',
     'Calendar', 59, 'inventory', 'inventory:aging'),
]

# 旧的菜单 code -> 新 code（2026-12-14 与 C 的 seed_c_menus 对齐时改的名）
# 处理顺序很重要：先把库里旧 code 改名，再走 MENUS 的 upsert，
# 否则 get_or_create 会按新 code 再插一条，变成两套菜单。
LEGACY_MENU_CODES = {
    'inv_warehouse': 'inventory_warehouse',
    'inv_location': 'inventory_location',
    'inv_inbound': 'inventory_inbound',
    'inv_outbound': 'inventory_outbound',
    'inv_ledger': 'inventory_stock',
    'inv_txn': 'inventory_transaction',
    'inv_taking': 'inventory_taking',
}

DICTS = [
    ('work_order_status', 'draft', '草稿', 1),
    ('work_order_status', 'released', '已下达', 2),
    ('work_order_status', 'in_progress', '生产中', 3),
    ('work_order_status', 'paused', '已暂停', 4),
    ('work_order_status', 'completed', '已完成', 5),
    ('work_order_status', 'closed', '已关闭', 6),
    ('work_order_status', 'cancelled', '已取消', 7),
    ('anomaly_type', 'material', '缺料', 1),
    ('anomaly_type', 'equipment', '设备故障', 2),
    ('anomaly_type', 'quality', '质量异常', 3),
    ('anomaly_type', 'other', '其他', 4),
    ('equipment_status', 'normal', '正常', 1),
    ('equipment_status', 'wearing', '磨损', 2),
    ('equipment_status', 'abnormal', '异常', 3),
    # ---- step_type 工序类型（11 值，2026-11-04 冻结，见 api-contract 一·五节）----
    ('step_type', 'cutting', '下料', 1),
    ('step_type', 'rough_turning', '粗车', 2),
    ('step_type', 'finish_turning', '精车', 3),
    ('step_type', 'milling', '铣削', 4),
    ('step_type', 'slot_milling', '铣槽', 5),
    ('step_type', 'gear_milling', '铣齿', 6),
    ('step_type', 'drilling', '钻孔', 7),
    ('step_type', 'grinding', '磨外圆', 8),
    ('step_type', 'deburring', '去毛刺', 9),
    ('step_type', 'cleaning', '清洗', 10),
    ('step_type', 'inspection', '检验', 11),
    # ---- 工艺路线与 BOM 状态（B 的 A3 要求登记）----
    ('route_status', 'draft', '草稿', 1),
    ('route_status', 'active', '生效', 2),
    ('route_status', 'obsolete', '停用', 3),
    ('bom_status', 'draft', '草稿', 1),
    ('bom_status', 'active', '生效', 2),
    ('bom_status', 'obsolete', '停用', 3),
    ('changeover_source', 'standard', '标准值', 1),
    ('changeover_source', 'measured', '实测值', 2),
    ('changeover_source', 'estimated', '估算值', 3),
    ('changeover_source', 'imported', '外部导入', 4),
]


class Command(BaseCommand):
    help = '初始化系统基础数据（管理员、岗位、角色、菜单、字典）'

    def handle(self, *args, **options):
        dept, _ = Department.objects.get_or_create(code='PROD', defaults={'name': '生产部'})
        Department.objects.get_or_create(code='QA', defaults={'name': '质量部'})
        Department.objects.get_or_create(code='WH', defaults={'name': '仓储物流部'})

        positions = {}
        for code, name in POSITIONS:
            pos, _ = Position.objects.get_or_create(code=code, defaults={'name': name})
            positions[code] = pos

        Shift.objects.get_or_create(code='DAY', defaults={
            'name': '早班', 'start_time': '08:00', 'end_time': '16:00'})
        Shift.objects.get_or_create(code='MID', defaults={
            'name': '中班', 'start_time': '16:00', 'end_time': '00:00'})

        # 旧 code 先改名（幂等）：只在新 code 还不存在时改，避免覆盖已有记录
        renamed = 0
        for old_code, new_code in LEGACY_MENU_CODES.items():
            if (Menu.objects.filter(code=old_code).exists()
                    and not Menu.objects.filter(code=new_code).exists()):
                Menu.objects.filter(code=old_code).update(code=new_code)
                renamed += 1
        if renamed:
            self.stdout.write('  菜单 code 归一：改名 %d 条（与 C 的 seed_c_menus 对齐）'
                              % renamed)

        menu_map = {}
        for row in MENUS:
            code, name, mtype, path, icon, sort, parent = row[:7]
            perm = row[7] if len(row) > 7 else ''
            parent_obj = menu_map.get(parent)
            menu, created = Menu.objects.get_or_create(
                code=code,
                defaults={
                    'name': name, 'menu_type': mtype, 'path': path, 'icon': icon,
                    'sort': sort, 'parent': parent_obj,
                    'permission_code': perm,
                },
            )
            # 已存在的菜单也要跟着 MENUS 更新。
            # 为什么改这里：原来只补 permission_code，导致「改了 MENUS 里的 path
            # 却不生效，界面仍指向旧页面」—— 这类问题不报错，只是点进去白屏。
            if not created:
                changed = []
                for field, val in (('name', name), ('menu_type', mtype),
                                   ('path', path), ('icon', icon), ('sort', sort)):
                    if val not in (None, '') and getattr(menu, field) != val:
                        setattr(menu, field, val)
                        changed.append(field)
                if perm and menu.permission_code != perm:
                    menu.permission_code = perm
                    changed.append('permission_code')
                want_parent = parent_obj.id if parent_obj else None
                if menu.parent_id != want_parent:
                    menu.parent_id = want_parent
                    changed.append('parent')
                if changed:
                    menu.save(update_fields=changed)
                    self.stdout.write('  更新菜单 %-24s %s' % (code, ','.join(changed)))
            menu_map[code] = menu

        admin_role, _ = Role.objects.get_or_create(
            code='ADMIN', defaults={'name': '系统管理员', 'description': '拥有全部菜单'})
        admin_role.menus.set(Menu.objects.all())

        user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'name': '系统管理员',
                'employee_no': 'E0001',
                'department': dept,
                'position': positions['ADMIN'],
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            user.set_password('admin123')
            user.save()
            self.stdout.write(self.style.SUCCESS('已创建超级管理员 admin / admin123'))
        else:
            self.stdout.write('管理员已存在，跳过创建')
        user.roles.add(admin_role)

        for dict_type, code, name, sort in DICTS:
            DataDict.objects.get_or_create(
                dict_type=dict_type, dict_code=code,
                defaults={'dict_name': name, 'sort': sort},
            )

        self._seed_workstations()

        self.stdout.write(self.style.SUCCESS(
            f'初始化完成：岗位 {Position.objects.count()} 个，菜单 {Menu.objects.count()} 个，'
            f'字典 {DataDict.objects.count()} 条，工位 {self._ws_count()} 个'))

    def _ws_count(self):
        try:
            from apps.masterdata.models import Workstation
            return Workstation.objects.count()
        except Exception:                                      # noqa: BLE001
            return 0

    def _seed_workstations(self):
        """建车间与 12 个工位。

        为什么放进 init_core 而不是 init_demo：
          D 的 eq_equipment.workstation_id 要挂到这些工位上，
          W3 派生转序搬运任务要靠「上道工位 -> 下道工位」取起终点。
          init_core 是所有人都要跑的，放这里保证任何机器上都有工位数据。
        """
        from apps.masterdata.constants import WORKSHOPS, WORKSTATIONS
        from apps.masterdata.models import Workshop, Workstation

        workshop = None
        for code, name in WORKSHOPS:
            workshop, _ = Workshop.objects.get_or_create(
                code=code, defaults={'name': name})

        for code, name, node in WORKSTATIONS:
            Workstation.objects.update_or_create(
                code=code,
                defaults={'name': name, 'workshop': workshop, 'agv_load_point': node})
