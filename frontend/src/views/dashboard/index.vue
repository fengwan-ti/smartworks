<template>
  <div class="sw-page workshop">
    <section v-if="forgeTheme" class="console-panel">
      <WorkshopGauge :count="actionableCount" :total="todoCards.length" />
      <div class="console-copy">
        <div class="engraving">SMARTWORKS <i></i> CONTROL ROOM</div>
        <h1>车间总控台</h1>
        <div class="console-status">
          <span class="signal" :class="{ synced: updated && !stale }"></span>
          {{ stale ? '刷新失败' : updated ? '更新于 ' + updated : '正在读取数据' }}
          <span v-if="todoCards.length">{{ todoCards.length }} 类事项中有 {{ actionableCount }} 类待处理</span>
        </div>
      </div>
      <div class="console-links">
        <router-link v-if="canSee('/equipment/oee')" to="/equipment/oee">
          <el-icon><Odometer /></el-icon> OEE 分析 <span>→</span>
        </router-link>
        <router-link v-if="canSee('/logistics/agv-map')" to="/logistics/agv-map">
          <el-icon><Van /></el-icon> AGV 地图 <span>→</span>
        </router-link>
      </div>
    </section>
    <!-- 顶部：关键数字（全部来自一个聚合接口） -->
    <div class="kpi-row">
      <div v-for="(k, i) in kpis" :key="k.label" class="kpi" :style="{ '--order': i }">
        <div class="kpi-num" :style="{ color: forgeTheme ? undefined : k.color }">
          <el-icon v-if="forgeTheme"><component :is="kpiIcons[i]" /></el-icon>
          <MotionValue :value="k.value" />
        </div>
        <div class="kpi-label">{{ k.label }}</div>
        <div class="kpi-sub">{{ k.sub }}</div>
      </div>
    </div>

    <div class="grid2">
      <!-- 左：车间路网体检 -->
      <div class="sw-card">
        <div class="card-title">
          <span><el-icon v-if="forgeTheme"><Connection /></el-icon> 车间路网</span>
          <el-button link type="primary" @click="$router.push('/logistics/path')">
            打开路径规划 →
          </el-button>
        </div>
        <div v-if="network" class="health">
          <div class="hrow">
            <span class="hk">节点 / 边</span>
            <span class="hv">{{ network.node_count }} / {{ network.edge_count }}</span>
          </div>
          <div class="hrow">
            <span class="hk">装卸点 / 单向边</span>
            <span class="hv">{{ network.dock_count }} / {{ network.one_way_edges }}</span>
          </div>
          <div class="hrow">
            <span class="hk">连通性</span>
            <span class="hv">
              <el-tag :type="network.is_connected ? 'success' : 'danger'" size="small" effect="light">
                {{ network.is_connected ? '全连通' : '存在孤立节点' }}
              </el-tag>
              <span v-if="!network.is_connected" class="dim">
                （{{ network.isolated_count }} 个：{{ (network.isolated_nodes || []).join(', ') }}）
              </span>
            </span>
          </div>
          <div class="hrow">
            <span class="hk">距离矩阵</span>
            <span class="hv">
              <el-button link type="primary" @click="$router.push('/logistics/path')">
                {{ network.node_count * network.node_count }} 格，点开路径规划可查
              </el-button>
            </span>
          </div>
        </div>
        <div v-else class="dim">未取到路网数据（可能尚未导入路网）</div>
      </div>

      <!-- 右：七项课程任务 -->
      <div class="sw-card">
        <div class="card-title">
          <span><el-icon v-if="forgeTheme"><List /></el-icon> 七项课程任务</span>
          <span class="dim small" title="人工维护的课程清单，提交代码不会自动更新此处">人工登记完成 {{ taskDone }} / {{ taskTotal }}</span>
        </div>
        <div class="tasks">
          <div v-for="t in tasks" :key="t.no" class="task">
            <span class="tno">{{ t.no }}</span>
            <span class="tname">{{ t.name }}</span>
            <span class="towner">{{ t.owner }}</span>
            <el-tag :type="t.status === 'done' ? 'success' : 'info'" size="small" effect="light">
              {{ t.status === 'done' ? '已登记完成' : '待确认' }}
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- 按角色的待办卡片：不同岗位登录看到的是自己该处理的事 -->
    <div class="sw-card" v-if="todoCards.length">
      <div class="card-title">
        <span><el-icon v-if="forgeTheme"><Tickets /></el-icon> 我的待办</span>
        <span class="dim small">
          角色 {{ roleCodes.join(' / ') || '—' }} ｜
          共 {{ todoCards.length }} 项，{{ actionableCount }} 项待处理
        </span>
      </div>
      <div class="todo-grid">
        <div
          v-for="c in todoCards"
          :key="c.key"
          class="todo-card"
          :class="'lv-' + c.level"
          role="link"
          tabindex="0"
          @keydown.enter="go(c.path)"
          @click="go(c.path)"
        >
          <div class="todo-label">{{ c.label }}</div>
          <div class="todo-count"><MotionValue :value="c.count" /></div>
          <div class="todo-foot">
            <span class="todo-level">{{ levelText(c.level) }}</span>
            <span class="todo-go">{{ needsAction(c) ? '去处理' : '查看详情' }} <span aria-hidden="true">→</span></span>
          </div>
        </div>
      </div>
      <div class="dim small todo-hint">
        待处理项只统计数量大于零的警告和紧急卡片。<span v-if="forgeTheme">仪表显示它们占本页全部卡片的比例。</span>数据每 30 秒刷新一次。
      </div>
    </div>

    <!-- 当前账号可见范围（权限演示用） -->
    <div class="sw-card me-card" v-if="me">
      <div class="card-title"><span>当前账号</span></div>
      <div class="me-row">
        <span class="me-name">{{ me.name }}（{{ me.username }}）</span>
        <el-tag v-if="me.is_superuser" type="warning" size="small" effect="light">超级管理员</el-tag>
        <span class="me-item">可见菜单目录 <b>{{ me.menu_dirs }}</b> 个</span>
        <span class="me-item">接口权限码 <b>{{ me.permission_codes }}</b> 个</span>
        <span class="me-hint">
          用 planner / planner123 登录对比：目录只剩 3 个，用户与角色接口返回 403
        </span>
      </div>
    </div>

    <!-- 底部：接口自检 -->
    <div class="sw-card">
      <div class="card-title">
        <span>接口自检</span>
        <span class="dim small">验证统一响应体的三种形态：成功 / 分页 / 异常</span>
      </div>
      <el-space wrap>
        <el-button @click="onDemoSuccess">1. 验证成功响应</el-button>
        <el-button @click="onDemoPaginated">2. 验证分页响应</el-button>
        <el-button type="danger" plain @click="onDemoError">3. 验证异常响应</el-button>
      </el-space>
      <pre v-if="lastResult" class="result">{{ lastResult }}</pre>
    </div>
  </div>
