import { createRouter, createWebHashHistory } from 'vue-router'
// C（执行与质量）的 17 页路由。正式合并时 A 只需要保留 import 与 ...cRoutes 两行。
import { cRoutes } from './routes-c'

/**
 * 路由表。菜单可见性由后端菜单接口控制，这里只管页面注册与登录拦截。
 *
 * 路径一律与 `init_core.py` 里登记的菜单路径**逐字一致**（如 /equipment/monitor、/logistics/dispatch），
 * 否则侧边栏点进来会 404 —— 菜单存的是路径字符串，改一边不改另一边就断。
 */
const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/login/index.vue'),
    meta: { public: true, title: '登录' }
  },
  {
    path: '/',
    component: () => import('@/layouts/BasicLayout.vue'),
    redirect: '/dashboard',
    children: [
      ...cRoutes,
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/dashboard/index.vue'),
        meta: { title: '工作台' }
      },

      // ---- 系统管理（A 负责，已实现）----
      {
        path: 'system/users',
        name: 'system-users',
        component: () => import('@/views/system/UserList.vue'),
        meta: { title: '用户管理' }
      },
      {
        path: 'system/roles',
        name: 'system-roles',
        component: () => import('@/views/system/RoleList.vue'),
        meta: { title: '角色管理' }
      },
      {
        path: 'system/dicts',
        name: 'system-dicts',
        component: () => import('@/views/system/DictList.vue'),
        meta: { title: '数据字典' }
      },
      {
        path: 'system/logs',
        name: 'system-logs',
        component: () => import('@/views/system/LogList.vue'),
        meta: { title: '操作日志' }
      },
      {
        path: 'system/menus',
        name: 'system-menus',
        component: () => import('@/views/system/MenuList.vue'),
        meta: { title: '菜单管理' }
      },
      {
        path: 'system/notifications',
        name: 'system-notifications',
        component: () => import('@/views/system/NotificationList.vue'),
        meta: { title: '通知' }
      },
      {
        path: 'planning/skills',
        name: 'planning-skills',
        component: () => import('@/views/planning/EmployeeSkill.vue'),
        meta: { title: '员工技能' }
      },
      {
        path: 'production/wip',
        name: 'production-wip',
        component: () => import('@/views/production/WipBoard.vue'),
        meta: { title: '在制品看板' }
      },
      {
        path: 'production/reports',
        name: 'production-reports',
        component: () => import('@/views/production/ReportList.vue'),
        meta: { title: '报工记录' }
      },
      {
        path: 'production/mobile-report',
        name: 'production-mobile',
        component: () => import('@/views/production/MobileReport.vue'),
        meta: { title: '移动报工' }
      },
      {
        path: 'production/anomalies',
        name: 'production-anomalies',
        component: () => import('@/views/production/AnomalyList.vue'),
        meta: { title: '异常记录' }
      },
      {
        path: 'production/trace',
        name: 'production-trace',
        component: () => import('@/views/production/Traceability.vue'),
        meta: { title: '批次追溯' }
      },
      {
        path: 'quality/inspections',
        name: 'quality-inspections',
        component: () => import('@/views/quality/InspectionList.vue'),
        meta: { title: '检验单' }
      },
      {
        path: 'quality/defects',
        name: 'quality-defects',
        component: () => import('@/views/quality/DefectList.vue'),
        meta: { title: '缺陷记录' }
      },
      {
        path: 'quality/vision',
        name: 'quality-vision',
        component: () => import('@/views/quality/VisionWorkbench.vue'),
        meta: { title: '视觉检测' }
      },
      {
        path: 'quality/spc',
        name: 'quality-spc',
        component: () => import('@/views/quality/SpcBoard.vue'),
        meta: { title: 'SPC 控制图' }
      },
      {
        path: 'quality/standards',
        name: 'quality-standards',
        component: () => import('@/views/quality/StandardList.vue'),
        meta: { title: '质量标准' }
      },
      {
        path: 'inventory/warehouses',
        name: 'inventory-warehouses',
        component: () => import('@/views/inventory/WarehouseList.vue'),
        meta: { title: '仓库管理' }
      },
      {
        path: 'inventory/locations',
        name: 'inventory-locations',
        component: () => import('@/views/inventory/LocationList.vue'),
        meta: { title: '库位管理' }
      },
      {
        path: 'inventory/inbounds',
        name: 'inventory-inbounds',
        component: () => import('@/views/inventory/InboundList.vue'),
        meta: { title: '入库单' }
      },
      {
        path: 'inventory/outbounds',
        name: 'inventory-outbounds',
        component: () => import('@/views/inventory/OutboundList.vue'),
        meta: { title: '出库单' }
      },
      {
        path: 'inventory/ledger',
        name: 'inventory-ledger',
        component: () => import('@/views/inventory/StockLedger.vue'),
        meta: { title: '库存台账' }
      },
      {
        path: 'inventory/transactions',
        name: 'inventory-transactions',
        component: () => import('@/views/inventory/TransactionList.vue'),
        meta: { title: '出入库流水' }
      },
      {
        path: 'inventory/stock-taking',
        name: 'inventory-stock-taking',
        component: () => import('@/views/inventory/StockTakingList.vue'),
        meta: { title: '库存盘点' }
      },
      {
        path: 'masterdata/products',
        name: 'masterdata-products',
        component: () => import('@/views/masterdata/ProductList.vue'),
        meta: { title: '产品管理' }
      },

      // ---- 物流与路网（A 的任务 3 展示页）----
      {
        path: 'logistics/path',
        name: 'logistics-path',
        component: () => import('@/views/logistics/PathPlanner.vue'),
        meta: { title: '路径规划' }
      },
      // ---- 工艺配置（B）----
      {
        path: 'process/templates',
        name: 'ProcessTemplates',
        component: () => import('@/views/process/TemplateList.vue'),
        meta: { title: '工序模板' }
      },
      {
        path: 'process/routes',
        name: 'ProcessRoutes',
        component: () => import('@/views/process/RouteDesign.vue'),
        meta: { title: '工艺路线' }
      },
      {
        path: 'process/boms',
        name: 'ProcessBoms',
        component: () => import('@/views/process/BomEdit.vue'),
        meta: { title: 'BOM 维护' }
      },
      {
        path: 'process/changeovers',
        name: 'ProcessChangeovers',
        component: () => import('@/views/process/ChangeoverMatrix.vue'),
        meta: { title: '换型矩阵' }
      },
      // ---- 订单与计划（B）----
      {
        path: 'order/sales',
        name: 'OrderList',
        component: () => import('@/views/order/OrderList.vue'),
        meta: { title: '销售订单' }
      },
      {
        path: 'order/mps',
        name: 'MpsPlan',
        component: () => import('@/views/order/MpsPlan.vue'),
        meta: { title: '主生产计划' }
      },
      {
        path: 'order/forecast',
        name: 'ForecastChart',
        component: () => import('@/views/order/ForecastChart.vue'),
        meta: { title: '需求预测' }
      },
      // ---- 排产（B）----
      {
        path: 'planning/dashboard',
        name: 'ProductionDashboard',
        component: () => import('@/views/planning/DashboardBoard.vue'),
        meta: { title: '生产看板' }
      },
      {
        path: 'planning/schedule',
        name: 'ScheduleGantt',
        component: () => import('@/views/planning/ScheduleGantt.vue'),
        meta: { title: '排产与甘特图' }
      },

      // ---- 角色 D：设备监测 / 告警 / 维修（W4）----
      {
        path: 'equipment/monitor',
        name: 'equipment-monitor',
        component: () => import('@/views/equipment/MonitorBoard.vue'),
        meta: { title: '设备状态监测' }
      },
      {
        // W7：OEE 从占位页换成真实页。菜单树里本来就有这条（init_core 34 号），
        // 只是之前没页面，点进来是「建设中」
        path: 'equipment/oee',
        name: 'equipment-oee',
        component: () => import('@/views/equipment/OeeAnalysis.vue'),
        meta: { title: 'OEE 分析' }
      },
      {
        // 告警页是新增的（init_core 原本没有这条菜单），
        // 不挂上来就只能在地址栏手输，超管巡页面看不到
        path: 'equipment/alarms',
        name: 'equipment-alarms',
        component: () => import('@/views/equipment/AlarmList.vue'),
        meta: { title: '设备告警' }
      },
      {
        path: 'equipment/maintain',
        name: 'equipment-maintain',
        component: () => import('@/views/equipment/MaintenanceList.vue'),
        meta: { title: '维修工单' }
      },

      // ---- 角色 D：AGV 调度（W5）----
      {
        path: 'logistics/dispatch',
        name: 'logistics-dispatch',
        component: () => import('@/views/logistics/SchedulePlan.vue'),
        meta: { title: '调度工作台' }
      },
      // ---- 角色 D：AGV 地图动画（W6）----
      {
        path: 'logistics/agv-map',
        name: 'logistics-agv-map',
        component: () => import('@/views/logistics/AgvMap.vue'),
        meta: { title: 'AGV 地图' }
      },

      // ---- 2026-11-30 补齐的 8 个页面（原本是占位）----
      {
        path: 'masterdata/materials',
        name: 'masterdata-materials',
        component: () => import('@/views/masterdata/MaterialList.vue'),
        meta: { title: '物料管理' }
      },
      {
        path: 'masterdata/workshops',
        name: 'masterdata-workshops',
        component: () => import('@/views/masterdata/WorkstationList.vue'),
        meta: { title: '车间工位' }
      },
      {
        path: 'equipment/list',
        name: 'equipment-list',
        component: () => import('@/views/equipment/EquipmentList.vue'),
        meta: { title: '设备台账' }
      },
      {
        // 2026-12-14 定版：OEE 用 D 的完整版（A 的 OeeBoard.vue 两率版下线）
        path: 'equipment/oee',
        name: 'equipment-oee',
        component: () => import('@/views/equipment/OeeAnalysis.vue'),
        meta: { title: 'OEE 分析' }
      },
      {
        path: 'logistics/agvs',
        name: 'logistics-agvs',
        component: () => import('@/views/logistics/AgvList.vue'),
        meta: { title: 'AGV 台账' }
      },
      {
        path: 'logistics/tasks',
        name: 'logistics-tasks',
        // 2026-12-14：D 版（看板 + 一键派工 + 任务详情）胜出；main 的 TaskList.vue 保留未挂号
        component: () => import('@/views/logistics/TransportTaskList.vue'),
        meta: { title: '搬运任务' }
      },
      {
        path: 'inventory/finished-in',
        name: 'inventory-finished-in',
        // 2026-12-14：D 版含入库单 + 发货单两个签；main 的 FinishedInboundList.vue 只有入库，保留未挂号
        component: () => import('@/views/inventory/FinishedInbound.vue'),
        meta: { title: '成品入库' }
      },
      {
        path: 'inventory/aging',
        name: 'inventory-aging',
        component: () => import('@/views/inventory/StockAging.vue'),
        meta: { title: '库龄分析' }
      },
      // 个人中心：不进侧边栏菜单，从右上角账号下拉进入
      // 理由：改头像/改密码是「个人」动作，不是业务模块，放菜单里反而占一行
      {
        path: 'system/profile',
        name: 'system-profile',
        component: () => import('@/views/system/Profile.vue'),
        meta: { title: '个人中心' }
      }
    ]
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/error/404.vue'),
    meta: { public: true, title: '页面不存在' }
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach((to) => {
  const token = localStorage.getItem('sw_token')
  if (!to.meta.public && !token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (to.path === '/login' && token) {
    return { path: '/' }
  }
  return true
})

export default router
