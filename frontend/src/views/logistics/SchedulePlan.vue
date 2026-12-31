<template>
  <div class="sw-page">
    <div class="sw-metrics">
      <div class="sw-metric">
        <div class="sw-metric__label">预计完工用时</div>
        <div class="sw-metric__value">
          {{ fmtDuration(result.makespan_s) }}
          <span v-if="result.baseline" class="sw-metric__unit">
            / 基线 {{ fmtDuration(result.baseline.makespan_s) }}
          </span>
        </div>
        <div class="sw-metric__foot" v-if="improve.makespan_ratio != null">
          <el-tag :type="improve.makespan_ratio >= 0 ? 'success' : 'warning'" size="small" effect="light">
            {{ improve.makespan_ratio >= 0 ? '缩短' : '延长' }} {{ pct(Math.abs(improve.makespan_ratio)) }}
          </el-tag>
        </div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">空驶率</div>
        <div class="sw-metric__value">
          {{ pct(result.empty_ratio) }}
          <span v-if="result.baseline" class="sw-metric__unit">
            / 基线 {{ pct(result.baseline.empty_ratio) }}
          </span>
        </div>
        <div class="sw-metric__foot">
          <el-tag
            v-if="improve.empty_ratio_delta !== undefined && improve.empty_ratio_delta !== null"
            :type="improve.empty_ratio_delta >= 0 ? 'success' : 'warning'"
            size="small"
            effect="light"
          >
            {{ improve.empty_ratio_delta >= 0 ? '降低' : '升高' }}
            {{ Math.abs(improve.empty_ratio_delta * 100).toFixed(1) }} 个百分点
          </el-tag>
        </div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">任务 / 用车</div>
        <div class="sw-metric__value">{{ result.task_count || 0 }} / {{ result.agv_count || 0 }}</div>
        <div class="sw-metric__foot">
          总里程 {{ fmtMeters((result.total_empty_mm || 0) + (result.total_loaded_mm || 0)) }}
        </div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">调度算法</div>
        <div class="sw-metric__value" style="font-size: 16px; line-height: 1.6">
          {{ algorithmLabel(result.algorithm) }}
        </div>
        <div class="sw-metric__foot" v-if="result.improved_by_search">已优化任务顺序</div>
      </div>
    </div>

    <div class="sw-card">
      <div class="sw-toolbar plan-tools">
        <el-select
          v-model="selectedAgvs"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          placeholder="全部可用车辆"
          aria-label="参与车辆"
          style="width: 218px"
        >
          <el-option
            v-for="a in agvOptions"
            :key="a.code"
            :label="`${a.code} ${a.name}（${a.battery}% ${a.status_label}）`"
            :value="a.code"
            :disabled="!a.is_active"
          />
        </el-select>

        <el-select
          v-model="selectedTasks"
          multiple
          collapse-tags
          collapse-tags-tooltip
          filterable
          clearable
          placeholder="全部待派任务"
          aria-label="调度任务"
          style="width: 245px"
        >
          <el-option
            v-for="t in taskOptions"
            :key="t.code"
            :label="`${t.code} ${t.from_node_code}→${t.to_node_code} P${t.priority}`"
            :value="t.code"
          />
        </el-select>

        <span class="sw-sub">任务上限</span>
        <el-input-number v-model="limit" :min="1" :max="200" :step="5"
                         aria-label="任务上限" style="width: 126px" />

        <el-select v-model="solver" aria-label="调度算法" :disabled="computing || applying" style="width: 176px">
          <el-option label="贪心插入 + 任务重排" value="greedy" />
          <el-option label="CP-SAT 分配与排序" value="cpsat" />
        </el-select>
        <el-button type="primary" :loading="computing" :disabled="applying" @click="onCompute(false)">生成草案</el-button>
        <el-button type="success" :loading="applying" :disabled="computing" @click="onCompute(true)">
          计算并下发
        </el-button>
        <el-button @click="$router.push('/logistics/agv-map')">AGV 地图</el-button>
      </div>
      <div class="plan-caption" v-if="hasPlan">
        <strong>车辆任务分配</strong>
        <span>{{ result.plan_code }}</span>
        <el-tag size="small" :type="appliedPlan ? 'success' : 'info'">
          {{ appliedPlan ? '已下发' : '草案' }}
        </el-tag>
      </div>
      <el-empty v-if="!hasPlan" :image-size="68" :description="loadingHistory ? '正在加载方案' : '暂无调度方案'" />
      <div v-else class="sw-plans">
        <div v-for="p in result.plans" :key="p.agv_code" class="sw-plan">
          <div class="sw-plan__head">
            <span class="sw-plan__title">{{ p.agv_code }} {{ p.agv_name }}</span>
            <el-tag size="small" effect="plain">{{ p.task_count }} 单</el-tag>
            <el-tag v-if="!p.task_count" size="small" type="info">空闲</el-tag>
          </div>
          <div class="sw-plan__meta">
            起点 {{ p.start_node }} · 空驶 {{ fmtMeters(p.empty_mm) }} ·
            载货 {{ fmtMeters(p.loaded_mm) }} · 用时 {{ fmtDuration(p.elapsed_s) }}
          </div>

          <el-timeline v-if="p.tasks?.length" style="padding-left: 4px; margin-top: 8px">
            <el-timeline-item
              v-for="(t, i) in p.tasks"
              :key="t.code"
              :timestamp="`第 ${i + 1} 单 · ${t.code}`"
              placement="top"
              size="normal"
            >
              <span class="sw-plan__flow">{{ t.from_location }} → {{ t.to_location }}</span>
              <span class="sw-sub">　{{ taskLabels[t.task_type] || t.task_type }} · {{ t.qty }} 件 · P{{ t.priority }}</span>
            </el-timeline-item>
          </el-timeline>
        </div>
      </div>

      <el-alert
        v-if="result.unassigned?.length"
        type="warning"
        :closable="false"
        show-icon
        style="margin-top: 12px"
        :title="`${result.unassigned.length} 条任务无法安排`"
        :description="result.unassigned.map((u) => `${u.code}：${u.reason}`).join('；')"
      />
    </div>

    <div class="sw-card" style="margin-top: 12px">
      <div class="sw-toolbar">
        <strong style="font-size: 14px">历史方案</strong>
        <el-button :loading="loadingHistory" style="margin-left: auto" @click="loadHistory">刷新历史</el-button>
      </div>
      <BaseTable :columns="historyColumns" :rows="history" :total="historyTotal"
                 :page="historyPage" :page-size="historyPageSize" @change="onHistoryPage">
        <template #algorithm="{ row }">
          <el-tag size="small" :type="row.status === 'applied' ? 'success' : 'info'" effect="light">
            {{ row.status_label }}
          </el-tag>
        </template>
        <template #gap="{ row }">
          <span v-if="row.kpi?.baseline_makespan_s">
            {{ fmtDuration(row.kpi.makespan_s) }} / {{ fmtDuration(row.kpi.baseline_makespan_s) }}
          </span>
          <span v-else class="sw-sub">—</span>
        </template>
        <template #created="{ row }">
          {{ String(row.created_at || '').replace('T', ' ').slice(0, 16) }}
        </template>
        <template #actions="{ row }">
          <el-button link type="primary" @click="openHistory(row)">查看</el-button>
        </template>
      </BaseTable>
    </div>

    <el-drawer v-model="historyVisible" title="方案详情" size="520px">
      <template v-if="historyCurrent">
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="方案编号">{{ historyCurrent.code }}</el-descriptions-item>
          <el-descriptions-item label="算法">{{ algorithmLabel(historyCurrent.algorithm) }}</el-descriptions-item>
          <el-descriptions-item label="任务 / 用车">
            {{ historyCurrent.task_count }} / {{ historyCurrent.agv_count }}
          </el-descriptions-item>
          <el-descriptions-item label="预计用时">
            {{ fmtDuration(historyCurrent.kpi?.makespan_s) }}
            （基线 {{ fmtDuration(historyCurrent.kpi?.baseline_makespan_s) }}）
          </el-descriptions-item>
          <el-descriptions-item label="空驶率">
            {{ pct(historyCurrent.kpi?.empty_ratio) }}
            （基线 {{ pct(historyCurrent.kpi?.baseline_empty_ratio) }}）
          </el-descriptions-item>
        </el-descriptions>

        <div v-for="p in historyCurrent.detail?.plans || []" :key="p.agv_code"
             style="margin-top: 14px">
          <div class="sw-plan__title">{{ p.agv_code }} {{ p.agv_name }}</div>
          <div class="sw-sub" style="margin: 4px 0">
            空驶 {{ fmtMeters(p.empty_mm) }} · 载货 {{ fmtMeters(p.loaded_mm) }} ·
            用时 {{ fmtDuration(p.elapsed_s) }}
          </div>
          <el-tag
            v-for="code in p.seq || []"
            :key="code"
            size="small"
            style="margin: 2px 4px 2px 0"
            effect="plain"
          >
            {{ code }}
          </el-tag>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import BaseTable from '@/components/BaseTable.vue'
