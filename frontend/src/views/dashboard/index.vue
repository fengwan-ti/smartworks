<template>
  <div class="sw-page workshop">
    <section class="console-panel">
      <WorkshopGauge v-if="forgeTheme" :count="pending.length" :total="cards.length" />
      <div class="console-copy">
        <div v-if="forgeTheme" class="engraving">SMARTWORKS <i></i> CONTROL ROOM</div>
        <h1>车间总控台</h1>
        <div class="console-status">
          <i class="signal" :class="{ synced: updated && !stale }"></i>
          {{ stale ? '刷新失败' : updated ? '更新 ' + updated : '加载中' }}
          <span v-if="updated">待处理 {{ pending.length }} / {{ cards.length }} 类</span>
          <button type="button" class="reload" :disabled="loading" aria-label="刷新工作台" @click="load">
            <el-icon><Refresh /></el-icon>
          </button>
        </div>
      </div>
      <div v-if="quickLinks.length" class="console-links">
        <router-link v-for="link in quickLinks" :key="link.path" :to="link.path">
          <el-icon><component :is="link.icon" /></el-icon>{{ link.label }} <span>→</span>
        </router-link>
      </div>
    </section>

    <section class="sw-card action-panel">
      <header>
        <h2><el-icon><Bell /></el-icon>优先处理</h2>
        <span v-if="pending.length" class="summary-count">紧急 {{ urgent }} 类　一般 {{ pending.length - urgent }} 类</span>
      </header>
      <div v-if="pending.length" class="todo-grid">
        <router-link v-for="c in pending" :key="c.key" class="todo-card" :class="'lv-' + c.level" :to="c.path">
          <span class="todo-label">{{ c.label }}</span>
          <span class="todo-count"><MotionValue :value="c.count" /></span>
          <span class="go" aria-hidden="true">→</span>
        </router-link>
      </div>
      <div v-else class="empty">{{ stale ? '数据暂不可用' : updated ? '暂无待处理事项' : '加载中' }}</div>
    </section>

    <nav v-if="flow.length" class="sw-card flow" aria-label="生产流程">
      <header><h2><el-icon><Connection /></el-icon>生产流程</h2></header>
      <div class="flow-links">
        <router-link v-for="(step, i) in flow" :key="step.path" :to="step.path">
          <span class="flow-index">{{ String(i + 1).padStart(2, '0') }}</span>
          <el-icon><component :is="step.icon" /></el-icon>
          {{ step.label }}
        </router-link>
      </div>
    </nav>

    <div class="boards">
      <section class="sw-card resources">
        <header><h2><el-icon><SetUp /></el-icon>车间资源</h2></header>
        <div class="kpi-row">
          <component v-for="(k, i) in kpis" :key="k.key" :is="canSee(k.path) ? 'router-link' : 'div'"
            class="kpi" :to="canSee(k.path) ? k.path : undefined" :style="{ '--order': i }">
            <el-icon><component :is="k.icon" /></el-icon>
            <span class="kpi-label">{{ k.label }}</span>
            <strong class="kpi-num"><MotionValue :value="data.kpi?.[k.key]" /></strong>
          </component>
        </div>
      </section>
      <section class="sw-card network">
        <header>
          <h2><el-icon><Share /></el-icon>物流路网</h2>
          <el-tag v-if="network" size="small" :type="network.is_connected ? 'success' : 'danger'">
            {{ network.is_connected ? '全连通' : '孤立节点 ' + network.isolated_count }}
          </el-tag>
        </header>
        <template v-if="network">
          <dl class="network-stats">
            <div><dt>节点</dt><dd>{{ network.node_count }}</dd></div>
            <div><dt>路段</dt><dd>{{ network.edge_count }}</dd></div>
            <div><dt>装卸点</dt><dd>{{ network.dock_count }}</dd></div>
            <div><dt>单向路段</dt><dd>{{ network.one_way_edges }}</dd></div>
          </dl>
          <div v-if="network.isolated_count" class="isolated">{{ network.isolated_nodes?.join('、') }}</div>
          <div class="network-actions">
            <router-link v-if="canSee('/logistics/path')" to="/logistics/path">路径规划 <span>→</span></router-link>
            <router-link v-if="canSee('/logistics/dispatch')" to="/logistics/dispatch">调度工作台 <span>→</span></router-link>
          </div>
        </template>
        <div v-else class="empty">暂无路网数据</div>
      </section>
    </div>

    <section class="sw-card other" v-if="other.length">
      <header><h2><el-icon><List /></el-icon>其他事项</h2></header>
      <div class="more-links">
        <router-link v-for="c in other" :key="c.key" :to="c.path">
          {{ c.label }} <b>{{ c.count }}</b>
        </router-link>
      </div>
    </section>
    <footer>
      <el-button link @click="utility = '课程任务'">课程任务</el-button>
      <el-button link @click="utility = '账号权限'">账号权限</el-button>
      <el-button link @click="utility = '接口自检'">接口自检</el-button>
    </footer>
    <el-dialog :model-value="!!utility" :title="utility" width="560px" @close="utility = ''" destroy-on-close>
      <template v-if="utility === '课程任务'">
        <div class="sw-sub">人工登记完成 {{ data.task_done }} / {{ data.task_total }}</div>
        <div class="task" v-for="t in data.tasks" :key="t.no">
          <span>{{ t.no }}　{{ t.name }}</span>
          <span>{{ t.owner }}</span>
          <el-tag size="small" :type="t.status === 'done' ? 'success' : 'info'">
            {{ t.status === 'done' ? '已完成' : '待确认' }}
          </el-tag>
        </div>
      </template>
      <el-descriptions v-else-if="utility === '账号权限' && data.me" :column="1" border>
        <el-descriptions-item label="账号">{{ data.me.name }} · {{ data.me.username }}</el-descriptions-item>
        <el-descriptions-item label="角色">{{ data.todo?.role_codes?.join(' / ') }}</el-descriptions-item>
        <el-descriptions-item label="可见目录">{{ data.me.menu_dirs }}</el-descriptions-item>
        <el-descriptions-item label="接口权限">{{ data.me.permission_codes }}</el-descriptions-item>
      </el-descriptions>
      <template v-else-if="utility === '接口自检'">
        <el-space wrap>
          <el-button @click="onDemoSuccess">正常响应</el-button>
          <el-button @click="onDemoPaginated">分页响应</el-button>
          <el-button type="danger" plain @click="onDemoError">异常响应</el-button>
        </el-space>
        <pre v-if="lastResult" class="result">{{ lastResult }}</pre>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import MotionValue from '@/components/MotionValue.vue'
