"""看板聚合接口。

为什么单独做一个聚合接口，而不是前端发五次请求：
  1. 首页在答辩时是「第一眼」，五个请求任何一个慢或失败，页面就残一块。
     一个接口要么全成要么全失败，状态明确，也好排查。
  2. 前端不用知道数据分散在哪个应用里，模块调整时不用改前端。
  3. count 查询在服务端可以合并优化，前端拿不到这个能力。

设计取舍：第一代直接实时 count，不做缓存。
  数据量在几百行级别，一次请求 10 个 count 也就几毫秒；
  上缓存会引入"数字不准"的问题，演示时反而麻烦。
"""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import Notification, OperationLog, Role, User
from apps.core.services import build_menu_tree
from apps.equipment.models import (
    Alarm, Equipment, EquipmentCapability, MaintenanceOrder)
from apps.inventory.models import InboundOrder, OutboundOrder
from apps.logistics.models import Agv, RoadEdge, RoadNode, TransportTask
from apps.masterdata.models import Material, Product, ProductFamily, Workstation
from apps.order.models import Mps, SalesOrder
from apps.planning.models import EmployeeSkill, WorkOrder, WorkOrderOperation
from apps.quality.models import Inspection


def _count(fn):
    """安全 count：任何异常都返回 None，让调用方跳过这张卡片。

    为什么不用 try/except 包住整个 todo 计算：
      那样一张卡片出错会让整个『待办』区块消失，排查时看不出是哪张卡的锅。
      逐卡片兜住，坏一张只少一张。
    """
    try:
        return fn()
    except Exception:                                          # noqa: BLE001
        return None


# 角色 -> 待办卡片定义
# 每项：(key, 标题, 取数函数, 跳转路径, 级别)
#   级别 info 普通 / warning 该尽快处理 / danger 已在出问题
ROLE_CARDS = {
    'PLANNER': [
        ('wo_to_release', '待下达工单',
         lambda: WorkOrder.objects.filter(status='planned').count(),
         '/planning/schedule', 'warning'),
        ('mps_draft', '草稿主计划',
         lambda: Mps.objects.filter(status='draft').count(),
         '/order/mps', 'info'),
        ('so_to_confirm', '待确认订单',
         lambda: SalesOrder.objects.filter(status='draft').count(),
         '/order/sales', 'info'),
        ('wo_in_prod', '在制工单',
         lambda: WorkOrder.objects.filter(status='in_production').count(),
         '/planning/dashboard', 'info'),
    ],
    'OPERATOR': [
        ('op_pending', '待开工工序',
         lambda: WorkOrderOperation.objects.filter(status='pending').count(),
         '/production/wip', 'warning'),
        ('op_dispatched', '已派工未开工',
         lambda: WorkOrderOperation.objects.filter(status='dispatched').count(),
         '/production/wip', 'info'),
        ('op_running', '进行中工序',
         lambda: WorkOrderOperation.objects.filter(
             status='in_production').count(),
         '/production/reports', 'info'),
    ],
    'INSPECTOR': [
        ('qc_pending', '待检验单',
         lambda: Inspection.objects.filter(status='pending').count(),
         '/quality/inspections', 'warning'),
        ('qc_inspecting', '检验中',
         lambda: Inspection.objects.filter(status='inspecting').count(),
         '/quality/inspections', 'info'),
        ('qc_failed', '不合格单',
         lambda: Inspection.objects.filter(status='failed').count(),
         '/quality/defects', 'danger'),
    ],
    'WAREHOUSE': [
        ('inv_out_draft', '待确认领料单',
         lambda: OutboundOrder.objects.filter(status='draft').count(),
         '/inventory/outbounds', 'warning'),
        ('inv_in_draft', '待确认入库单',
         lambda: InboundOrder.objects.filter(status='draft').count(),
         '/inventory/inbounds', 'warning'),
        ('fin_draft', '待确认成品入库',
         lambda: __import__('apps.inventory.models_finished',
                            fromlist=['FinishedInbound']
                            ).FinishedInbound.objects.filter(
                                status='draft').count(),
         '/inventory/finished-in', 'info'),
        ('mat_low', '零结存物料',
         lambda: _materials_without_stock(),
         '/masterdata/materials', 'info'),
    ],
    'MAINTAINER': [
        ('eq_alarm_open', '未关闭告警',
         lambda: Alarm.objects.filter(status='open').count(),
         '/equipment/alarms', 'warning'),
        ('eq_alarm_critical', '严重告警',
         lambda: Alarm.objects.filter(status='open',
                                      level='critical').count(),
         '/equipment/alarms', 'danger'),
        ('mt_todo', '待处理维修单',
         lambda: MaintenanceOrder.objects.filter(
             status__in=('created', 'assigned')).count(),
         '/equipment/maintain', 'warning'),
        ('mt_repairing', '维修中',
         lambda: MaintenanceOrder.objects.filter(status='repairing').count(),
         '/equipment/maintain', 'info'),
    ],
    'SCHEDULER': [
        ('tt_pending', '待派车任务',
         lambda: TransportTask.objects.filter(status='pending').count(),
         '/logistics/tasks', 'warning'),
        ('agv_idle', '空闲 AGV',
         lambda: Agv.objects.filter(status='idle', is_active=True).count(),
         '/logistics/agvs', 'info'),
        ('tt_assigned', '已派车未执行',
         lambda: TransportTask.objects.filter(status='assigned').count(),
         '/logistics/tasks', 'info'),
    ],
    'ADMIN': [
        ('sys_users', '在用账号',
         lambda: User.objects.filter(is_active=True).count(),
         '/system/users', 'info'),
        ('sys_roles', '角色数',
         lambda: Role.objects.count(),
         '/system/roles', 'info'),
        ('sys_logs', '操作日志',
         lambda: OperationLog.objects.count(),
         '/system/logs', 'info'),
    ],
}