import {
  buildSchedule,
  fetchAgvs,
  fetchSchedulePlan,
  fetchSchedulePlans,
  fetchTransportTasks
} from '@/api/logistics'

const computing = ref(false)
const applying = ref(false)
const result = ref({})
const history = ref([])
const historyTotal = ref(0)
const historyPage = ref(1)
const historyPageSize = ref(10)
const loadingHistory = ref(false)

// 三个筛选条件：都留空 = 全部可用车 + 全部待派任务
const selectedAgvs = ref([])
const selectedTasks = ref([])
const limit = ref(50)
const solver = ref('cpsat')
const agvOptions = ref([])
const taskOptions = ref([])

const historyVisible = ref(false)
const historyCurrent = ref(null)
const appliedPlan = ref(false)
const taskLabels = { feed: '领料', transfer: '转序', inbound: '成品入库', return: '退料' }

function algorithmLabel(name) {
  if (name === 'cpsat_route') return 'CP-SAT 分配与排序'
  if (name === 'greedy_insertion+relocate') return '贪心插入 + 任务重排'
  if (name === 'nearest_agv') return '就近派车'
  return name || '—'
}

const hasPlan = computed(() => (result.value.plans || []).length > 0)
const improve = computed(() => result.value.improvement || {})

const historyColumns = [
  { prop: 'code', label: '方案编号', width: 160 },
  { prop: 'algorithm', label: '状态', width: 100, slot: 'algorithm' },
  { prop: 'task_count', label: '任务数', width: 90 },
  { prop: 'agv_count', label: '用车', width: 80 },
  { prop: 'gap', label: '预计用时 / 基线', minWidth: 200, slot: 'gap' },
  { prop: 'created_at', label: '计算时间', width: 150, slot: 'created' },
  { prop: 'actions', label: '操作', width: 80, slot: 'actions' }
]