import WorkshopGauge from '@/components/WorkshopGauge.vue'
import { forgeTheme } from '@/composables/useMotion'
import { useUserStore } from '@/store/user'
import request from '@/utils/request'
import { usePolling } from '@/composables/usePolling'
import { demoError, demoPaginated, demoSuccess } from '@/api/core'

const userStore = useUserStore()
const data = ref({})
const updated = ref('')
const stale = ref(false)
const loading = ref(false)
const utility = ref('')
const lastResult = ref('')

const paths = computed(() => new Set(userStore.menus.flatMap(menu =>
  [menu.path, ...(menu.children || []).map(child => child.path)].filter(Boolean))))
const canSee = path => paths.value.has(path)
const links = entries => computed(() => entries.filter(item => canSee(item.path)))
const quickLinks = links([
  { path: '/equipment/oee', icon: 'Odometer', label: 'OEE 分析' },
  { path: '/logistics/agv-map', icon: 'Van', label: 'AGV 地图' }
])
const flow = links([
  { path: '/order/sales', icon: 'Document', label: '销售订单' },
  { path: '/order/mps', icon: 'Calendar', label: '生产计划' },
  { path: '/planning/schedule', icon: 'Operation', label: '工单排产' },
  { path: '/inventory/outbounds', icon: 'Box', label: '领料出库' },
  { path: '/logistics/tasks', icon: 'Van', label: '物料搬运' },
  { path: '/production/wip', icon: 'SetUp', label: '工序执行' },
  { path: '/production/reports', icon: 'Tickets', label: '生产报工' },
  { path: '/quality/inspections', icon: 'CircleCheck', label: '质量检验' },
  { path: '/inventory/finished-in', icon: 'Goods', label: '成品入库' }
])
const kpis = [
  { label: '产品', key: 'products', icon: 'Box', path: '/masterdata/products' },
  { label: '物料', key: 'materials', icon: 'Goods', path: '/masterdata/materials' },
  { label: '工位', key: 'workstations', icon: 'OfficeBuilding', path: '/masterdata/workshops' },
  { label: '设备', key: 'equipments', icon: 'SetUp', path: '/equipment/list' },
  { label: '设备能力', key: 'capabilities', icon: 'Operation', path: '/equipment/list' },
  { label: '员工技能', key: 'skills', icon: 'User', path: '/planning/skills' }
]
const network = computed(() => data.value.network)
const cards = computed(() => (data.value.todo?.cards || []).filter(c => canSee(c.path)))
const needsAction = c => ['warning', 'danger'].includes(c.level) && Number(c.count) > 0
const pending = computed(() => cards.value.filter(needsAction))
const urgent = computed(() => pending.value.filter(c => c.level === 'danger').length)
const other = computed(() => cards.value.filter(c => !needsAction(c)))

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    data.value = await request.get('/analytics/dashboard/')
    updated.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    stale.value = false
  } catch {
    stale.value = true
  } finally {
    loading.value = false
  }
}