def _materials_without_stock():
    """零结存物料数：有批次流水但结余全部 <= 0 的启用物料 + 从没入过库的物料。

    写法说明：Batch.material 是外键，批次结余要按 StockTransaction 代数和算。
    数据量在百行级，直接算一遍最省事，也好读懂。
    """
    from django.db.models import Sum

    from apps.inventory.models import StockTransaction

    alive = (StockTransaction.objects
             .values('batch__material')
             .annotate(balance=Sum('qty'))
             .filter(balance__gt=0)
             .values_list('batch__material', flat=True))
    return Material.objects.filter(is_active=True).exclude(id__in=list(alive)).count()


def _role_todo(user):
    """按角色组装待办卡片。超管 = 全部角色卡片去重合并，且只保留有数的前 12 张。"""
    role_codes = list(user.roles.values_list('code', flat=True))
    is_admin_view = user.is_superuser
    if is_admin_view:
        role_codes = list(ROLE_CARDS.keys())

    cards = []
    seen = set()
    for code in role_codes:
        for key, label, fn, path, level in ROLE_CARDS.get(code, []):
            if key in seen:
                continue
            seen.add(key)
            n = _count(fn)
            if n is None:
                continue          # 这张卡算不出来就跳过，不显示 0 假装正常
            cards.append({
                'key': key, 'label': label, 'count': n,
                'path': path, 'level': level,
                'role': code,
            })

    # 排序：danger -> warning -> info，同级按数量降序，让『该处理的』排前面
    order = {'danger': 0, 'warning': 1, 'info': 2}
    cards.sort(key=lambda c: (order.get(c['level'], 9), -c['count']))

    if is_admin_view:
        # 超管合并了 7 个角色，23 张卡糊满屏没有意义：
        # 只留「有数且排在前 12」的，其余已经能从各业务页看到。
        cards = [c for c in cards if c['count'] > 0][:12]
    return role_codes, cards

# 七项课程任务的当前状态。
# 第一代手工登记在此（进度靠人确认，不由系统推断）；
# 后续若要做真实进度看板，应改为读「任务表 + 完成判据」。
TASKS = [
    {'no': 1, 'name': '单 AGV 调度', 'owner': 'D', 'status': 'todo'},
    {'no': 2, 'name': '多 AGV 调度', 'owner': 'D', 'status': 'todo'},
    {'no': 3, 'name': '路径规划', 'owner': 'A', 'status': 'done'},
    {'no': 4, 'name': '工件表面质量检测', 'owner': 'C', 'status': 'todo'},
    {'no': 5, 'name': '物体识别', 'owner': 'C', 'status': 'todo'},
    {'no': 6, 'name': '设备状态监测', 'owner': 'D', 'status': 'todo'},
    {'no': 7, 'name': '订单预测', 'owner': 'B', 'status': 'todo'},
]