function fmtDuration(seconds) {
  if (seconds == null) return '—'
  const s = Number(seconds)
  if (s < 59.95) return `${s.toFixed(1)} 秒`
  const m = Math.floor(Math.round(s) / 60)
  const rest = Math.round(s) % 60
  if (m < 60) return `${m} 分 ${rest} 秒`
  return `${Math.floor(m / 60)} 时 ${m % 60} 分`
}

/** 毫米 → 米。库里全是 mm（整数、不丢精度），展示时才换算 */
function fmtMeters(mm) {
  return `${(Number(mm || 0) / 1000).toFixed(1)} m`
}

function pct(value) {
  if (value === null || value === undefined) return '—'
  return `${(Number(value) * 100).toFixed(1)}%`
}

async function onCompute(apply) {
  if (computing.value || applying.value) return
  if (limit.value == null) limit.value = 50
  if (apply) {
    const confirmed = await ElMessageBox.confirm(
      '确认计算新方案并派车？',
      '计算并下发',
      { confirmButtonText: '下发', cancelButtonText: '取消', type: 'warning' }
    ).catch(() => false)
    if (!confirmed) return
    applying.value = true
  } else {
    computing.value = true
  }

  try {
    const payload = {
      apply,
      limit: limit.value,
      agv_codes: selectedAgvs.value,
      task_codes: selectedTasks.value,
      solver: solver.value,
      time_limit: 10
    }
    const data = await buildSchedule(payload)
    appliedPlan.value = apply
    if (apply) {
      result.value = data.plan || {}
      ElMessage.success(`已下发 ${data.apply?.applied_count || 0} 条任务`)
    } else {
      result.value = data || {}
      ElMessage.success('调度草案已生成')
    }
    await Promise.all([loadHistory(), loadOptions()])
  } catch (e) {
    // request.js 已提示；14505/14506 这类业务错误会直接显示后端原文
  } finally {
    computing.value = false
    applying.value = false
  }
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    const data = await fetchSchedulePlans({ page: historyPage.value, page_size: historyPageSize.value })
    history.value = (data && data.results) || []
    historyTotal.value = (data && data.count) || 0
    // 第一页且还没算过方案时，把最近一次方案带进上面的大盘（只读展示，不改任务状态）
    if (historyPage.value === 1 && !hasPlan.value && history.value.length) {
      await loadPlanDetail(history.value[0])
    }
  } catch (e) {
    console.error('[SchedulePlan] 历史方案加载失败', e)
  } finally {
    loadingHistory.value = false
  }
}