async function onDemoSuccess() {
  try {
    const data = await demoSuccess()
    lastResult.value = '成功响应\n' + JSON.stringify(data, null, 2)
  } catch (e) {
    lastResult.value = '请求失败'
  }
}

async function onDemoPaginated() {
  try {
    const data = await demoPaginated({ page: 1, page_size: 3 })
    lastResult.value = '分页响应\n' + JSON.stringify(
      { count: data.count, page: data.page, page_size: data.page_size, 首行: data.results[0] },
      null, 2)
  } catch (e) {
    lastResult.value = '请求失败'
  }
}

async function onDemoError() {
  try {
    await demoError()
    lastResult.value = '未触发异常'
  } catch (e) {
    lastResult.value = '异常响应\n' + JSON.stringify(
      e && e.response ? e.response.data : { message: String(e) }, null, 2)
  }
}

// 工作台每 30 秒自动刷新：看板挂在墙上时不用人手动点
usePolling(load, 30000)

onMounted(load)
</script>


<style scoped>
.workshop {
  --ink: var(--paper, #213e5d);
  --dim: var(--subtle, #596d83);
  --rule: var(--edge, #d7e1ec);
  --accent: var(--brass, #1f477e);
  --green: var(--mint, #137670);
  --surface: var(--well, #f4f7fa);
  display: grid;
  gap: 14px;
  color: var(--ink);
  font-size: 14px;
  grid-template-columns: minmax(0, 1fr);
}
html.dark .workshop.sw-page > .sw-card { margin-top: 0; }
.workshop a { color: inherit; text-decoration: none; }
.workshop :is(.sw-card, .console-panel) { min-width: 0; }
.workshop header, .workshop footer, .network-actions, h2 {
  display: flex;
  align-items: center;
  gap: 10px;
}
.workshop header {
  justify-content: space-between;
  margin-bottom: 14px;
}
h2 { font-size: 15px; margin: 0; letter-spacing: .6px; }
h2 .el-icon { color: var(--accent); font-size: 18px; }
.workshop footer { justify-content: flex-end; }
.workshop footer .el-button { font-size: 12px; color: var(--dim); }
.workshop footer .el-button:hover { color: var(--accent); }
.reload {
  display: inline-flex;
  border: 0;
  padding: 5px;
  margin-left: 4px;
  background: none;
  color: inherit;
  font-size: 16px;
  cursor: pointer;
}
.reload:hover { color: var(--accent); }
.reload:disabled { opacity: .4; }
.console-panel {
  display: flex;
  position: relative;
  align-items: center;
  gap: clamp(20px, 4vw, 74px);
  padding: 20px 32px;
  height: 148px;
  overflow: hidden;
  border: 1px solid #896c44;
  border-radius: 6px;

  background:
    var(--screw) 9px 9px / 9px 9px no-repeat,
    var(--screw) 9px calc(100% - 9px) / 9px 9px no-repeat,
    linear-gradient(105deg, #243336, #141e21 60%, #30291d),
    #142024;
  box-shadow: inset 0 0 0 3px #11191b, inset 0 0 0 4px #8f764752, 0 4px 12px #0004;
}
.console-copy, .console-links { position: relative; }
.engraving {
  font: 600 11px Consolas, monospace;
  letter-spacing: 2px;
  color: #e6b97a;
}
.engraving i { display: inline-block; width: 25px; height: 1px; background: #b08a56; vertical-align: middle; }
h1 { margin: 8px 0 10px; font-size: 32px; letter-spacing: 3px; color: #f9e9c9; }
.console-status { display: flex; align-items: center; font-size: 12px; color: #c0cdc7; }
.console-status span { border-left: 1px solid #586567; margin-left: 14px; padding-left: 14px; }
.signal {
  display: inline-block;
  margin-right: 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--brass);
}
.signal.synced { background: var(--mint); box-shadow: 0 0 9px #52c9b088; }
.console-links { display: grid; gap: 10px; }
.console-links a {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 13px;
  font-weight: 600;
  color: #f8c882;
  padding: 9px 14px;
  border-radius: 4px;
  border: 1px solid #866740;
  background: linear-gradient(#393b32,#272b25);
  text-decoration: none;
  box-shadow: inset 0 1px #fff1, 0 2px 0 #0b1112;
}
.console-links a:hover { border-color: var(--brass); color: #ffdcac; }
.console-links .el-icon { font-size: 17px; }
.console-links a span { margin-left: auto; }

html[data-theme="classic"] .console-panel {
  background: #fff;
  box-shadow: none;
  border-color: var(--rule);
  height: auto;
  justify-content: space-between;
}
html[data-theme="classic"] h1 { font-size: 24px; margin-top: 0; color: var(--ink); }
html[data-theme="classic"] .console-status { color: var(--dim); }
html[data-theme="classic"] .signal.synced { background: var(--green); }
html[data-theme="classic"] .console-links { display: flex; flex-wrap: wrap; }
html[data-theme="classic"] .console-links a {
  background: var(--surface);
  border-color: var(--rule);
  color: var(--accent);
  box-shadow: none;
}
.todo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(170px,100%),1fr));
  gap: 12px;
}
.summary-count, .empty { color: var(--dim); font-size: 13px; }
.todo-card {
  --light: var(--el-color-warning, #d87f24);
  position: relative;
  padding: 13px 18px;
  background: linear-gradient(115deg, color-mix(in srgb, var(--light) 9%, var(--surface)), var(--surface));
  border: 1px solid var(--rule);
  border-left: 3px solid var(--light);
  border-radius: 5px;
}
.todo-card.lv-danger { --light: var(--el-color-danger); }
.todo-label { display: flex; align-items: center; font-size: 13px; gap: 8px; }
.todo-label::before {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--light);
  box-shadow: 0 0 7px color-mix(in srgb, var(--light) 50%, transparent);
}
.todo-count {
  display: block;
  font: bold 29px/1.1 Consolas, monospace;
  margin-top: 8px;
  color: var(--light);
}
.go { position: absolute; right: 16px; bottom: 12px; color: var(--dim); font-size: 20px; }
.todo-card:is(:hover,:focus-visible) { border-color: var(--light); }
.todo-card:hover .go { color: var(--light); }
.flow-links {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  gap: 20px;
  padding: 0 0 2px;
}
.flow-links a {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 9px;
  font-size: 13px;
  padding: 9px 0;
  border: 1px solid transparent;
  border-radius: 5px;
}
.flow-links a::after {
  content: '';
  position: absolute;
  top: 26px;
  width: calc(100% - 22px);
  left: calc(50% + 21px);
  height: 2px;
  background: var(--rule);
  box-shadow: 0 2px var(--surface);
}
.flow-links a:last-child::after { display: none; }
.flow-links .el-icon {
  border: 1px solid var(--rule);
  background: var(--surface);
  width: 36px;
  height: 36px;
  border-radius: 50%;
  font-size: 19px;
  color: var(--green);
  box-shadow: inset 0 0 0 3px var(--surface), inset 0 0 0 4px var(--rule);
}
.flow-index {
  position: absolute;
  top: -1px;
  left: 4px;
  font: 11px Consolas, monospace;
  color: var(--dim);
}
.flow-links a:hover { color: var(--accent); background: var(--surface); border-color: var(--rule); }
.flow-links a:hover .el-icon { color: var(--accent); border-color: var(--accent); }
.boards { display: grid; grid-template-columns: 1.55fr 1fr; gap: 14px; }
.kpi-row, .more-links { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 9px; }
.kpi, .more-links a {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 11px 13px;
  border-radius: 4px;
  font-size: 13px;
  border: 1px solid var(--rule);
  background: var(--surface);
}
.kpi .el-icon { color: var(--green); font-size: 17px; }
.kpi-num, .more-links b, dd {
  font: 600 21px/1.2 Consolas, monospace;
  color: var(--accent);
  margin-left: auto;
}
.more-links b { color: var(--green); font-size: 18px; }
.network-stats { display: grid; grid-template-columns: repeat(4,1fr); text-align: center; margin: 0; }
.network-stats div + div { border-left: 1px solid var(--rule); }
dt { color: var(--dim); font-size: 12px; }
dd { margin: 6px 0 0; }
.network-actions { gap: 22px; margin-top: 18px; justify-content: center; }
.network-actions a { color: var(--green); font-size: 13px; }
.network-actions a:hover { color: var(--accent); }
.isolated { color: var(--el-color-danger); margin-top: 8px; }
a.kpi:hover, .more-links a:hover { border-color: var(--green); }
.task { display: grid; grid-template-columns: 1fr 75px 70px; padding: 10px 0; border-bottom: 1px solid var(--rule); }
.result { overflow: auto; padding: 15px; background: var(--surface); max-height: 280px; }
@media (prefers-reduced-motion: no-preference) {
  html[data-motion="full"] .workshop :is(a,.go,.console-links span) { transition: transform .18s, border-color .18s, color .18s; }
  html[data-motion="full"] .todo-card:hover { transform: translateY(-2px); }
  html[data-motion="full"] .todo-card:hover .go,
  html[data-motion="full"] .console-links a:hover span { transform: translateX(4px); }
}
@media (max-width: 1260px) {
  .console-panel { gap: 20px; padding: 18px 25px; height: 132px; }
  .workshop-gauge { right: -85px; }
  .flow-links { gap: 8px; }
  .flow-links a::after { width: calc(100% - 34px); }
  .todo-grid { grid-template-columns: repeat(auto-fit, minmax(min(142px,100%),1fr)); }
  .kpi { padding-inline: 9px; gap: 5px; }
}
@media (max-width: 1110px) {
  .boards { grid-template-columns: 1fr; }
  .workshop-gauge { right: -90px; height: 90%; top: 5%; }
}
@media (max-width: 1060px) and (min-width: 941px), (max-width: 870px) {
  .flow-links { grid-auto-flow: row; grid-template-columns: repeat(auto-fit, minmax(115px,1fr)); }
  .flow-links a { flex-direction: row; justify-content: center; gap: 6px; background: var(--surface); }
  .flow-links a::after, .flow-index { display: none; }
  .workshop-gauge { display: none; }
  .console-panel { justify-content: space-between; }
}
@media (max-width: 650px) {
  .workshop { padding: 10px; gap: 10px; }
  .console-panel { flex-direction: column; align-items: flex-start; height: auto; gap: 10px; }
  .console-links { display: flex; flex-wrap: wrap; }
  .console-links a { padding: 7px 9px; gap: 5px; }
  .console-status { flex-wrap: wrap; }
  .kpi-row, .more-links { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .todo-card { padding: 10px; }
  h1 { font-size: 23px; }
  .kpi .el-icon { display: none; }
  .todo-grid, .flow-links { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .todo-grid > :last-child:nth-child(odd), .flow-links > :last-child:nth-child(odd) { grid-column: 1 / -1; }
}
</style>
