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

      <BaseTable :columns="columns" :rows="rows" :total="total" @change="onPageChange">
        <template #status="{ row }">
          <el-tag :type="statusType(row.status)" size="small" effect="light">
            {{ row.status_label || row.status }}
          </el-tag>
        </template>
        <template #battery="{ row }">
          <el-progress
            :percentage="batteryPct(row.battery)"
            :status="batteryPct(row.battery) < 30 ? 'exception' : undefined"
            :stroke-width="12"
            style="width: 120px"
          />
        </template>
        <template #current_node_code="{ row }">
          <el-tag v-if="row.current_node_code" size="small" effect="plain">
            {{ row.current_node_code }}
          </el-tag>
          <span v-else class="sw-muted">—</span>
        </template>
        <template #actions="{ row }">
          <el-button
            link
            type="primary"
            :disabled="row.status === 'charging' || row.status === 'running'"
            @click="onCharge(row)"
          >
            送充电
          </el-button>
        </template>
      </BaseTable>

      <el-alert
        class="sw-tip"
        type="info"
        :closable="false"
        show-icon
        title="电量与载重是调度算法的输入"
        description="待派车任务只会分给「空闲」的车；载重不足（qty 超过 capacity_kg）会被跳过；电量低于 30% 建议先送充电。这些约束都写在 AGV 调度算法里。"
      />
    </div>
  </div>
</template>

<script setup>
/**
 * AGV 台账页（补齐占位页）。
 *
 * 现状：AGV 数据早就有了（3 台车），但没有台账页，
 * 只能在调度工作台里间接看到车牌号。
 * 这一页补的是「车在哪、几格电、能拉多重、什么状态」。
 */
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import { chargeAgv, fetchAgvs } from '@/api/logistics'

const router = useRouter()
const loading = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '编号 / 名称' },
  {
    prop: 'status',
    label: '状态',
    type: 'select',
    options: [
      { value: 'idle', label: '空闲' },
      { value: 'running', label: '运行中' },
      { value: 'charging', label: '充电中' },
      { value: 'maintenance', label: '维护中' }
    ]
  }
])

const columns = [
  { prop: 'code', label: 'AGV 编号', width: 120 },
  { prop: 'name', label: '名称', minWidth: 150 },
  { prop: 'status', label: '状态', width: 100, slot: 'status' },
  { prop: 'battery', label: '电量', width: 150, slot: 'battery' },
  { prop: 'current_node_code', label: '当前位置', width: 110, slot: 'current_node_code' },
  { prop: 'capacity_kg', label: '载重(kg)', width: 110 },
  { prop: 'speed', label: '速度(mm/s)', width: 120 },
  { prop: 'actions', label: '操作', width: 110, slot: 'actions' }
]

function statusType(status) {
  if (status === 'idle') return 'success'
  if (status === 'running') return 'primary'
  if (status === 'charging') return 'warning'
  return 'danger'
}

function batteryPct(v) {
  const n = Number(v)
  if (Number.isNaN(n)) return 0
  return Math.max(0, Math.min(100, Math.round(n)))
}

async function load() {
  loading.value = true
  try {
    const data = await fetchAgvs({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || data || []
    total.value = data.count || rows.value.length
  } catch (e) {
    ElMessage.error('AGV 台账加载失败')
  } finally {
    loading.value = false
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

async function onCharge(row) {
  try {
    await chargeAgv(row.id)
    ElMessage.success(`${row.code} 已送充电`)
    load()
  } catch (e) {
    // 拦截器已提示
  }
}

function goDispatch() {
  router.push('/logistics/dispatch')
}

onMounted(load)
</script>

<style scoped>
.sw-muted {
  color: #a0a4ab;
}
.sw-tip {
  margin-top: 12px;
}
</style>