/** 把某条历史方案的 detail 铺到大盘上（detail 里的字段与算完返回的一致）。 */
async function loadPlanDetail(row) {
  try {
    const data = await fetchSchedulePlan(row.id)
    const detail = (data && data.detail) || {}
    if (hasPlan.value || !detail.plans?.length) return
    result.value = { ...detail, plan_code: data.code || row.code }
    appliedPlan.value = data.status === 'applied'
  } catch (e) {
    console.error('[SchedulePlan] 方案详情加载失败', e)
  }
}

function onHistoryPage({ page, pageSize }) {
  historyPage.value = page
  historyPageSize.value = pageSize || 10
  loadHistory()
}

function openHistory(row) {
  historyCurrent.value = row
  historyVisible.value = true
}

/** 下拉数据：车全部拉（一般就 3 台），任务只拉待派车的。 */
async function loadOptions() {
  try {
    const [agvData, taskData] = await Promise.all([
      fetchAgvs({ page_size: 50 }),
      fetchTransportTasks({ status: 'pending', page_size: 200 })
    ])
    agvOptions.value = (agvData && agvData.results) || []
    taskOptions.value = (taskData && taskData.results) || []
  } catch (e) {
    console.error('[SchedulePlan] 下拉数据加载失败', e)
  }
}

onMounted(() => {
  loadOptions()
  loadHistory()
})
</script>

<style scoped>
.plan-tools, .plan-caption {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.plan-caption {
  border-top: 1px solid var(--el-border-color-light);
  padding: 14px 0;
  font-size: 14px;
}
.plan-caption span { font-variant-numeric: tabular-nums; }
.plan-tools .el-button + .el-button { margin: 0; }
.sw-plans {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
  gap: 12px;
}

.sw-plan {
  border: 1px solid var(--el-border-color-light);
  border-radius: var(--sw-radius);
  padding: 12px 14px;
}

.sw-plan__head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.sw-plan__title {
  font-weight: 600;
  color: var(--sw-primary);
  font-size: 14px;
}

.sw-plan__meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.sw-plan__flow {
  font-size: 13px;
  color: var(--el-text-color-primary);
}
</style>
