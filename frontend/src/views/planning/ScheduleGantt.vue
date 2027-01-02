<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="head">
        <div class="title">排产方案</div>
        <div class="actions">
          <el-select v-model="mpsId" placeholder="选择主生产计划" style="width: 220px">
            <el-option v-for="m in mpsList" :key="m.id" :label="`${m.code}（${m.period || m.name || m.code}）`" :value="m.id" />
          </el-select>
          <el-date-picker v-model="startDate" type="date" value-format="YYYY-MM-DD" placeholder="计划起始" style="width: 140px" />
          <el-select v-model="solver" aria-label="排产算法" :disabled="running" style="width: 150px">
            <el-option label="规则排产" value="rule" />
            <el-option label="CP-SAT 优化" value="cpsat" />
          </el-select>
          <el-button type="primary" :loading="running" :disabled="!mpsId || !startDate" @click="run">运行排产</el-button>
          <el-button @click="loadLatest">刷新</el-button>
        </div>
      </div>
      <template v-if="plan">
        <div class="plan-line">
          <b :title="plan.name">{{ plan.code }}</b>
          <el-tag :type="plan.status === 'confirmed' ? 'success' : 'info'" size="small">
            {{ plan.status === 'confirmed' ? '已确认' : '草稿' }}
          </el-tag>
          <span v-if="plan.mps_code">{{ plan.mps_code }}</span>
          <span>起始 {{ fmt(plan.start_at) }}</span>
          <span v-if="legs.length" class="legs-tip">转序 {{ legs.length }} 段</span>
          <div class="plan-actions">
            <el-button v-if="plan.status === 'draft'" type="primary" plain @click="confirmPlanRow">确认方案</el-button>
            <el-button type="success" :loading="deriving" :disabled="!legs.length" @click="deriveTransport">生成搬运任务</el-button>
          </div>
        </div>
        <div class="kpi-row">
          <div class="kpi"><div class="kpi-num">{{ plan.kpi.work_order_count ?? '-' }}</div><div class="kpi-label">工单数</div></div>
          <div class="kpi"><div class="kpi-num">{{ plan.kpi.operation_count ?? '-' }}</div><div class="kpi-label">工序数</div></div>
          <div class="kpi"><div class="kpi-num">{{ plan.kpi.changeover_count ?? '-' }}</div><div class="kpi-label">换型次数</div></div>
          <div class="kpi"><div class="kpi-num">{{ plan.kpi.on_time_rate ?? '-' }}%</div><div class="kpi-label">准时率</div></div>
          <div class="kpi"><div class="kpi-num">{{ plan.kpi.makespan_hours ?? '-' }}h</div><div class="kpi-label">总跨度</div></div>
          <div class="kpi"><div class="kpi-num">{{ plan.kpi.equipment_used ?? '-' }}</div><div class="kpi-label">使用设备</div></div>
        </div>
        <el-alert v-if="plan.kpi.warnings && plan.kpi.warnings.length" type="warning" :closable="false" show-icon
          :title="plan.kpi.warnings.join('；')" style="margin-bottom: 10px" />

        <el-alert v-if="legWarnings.length" type="warning" :closable="false" show-icon
          :title="`${legWarnings.length} 段未绑定工位 · ` + legWarnings.slice(0, 2).join('、')"
          style="margin-bottom: 8px" />

        <div class="gantt-title">
          <b>工序甘特图</b>
          <span v-for="type in visibleSteps" :key="type">
            <i :style="{ background: stepColor(type) }"></i>{{ STEP_LABEL[type] || type }}
          </span>
        </div>
        <div ref="chartEl" class="gantt" :style="{ height: chartHeight + 'px' }"></div>

        <div class="bottom-grid">
          <div>
            <el-divider content-position="left">工单</el-divider>
            <el-table :data="workOrders" border size="small">
              <el-table-column prop="code" label="工单号" width="130" />
              <el-table-column prop="product_code" label="产品" width="120" />
              <el-table-column prop="qty" label="数量" width="90" align="right" />
              <el-table-column prop="due_date" label="交期" width="110" />
              <el-table-column prop="status" label="状态" width="90">
                <template #default="{ row }">{{ ORDER_STATUS[row.status] || row.status }}</template>
              </el-table-column>
              <el-table-column label="操作工" min-width="120">
                <template #default="{ row }">
                  {{ (row.operations || []).map((o) => o.operator || '—').join(' / ') }}
                </template>
              </el-table-column>
              <el-table-column label="计划" min-width="180">
                <template #default="{ row }">{{ fmt(row.plan_start) }} → {{ fmt(row.plan_end) }}</template>
              </el-table-column>
              <el-table-column label="派工" width="100" fixed="right">
                <template #default="{ row }">
                  <el-button link type="primary" @click="doAutoAssign(row)">自动派工</el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
          <div>
            <el-divider content-position="left">设备负荷</el-divider>
            <el-table :data="loadRows" border size="small">
              <el-table-column prop="name" label="设备" />
              <el-table-column prop="load" label="负荷%" width="100" align="right">
                <template #default="{ row }">{{ row.load }}%</template>
              </el-table-column>
            </el-table>
          </div>
        </div>

        <el-divider content-position="left">逐道工序选择说明</el-divider>
        <div class="explain-hint">为什么这道工序排到这台设备：候选设备、当前负载、换型来源与计划时段。</div>
        <el-table :data="explanations" border size="small" max-height="340">
          <el-table-column prop="work_order" label="工单" width="118" />
          <el-table-column prop="seq" label="序" width="46" />
          <el-table-column prop="step_label" label="工序" width="104" />
          <el-table-column label="选中设备" width="150">
            <template #default="{ row }">
              <span v-if="row.is_equipment_free">—（不占设备）</span>
              <span v-else>{{ row.equipment_code }} {{ row.equipment_name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="候选设备（负载）" min-width="210">
            <template #default="{ row }">
              <span v-if="row.is_equipment_free">人工 / 外协</span>
              <template v-else>
                <span v-for="c in row.candidates" :key="c.equipment_id" class="cand"
                  :class="{ chosen: c.chosen }">{{ c.code }}（{{ c.load_pct }}%）</span>
              </template>
            </template>
          </el-table-column>
          <el-table-column label="换型" width="82">
            <template #default="{ row }">
              {{ row.changeover_minutes ? row.changeover_minutes + ' 分' : '—' }}
            </template>
          </el-table-column>
          <el-table-column label="为什么" min-width="280">
            <template #default="{ row }">
              <div>{{ row.reason }}</div>
              <div v-for="(t, i) in row.notes" :key="i" class="explain-note">{{ t }}</div>
            </template>
          </el-table-column>
        </el-table>
      </template>
      <el-empty v-else description="暂无排产方案" />
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { forgeTheme, reducedMotion } from '@/composables/useMotion'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { STEP_LABEL } from '@/views/production/stepLabels'
import { fetchMpsList } from '@/api/order'
import {
  autoAssignWorkOrder, confirmPlan, deriveTransportTasks, fetchEquipments,
  fetchPlanExplanations, fetchPlanGantt, fetchPlans, fetchTransportLegs,
  fetchWorkOrders, runSchedule,
} from '@/api/planning'

const COLORS = {
  cutting: '#909399', rough_turning: '#409eff', finish_turning: '#79bbff',
  milling: '#67c23a', slot_milling: '#95d475', gear_milling: '#b88230',
  drilling: '#e6a23c', grinding: '#f56c6c', deburring: '#d4a017',
  cleaning: '#17b3a3', inspection: '#9254de',
}
const BRASS_COLORS = {
  cutting: '#b1c0c0', rough_turning: '#5fb5cc', finish_turning: '#97d9ff', milling: '#52c9b0',
  slot_milling: '#a3d377', gear_milling: '#cd8b62', drilling: '#efb761', grinding: '#ff8069',
  deburring: '#ffd793', cleaning: '#7ad8de', inspection: '#c1a2ff',
}
const ORDER_STATUS = {
  draft: '草稿', planned: '已排产', released: '已下达', in_production: '生产中',
  completed: '已完工', closed: '已关闭', cancelled: '已取消',
}
const stepColor = type => (forgeTheme.value ? BRASS_COLORS : COLORS)[type] || '#579ed6'

const mpsList = ref([])
const mpsId = ref(null)
const startDate = ref(new Date().toISOString().slice(0, 10))
const solver = ref('rule')
const running = ref(false)
const deriving = ref(false)
const plan = ref(null)
const legs = ref([])
const legWarnings = ref([])
const bars = ref([])
const visibleSteps = computed(() => [...new Set(bars.value.map(b => b.step_type))])
const chartHeight = computed(() => Math.max(210, Math.min(620, new Set(bars.value.map(b => b.work_order)).size * 34 + 74)))
const workOrders = ref([])
const loadRows = ref([])
const explanations = ref([])
const chartEl = ref(null)
let chart = null

function fmt(v) { return v ? String(v).replace('T', ' ').slice(0, 16) : '—' }

async function loadMps() {
  const data = await fetchMpsList({ page: 1, page_size: 50 })
  mpsList.value = data.results || []
  if (!mpsId.value && mpsList.value.length) mpsId.value = mpsList.value[0].id
}

async function run() {
  if (!mpsId.value) { ElMessage.warning('请先选择 MPS'); return }
  running.value = true
  try {
    const startAt = `${startDate.value}T08:00:00+08:00`
    const created = await runSchedule({
      mps_id: mpsId.value, start_at: startAt, solver: solver.value, time_limit: 10,
    })
    ElMessage.success(`已生成方案 ${created.code}`)
    await showPlan(created)
  } finally { running.value = false }
}

async function loadLatest() {
  const data = await fetchPlans({ page: 1, page_size: 1 })
  const latest = (data.results || [])[0]
  if (latest) await showPlan(latest)
}

async function showPlan(p) {
  plan.value = p
  const [gantt, wos, eqs, legData] = await Promise.all([
    fetchPlanGantt(p.id),
    fetchWorkOrders({ page: 1, page_size: 100, mps: p.mps }),
    fetchEquipments({ page: 1, page_size: 100 }),
    fetchTransportLegs(p.id),
  ])
  bars.value = gantt.bars || []
  legs.value = legData.legs || []
  legWarnings.value = legData.warnings || []
  workOrders.value = wos.results || []
  const eqMap = {}
  for (const e of (eqs.results || eqs || [])) eqMap[e.id] = e.code
  loadRows.value = Object.entries(p.kpi.equipment_load || {}).map(([id, load]) => ({
    name: eqMap[id] || `设备#${id}`, load,
  }))
  // 逐道工序选择说明；接口失败不影响甘特图展示
  try {
    const data = await fetchPlanExplanations(p.id)
    explanations.value = data.explanations || []
  } catch (e) {
    explanations.value = []
  }
  await nextTick()
  renderChart()
}

function renderChart() {
  if (!chartEl.value) return
  if (!chart) chart = echarts.init(chartEl.value)
  else chart.resize()
  const forge = forgeTheme.value
  const ink = forge ? '#c3d1ca' : '#536477'
  const grid = forge ? '#38494c' : '#e4e7ed'
  const rows = [...new Set(bars.value.map((b) => b.work_order))]
  const data = bars.value.map((b) => ({
    name: `${b.work_order} ${STEP_LABEL[b.step_type] || b.step_type}`,
    value: [rows.indexOf(b.work_order), new Date(b.start).getTime(), new Date(b.end).getTime()],
    itemStyle: { color: stepColor(b.step_type) },
    detail: b,
  }))
  chart.setOption({
    animation: !reducedMotion.value,
    animationDuration: 400,
    tooltip: {
      renderMode: 'richText',
      backgroundColor: forge ? '#111c20' : '#fff', borderColor: grid, textStyle: { color: ink },
      formatter: (p) => {
        const b = p.data.detail
        return `${b.work_order} · ${b.product} ${b.product_name}\n`
          + `#${b.seq} ${STEP_LABEL[b.step_type] || b.step_type} ${b.step_label ? '· ' + b.step_label : ''}\n`
          + `设备 ${b.equipment || '不占设备'}\n`
          + `${fmt(b.start)} → ${fmt(b.end)}${b.changeover_minutes ? '（含换型 ' + b.changeover_minutes + ' 分）' : ''}`
      },
    },
    grid: { left: 120, right: 24, top: 20, bottom: 40 },
    xAxis: { type: 'time', axisLabel: {
      color: ink, hideOverlap: true,
      formatter: v => new Date(v).toLocaleString('zh-CN', {
        timeZone: 'Asia/Shanghai', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false,
      }),
    }, splitLine: { lineStyle: { color: grid } } },
    yAxis: { type: 'category', data: rows, axisLabel: { fontSize: 11, color: ink },
      splitLine: { show: true, lineStyle: { color: grid } } },
    series: [{
      type: 'custom',
      renderItem: (params, api) => {
        const y = api.value(0)
        const start = api.coord([api.value(1), y])
        const end = api.coord([api.value(2), y])
        const height = api.size([0, 1])[1] * 0.55
        return {
          type: 'rect',
          shape: { x: start[0], y: start[1] - height / 2, width: Math.max(end[0] - start[0], 2), height },
          style: api.style(),
        }
      },
      encode: { x: [1, 2], y: 0 },
      data,
    }],
  })
}

async function doAutoAssign(row) {
  const data = await autoAssignWorkOrder(row.id)
  ElMessage.success(`派工：成功 ${data.assigned.length} 道，跳过 ${data.skipped.length} 道`)
  if (data.skipped.length) {
    ElMessage.warning(data.skipped.map((s) => `工序${s.seq} ${s.reason}`).join('；'))
  }
  await showPlan(plan.value)
}

async function deriveTransport() {
  if (!plan.value || !legs.value.length) { ElMessage.warning('先运行排产'); return }
  deriving.value = true
  try {
    const data = await deriveTransportTasks({ plan: plan.value.code, legs: legs.value })
    const failed = (data.failed && data.failed.length) || 0
    ElMessage.success(`搬运任务：新建 ${data.created}，已存在 ${data.existed}，失败 ${failed}`)
    if (failed) ElMessage.warning('部分搬运任务生成失败')
  } finally { deriving.value = false }
}

async function confirmPlanRow() {
  plan.value = await confirmPlan(plan.value.id)
  ElMessage.success('方案已确认')
}

function onResize() { chart && chart.resize() }
watch([forgeTheme, reducedMotion], renderChart, { flush: 'post' })

onMounted(async () => {
  window.addEventListener('resize', onResize)
  await loadMps()
  await loadLatest()
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  if (chart) { chart.dispose(); chart = null }
})
</script>

<style scoped>
.explain-hint { font-size: 12px; color: #8a94a6; margin-bottom: 8px; }
.cand { display: inline-block; padding: 1px 6px; margin: 1px 4px 1px 0; border: 1px solid var(--el-border-color-lighter, #dfe3e8); border-radius: 10px; font-size: 12px; color: #4a5a70; }
.cand.chosen { border-color: #0b7b84; background: #eef8f8; color: #0b7b84; font-weight: 600; }
.explain-note { font-size: 12px; color: #8a94a6; line-height: 1.5; }
.head, .plan-line, .actions, .plan-actions, .gantt-title {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
}
.head { justify-content: space-between; padding-bottom: 14px; border-bottom: 1px solid var(--el-border-color); }
.title { font-size: 16px; font-weight: 600; color: var(--sw-primary); }
.plan-actions { margin-left: auto; }
.plan-actions .el-button, .actions .el-button { margin-left: 0; }
.kpi-row { display: flex; gap: 12px; margin: 6px 0 12px; flex-wrap: wrap; }
.kpi { flex: 1; min-width: 100px; background: var(--well, #f5f7fa); border-radius: 5px; padding: 10px 12px; border-left: 3px solid var(--sw-primary); }
.kpi-num { font-size: 20px; font-weight: 600; color: var(--sw-primary); }
.kpi-label { font-size: 12px; color: var(--el-text-color-secondary); }
.plan-line { font-size: 13px; color: var(--el-text-color-regular); margin: 14px 0; }
.legs-tip { color: var(--el-color-success); }
.gantt-title { font-size: 13px; margin: 16px 0 10px; }
.gantt-title span { color: var(--el-text-color-secondary); font-size: 12px; }
.gantt-title i { display: inline-block; width: 9px; height: 9px; margin-right: 5px; border-radius: 2px; }
.gantt { width: 100%; background: var(--well, transparent); border: 1px solid var(--el-border-color-light); border-radius: 4px; }
.bottom-grid { display: grid; grid-template-columns: minmax(0, 3fr) minmax(245px, 1fr); gap: 16px; margin-top: 8px; }
@media (max-width: 1300px) { .bottom-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
