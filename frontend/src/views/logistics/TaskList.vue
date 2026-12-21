<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm
        :fields="searchFields"
        :loading="loading"
        @search="onSearch"
        @reset="onReset"
      >
        <el-button type="primary" plain @click="goDispatch">去调度工作台</el-button>
        <el-button plain @click="load">刷新</el-button>
      </SearchForm>

      <el-row :gutter="12" class="sw-kpi">
        <el-col v-for="k in kpis" :key="k.label" :span="4">
          <div class="sw-kpi-item">
            <div class="sw-kpi-label">{{ k.label }}</div>
            <div class="sw-kpi-value">{{ k.value }}</div>
          </div>
        </el-col>
      </el-row>

      <BaseTable :columns="columns" :rows="rows" :total="total" @change="onPageChange">
        <template #task_type_label="{ row }">
          <el-tag size="small" effect="plain" :type="typeTag(row.task_type)">
            {{ row.task_type_label || row.task_type }}
          </el-tag>
        </template>
        <template #route="{ row }">
          <span class="sw-route">
            <b>{{ row.from_node_code || '—' }}</b>
            <span class="sw-muted"> {{ row.from_location || '' }} </span>
            <span class="sw-arrow">→</span>
            <b>{{ row.to_node_code || '—' }}</b>
            <span class="sw-muted"> {{ row.to_location || '' }}</span>
          </span>
        </template>
        <template #status="{ row }">
          <el-tag :type="statusType(row.status)" size="small" effect="light">
            {{ row.status_label || row.status }}
          </el-tag>
        </template>
        <template #distance_mm="{ row }">
          {{ row.distance_mm ? (Number(row.distance_mm) / 1000).toFixed(2) + ' m' : '—' }}
        </template>
        <template #actions="{ row }">
          <el-button v-if="row.status === 'pending'" link type="primary" @click="onAssign(row)">
            派车
          </el-button>
          <el-button
            v-if="row.status === 'assigned'"
            link
            type="primary"
            @click="onStatus(row, 'running')"
          >
            开始
          </el-button>
          <el-button
            v-if="row.status === 'running'"
            link
            type="success"
            @click="onStatus(row, 'done')"
          >
            完成
          </el-button>
          <el-button
            v-if="row.status === 'pending' || row.status === 'assigned'"
            link
            type="danger"
            @click="onStatus(row, 'cancelled')"
          >
            取消
          </el-button>
        </template>
      </BaseTable>

      <el-alert
        class="sw-tip"
        type="info"
        :closable="false"
        show-icon
        title="搬运任务是排产和 AGV 之间的桥"
        description="工单下达后，排产按「工位装卸点」自动派生搬运任务（待派车）。点「派车」由调度算法分配 AGV，之后按 已派车 → 执行中 → 已完成 推进状态。"
      />
    </div>
  </div>
</template>