class DashboardView(APIView):
    """工作台聚合数据。一次返回 KPI、路网体检、任务进度、待办提醒。"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # ---------- 1. KPI 数字 ----------
        kpi = {
            'products': Product.objects.filter(is_active=True).count(),
            'families': ProductFamily.objects.filter(is_active=True).count(),
            'materials': Material.objects.filter(is_active=True).count(),
            'workstations': Workstation.objects.filter(is_active=True).count(),
            'equipments': Equipment.objects.filter(is_active=True).count(),
            'capabilities': EquipmentCapability.objects.filter(is_active=True).count(),
            'road_nodes': RoadNode.objects.filter(is_active=True).count(),
            'road_edges': RoadEdge.objects.filter(is_active=True).count(),
            'skills': EmployeeSkill.objects.filter(is_active=True).count(),
            'users': User.objects.filter(is_active=True).count(),
        }

        # ---------- 2. 路网体检 ----------
        nodes = list(RoadNode.objects.filter(is_active=True).values('code', 'x', 'y',
                                                                   'node_type'))
        # 注意：RoadEdge 的外键叫 from_node / to_node，
        # 序列化器对外暴露的是 from_code / to_code（映射字段），查询时要用双下划线。
        edges = list(RoadEdge.objects.filter(is_active=True).values(
            'from_node__code', 'to_node__code', 'distance', 'is_bidirectional'))

        network = None
        if nodes:
            from apps.algorithms.scheduling.path import build_adjacency

            node_dicts = [{'code': n['code'], 'x': n['x'], 'y': n['y'],
                           'type': n['node_type']} for n in nodes]
            edge_dicts = [{'from': e['from_node__code'], 'to': e['to_node__code'],
                           'distance': float(e['distance']),
                           'is_bidirectional': e['is_bidirectional']} for e in edges]
            adj = build_adjacency(node_dicts, edge_dicts)

            # 首页只需要「是否全连通」这一个结论。
            # 不要在这里算全对全矩阵：那是 29 次 Dijkstra，会把接口从几毫秒拖到几百毫秒，
            # 而矩阵本来就有专门接口（/logistics/road-network/distance-matrix/）。
            seed = node_dicts[0]['code']
            seen = {seed}
            queue = [seed]
            head = 0
            while head < len(queue):
                u = queue[head]
                head += 1
                for v, _w in adj[u]:
                    if v not in seen:
                        seen.add(v)
                        queue.append(v)

            isolated = [n['code'] for n in node_dicts if n['code'] not in seen]

            network = {
                'node_count': len(node_dicts),
                'edge_count': len(edge_dicts),
                'dock_count': sum(1 for n in node_dicts if n['type'] == 'dock'),
                'is_connected': not isolated,
                'isolated_count': len(isolated),
                'isolated_nodes': isolated[:10],
                'one_way_edges': sum(1 for e in edge_dicts if not e['is_bidirectional']),
            }

        # ---------- 3. 任务进度 ----------
        tasks = list(TASKS)
        done = sum(1 for t in tasks if t['status'] == 'done')

        # ---------- 4. 待办（按角色）----------
        role_codes, cards = _role_todo(user)
        todo = {
            'unread_notifications': Notification.objects.filter(
                user=user, is_read=False).count(),
            'recent_logs': OperationLog.objects.count(),
            'role_codes': role_codes,
            'cards': cards,
            'card_total': len(cards),
            'card_actionable': sum(1 for c in cards if c['count'] > 0),
        }

        # ---------- 5. 当前用户可见性与权限 ----------
        menus, codes = build_menu_tree(user)
        me = {
            'username': user.username,
            'name': user.display_name,
            'is_superuser': user.is_superuser,
            'menu_dirs': len(menus),
            'permission_codes': len(codes),
        }

        return Response({
            'kpi': kpi,
            'network': network,
            'tasks': tasks,
            'task_done': done,
            'task_total': len(tasks),
            'todo': todo,
            'me': me,
        })