</template>

<script setup>
/**
 * 工作台（首页看板）。
 *
 * 数据来源：GET /analytics/dashboard/ —— 一个聚合接口返回全部数字。
 * 为什么不在前端并发发 5 个请求：
 *   首页是答辩第一眼，任何一个请求失败页面就残一块；一个接口要么全成要么全失败，
 *   状态明确、排查容易。实测稳态 8ms。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import MotionValue from '@/components/MotionValue.vue'
import WorkshopGauge from '@/components/WorkshopGauge.vue'
import { forgeTheme } from '@/composables/useMotion'
import { useUserStore } from '@/store/user'
import request from '@/utils/request'
import { usePolling } from '@/composables/usePolling'
import { demoError, demoPaginated, demoSuccess } from '@/api/core'

const router = useRouter()
const userStore = useUserStore()
const canSee = path => userStore.menus.some(menu =>
  menu.path === path || menu.children?.some(child => child.path === path))
const updated = ref('')
const stale = ref(false)
const kpiIcons = ['Box', 'OfficeBuilding', 'SetUp', 'Operation', 'User', 'Share', 'Goods']
const network = ref(null)
const tasks = ref([])
const taskDone = ref(0)
const taskTotal = ref(0)
const me = ref(null)
const lastResult = ref('')
const todoCards = ref([])
const roleCodes = ref([])

const needsAction = c => ['warning', 'danger'].includes(c.level) && Number(c.count) > 0
const actionableCount = computed(() => todoCards.value.filter(needsAction).length)

function levelText(level) {
  if (level === 'danger') return '需立即处理'
  if (level === 'warning') return '待处理'
  return '查看'
}

function go(path) {
  if (path) router.push(path)
}

const kpis = ref([
  { label: '产品', value: '—', sub: '主数据', color: '#162E58' },
  { label: '工位', value: '—', sub: '含 AGV 装卸点', color: '#162E58' },
  { label: '设备', value: '—', sub: '台账在册', color: '#0F9DA8' },
  { label: '设备能力', value: '—', sub: '设备 × 工序', color: '#0F9DA8' },
  { label: '员工技能', value: '—', sub: '人 × 工序', color: '#E17B2A' },
  { label: '路网节点', value: '—', sub: '车间点位', color: '#E17B2A' },
  { label: '物料', value: '—', sub: '在用物料种类', color: '#27AE60' }
])

async function load() {
  try {
    const data = await request.get('/analytics/dashboard/')
    const kpi = (data && data.kpi) || {}
    const put = (i, v) => {
      if (v !== null && v !== undefined) kpis.value[i].value = String(v)
    }
    put(0, kpi.products)
    put(1, kpi.workstations)
    put(2, kpi.equipments)
    put(3, kpi.capabilities)
    put(4, kpi.skills)
    put(5, kpi.road_nodes)
    put(6, kpi.materials)

    network.value = (data && data.network) || null
    tasks.value = (data && data.tasks) || []
    taskDone.value = (data && data.task_done) || 0
    taskTotal.value = (data && data.task_total) || 0
    me.value = (data && data.me) || null

    const todo = (data && data.todo) || {}
    todoCards.value = todo.cards || []
    roleCodes.value = todo.role_codes || []
    updated.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    stale.value = false
  } catch (e) {
    stale.value = true
    console.error('[Dashboard] 加载聚合数据失败', e)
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
    lastResult.value = '未触发异常（不应出现）'
  } catch (e) {
    lastResult.value = '异常响应（已被 request.js 拦下并提示）\n' + JSON.stringify(
      e && e.response ? e.response.data : { message: String(e) }, null, 2)
  }
}

// 工作台每 30 秒自动刷新：看板挂在墙上时不用人手动点
usePolling(load, 30000)

onMounted(load)
</script>

<style scoped>
.kpi-row {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 12px;
  margin-bottom: 14px;
}
.kpi {
  background: #fff;
  border: 1px solid #eef1f5;
  border-radius: 10px;
  padding: 14px 10px;
  text-align: center;
}
.kpi-num {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.2;
}
.kpi-label {
  margin-top: 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: #162e58;
}
.kpi-sub {
  margin-top: 2px;
  font-size: 11px;
  color: #9aa7b4;
}
.grid2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-bottom: 14px;
}
.card-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
  font-weight: 700;
  color: #162e58;
  padding-bottom: 10px;
  border-bottom: 1px solid #eef1f5;
  margin-bottom: 10px;
}
.health .hrow {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px dashed #f0f3f7;
  font-size: 13px;
}
.health .hk {
  color: #6b7280;
  white-space: nowrap;
}
.health .hv {
  color: #162e58;
  font-weight: 600;
  text-align: right;
}
.health .hv.strong {
  color: #e17b2a;
}
.tasks .task {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 0;
  border-bottom: 1px dashed #f0f3f7;
  font-size: 13px;
}
.tno {
  width: 18px;
  color: #9aa7b4;
  font-weight: 700;
}
.tname {
  flex: 1;
  color: #162e58;
}
.towner {
  width: 28px;
  color: #6b7280;
}
.me-card {
  margin-bottom: 14px;
}
.me-row {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 13px;
  color: #4a5a70;
}
.me-name {
  font-weight: 600;
  color: #162e58;
}
.me-item b {
  color: #0f9da8;
  font-size: 15px;
  margin: 0 2px;
}
.me-hint {
  font-size: 12px;
  color: #9aa7b4;
}
.dim {
  color: #9aa7b4;
  font-size: 13px;
}
.small {
  font-size: 11px;
  font-weight: 400;
}
.result {
  margin-top: 12px;
  background: #0f172a;
  color: #d7e3f4;
  border-radius: 8px;
  padding: 12px 14px;
  font-size: 12px;
  line-height: 1.6;
  max-height: 200px;
  overflow: auto;
}
/* ---------------- 我的待办（按角色） ---------------- */
.todo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 12px;
}
.todo-card {
  border: 1px solid #eef1f5;
  border-left-width: 4px;
  border-left-color: #c9d2dd;
  border-radius: 8px;
  padding: 12px 14px;
  background: #fcfdfe;
  cursor: pointer;
}
.todo-card:is(:hover,:focus-visible) {
  box-shadow: 0 4px 14px rgba(22, 46, 88, 0.1);
}
.todo-card.lv-danger {
  border-left-color: #b02a1e;
  background: #fdf6f5;
}
.todo-card.lv-warning {
  border-left-color: #c05a1e;
  background: #fdf9f5;
}
.todo-card.lv-info {
  border-left-color: #0b7b84;
}
.todo-label {
  font-size: 12.5px;
  color: #4a5a70;
}
.todo-count {
  font-size: 26px;
  font-weight: 700;
  color: #162e58;
  line-height: 1.25;
  margin: 2px 0 4px;
}
.todo-card.lv-danger .todo-count {
  color: #b02a1e;
}
.todo-card.lv-warning .todo-count {
  color: #c05a1e;
}
.todo-foot {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #9aa7b4;
}
.todo-go {
  color: #0b7b84;
}
.todo-hint {
  margin-top: 10px;
}
.console-panel {
  display: flex;
  position: relative;
  align-items: center;
  gap: clamp(20px, 4vw, 74px);
  padding: 20px 32px;
  height: 160px;
  overflow: hidden;
  border: 1px solid #896c44;
  border-radius: 6px;
  margin-bottom: 14px;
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
.console-status span + span { border-left: 1px solid #586567; margin-left: 14px; padding-left: 14px; }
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
html.dark .kpi {
  border: 1px solid var(--edge);
  background: linear-gradient(155deg, #253336, #192528);
  position: relative;
  border-radius: 5px;
  box-shadow: inset 0 1px #ffffff10, 0 3px 4px #0003;
}
html.dark .kpi::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 25%;
  width: 50%;
  height: 4px;
  background: repeating-linear-gradient(90deg, #72817d 0 1px, transparent 1px 6px);
}
html.dark .kpi-num {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 10px;
  font: 700 28px/1.2 Consolas, monospace;
  color: var(--brass);
}
html.dark .kpi:nth-child(n+3):nth-child(-n+4) .kpi-num { color: var(--mint); }
html.dark .kpi-num .el-icon { font-size: 20px; opacity: .87; }
html.dark .card-title { color: #f5d5a6; border-color: var(--edge); }
html.dark .card-title .el-icon { vertical-align: -3px; margin-right: 6px; color: var(--brass); font-size: 17px; }
html.dark .workshop :is(.kpi-label,.tname,.hv,.me-name,.todo-label) { color: var(--paper); }
html.dark .workshop :is(.kpi-sub,.dim,.hk,.towner,.me-row,.me-hint,.todo-foot) { color: var(--subtle); }
html.dark .workshop :is(.kpi-sub,.small,.todo-foot) { font-size: 12px; }
html.dark .workshop :is(.task,.hrow) { border-color: #36464a; }
html.dark .health .hrow { padding: 15px 0; }
html.dark .tasks .el-tag { min-width: 72px; }
html.dark .tno { font-family: Consolas, monospace; color: #c6a36b; }
html.dark .workshop :is(.todo-go,.me-item b) { color: var(--mint); }
html.dark .todo-card {
  --accent: var(--mint);
  background: linear-gradient(115deg, color-mix(in srgb, var(--accent) 7%, #132023), #142024);
  border-color: #415053;
  border-left-color: var(--accent);
  border-radius: 4px;
}
html.dark .todo-card.lv-warning { --accent: #f7b560; }
html.dark .todo-card.lv-danger { --accent: #ff8069; }
html.dark .todo-card .todo-count { color: var(--accent); font-family: Consolas, monospace; }
html.dark .todo-card:is(:hover,:focus-visible) { border-color: var(--accent); box-shadow: 0 4px 14px #0005; }
.me-card { margin-top: 14px; }
.todo-go span { display: inline-block; }
@media (prefers-reduced-motion: no-preference) {
  html[data-motion="full"] .workshop :is(.todo-go span, .console-links span, .todo-card) {
    transition: transform .18s, border-color .2s, box-shadow .2s;
  }
  html[data-motion="full"] .todo-card:is(:hover,:focus-visible) { transform: translateY(-3px); }
  html[data-motion="full"] :is(.todo-card:is(:hover,:focus-visible) .todo-go, .console-links a:hover) span {
    transform: translateX(4px);
  }
}
@media (max-width: 1260px) {
  .console-panel { height: 145px; gap: 22px; }
  .workshop-gauge { right: -72px; }
}
@media (max-width: 1100px) {
  .workshop-gauge { display: none; }
  .console-panel { justify-content: space-between; }
}
@media (max-width: 790px) {
  .console-panel { height: auto; align-items: flex-start; flex-direction: column; }
  .console-links { display: flex; flex-wrap: wrap; }
  .console-status { flex-wrap: wrap; }
}
@media (max-width: 1200px) {
  .kpi-row {
    grid-template-columns: repeat(4, 1fr);
  }
  .grid2 {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 750px) {
  .kpi-row { grid-template-columns: repeat(2, 1fr); }
}
</style>