<script setup>
/**
 * 搬运任务页（补齐占位页）。
 *
 * 之前这张表有 26 条数据，但界面上只能看不能动：
 * 没有入口把「待派车」变成「已派车」，也没有地方推进执行状态。
 * 这一页把状态机摆出来：pending → assigned → running → done。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import { assignTask, changeTaskStatus, fetchTransportTasks } from '@/api/logistics'

const router = useRouter()
const loading = ref(false)
const allRows = ref([])
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '任务号 / 单据号' },
  {
    prop: 'status',
    label: '状态',
    type: 'select',
    options: [
      { value: 'pending', label: '待派车' },
      { value: 'assigned', label: '已派车' },
      { value: 'running', label: '执行中' },
      { value: 'done', label: '已完成' },
      { value: 'cancelled', label: '已取消' }
    ]
  },
  {
    prop: 'task_type',
    label: '类型',
    type: 'select',
    options: [
      { value: 'feed', label: '领料' },
      { value: 'transfer', label: '转序' },
      { value: 'inbound', label: '成品入库' },
      { value: 'return', label: '退料' }
    ]
  }
])

const columns = [
  { prop: 'code', label: '任务号', width: 160 },
  { prop: 'task_type_label', label: '类型', width: 100, slot: 'task_type_label' },
  { prop: 'route', label: '起止（装卸点）', minWidth: 300, slot: 'route' },
  { prop: 'qty', label: '数量', width: 90 },
  { prop: 'priority', label: '优先级', width: 90 },
  { prop: 'status', label: '状态', width: 100, slot: 'status' },
  { prop: 'agv_code', label: '执行 AGV', width: 110 },
  { prop: 'distance_mm', label: '距离', width: 100, slot: 'distance_mm' },
  { prop: 'ref_doc', label: '来源单据', width: 150 },
  { prop: 'actions', label: '操作', width: 170, slot: 'actions' }
]

const kpis = computed(() => {
  const bucket = {}
  allRows.value.forEach((r) => {
    bucket[r.status] = (bucket[r.status] || 0) + 1
  })
  return [
    { label: '任务总数', value: allRows.value.length },
    { label: '待派车', value: bucket.pending || 0 },
    { label: '已派车', value: bucket.assigned || 0 },
    { label: '执行中', value: bucket.running || 0 },
    { label: '已完成', value: bucket.done || 0 },
    { label: '已取消', value: bucket.cancelled || 0 }
  ]
})

function typeTag(t) {
  if (t === 'feed') return 'warning'
  if (t === 'inbound') return 'success'
  if (t === 'return') return 'info'
  return 'primary'
}

function statusType(s) {
  if (s === 'pending') return 'info'
  if (s === 'assigned') return 'warning'
  if (s === 'running') return 'primary'
  if (s === 'done') return 'success'
  return 'danger'
}

async function load() {
  loading.value = true
  try {
    const data = await fetchTransportTasks({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || []
    total.value = data.count || 0
  } catch (e) {
    ElMessage.error('搬运任务加载失败')
  } finally {
    loading.value = false
  }
}

/** 单独拉一页大的用于统计（KPI 卡片要全量计数，不能只看当前页） */
async function loadStats() {
  try {
    const data = await fetchTransportTasks({ page_size: 500 })
    allRows.value = data.results || []
  } catch (e) {
    allRows.value = []
  }
}

function onSearch(values) {
  query.value = values || {}
  page.value = 1
  load()
}

function onReset() {
  query.value = {}
  page.value = 1
  load()
}

function onPageChange({ page: p, pageSize: s }) {
  page.value = p
  pageSize.value = s
  load()
}

async function refreshAll() {
  await Promise.all([load(), loadStats()])
}

async function onAssign(row) {
  try {
    await assignTask(row.id)
    ElMessage.success('已派车')
    refreshAll()
  } catch (e) {
    // 拦截器已提示（常见原因：没有空闲 AGV）
  }
}

async function onStatus(row, status) {
  if (status === 'cancelled') {
    try {
      await ElMessageBox.confirm(`确定取消任务「${row.code}」吗？`, '确认取消', { type: 'warning' })
    } catch (e) {
      return
    }
  }
  try {
    await changeTaskStatus(row.id, { status })
    ElMessage.success('已更新')
    refreshAll()
  } catch (e) {
    // 已提示
  }
}

function goDispatch() {
  router.push('/logistics/dispatch')
}

onMounted(refreshAll)
</script>

<style scoped>
.sw-kpi {
  margin-bottom: 12px;
}
.sw-kpi-item {
  border: 1px solid #e8eaee;
  border-radius: 6px;
  padding: 10px 12px;
  text-align: center;
  background: #fafbfc;
}
.sw-kpi-label {
  font-size: 12px;
  color: #8a8f98;
}
.sw-kpi-value {
  font-size: 20px;
  font-weight: 600;
  color: #162e58;
  margin-top: 4px;
}
.sw-muted {
  color: #a0a4ab;
  font-size: 12px;
}
.sw-route {
  font-size: 13px;
}
.sw-arrow {
  color: #c05a1e;
  margin: 0 6px;
}
.sw-tip {
  margin-top: 12px;
}
</style>
