<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm
        :fields="searchFields"
        :loading="loading"
        @search="onSearch"
        @reset="onReset"
      >
        <el-button type="primary" plain @click="goMonitor">去设备监测</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" @change="onPageChange">
        <template #status="{ row }">
          <el-tag :type="statusType(row.status)" size="small" effect="light">
            {{ row.status_label || row.status }}
          </el-tag>
        </template>
        <template #capabilities="{ row }">
          <template v-if="row.capabilities && row.capabilities.length">
            <el-tag
              v-for="c in row.capabilities.slice(0, 3)"
              :key="capKey(c)"
              size="small"
              effect="plain"
              class="sw-cap"
            >
              {{ capLabel(c) }}
            </el-tag>
            <span v-if="row.capabilities.length > 3" class="sw-muted">
              +{{ row.capabilities.length - 3 }}
            </span>
          </template>
          <span v-else class="sw-muted">未配置</span>
        </template>
        <template #actions="{ row }">
          <el-button link type="primary" @click="goMonitor(row)">监测曲线</el-button>
          <el-button link type="primary" @click="goAlarm(row)">告警</el-button>
        </template>
      </BaseTable>

      <el-alert
        class="sw-tip"
        type="info"
        :closable="false"
        show-icon
        title="这里是设备台账，看实时曲线请去「设备监测」"
        description="台账只反映设备的静态属性与当前状态；振动/温度/电流的实时曲线在「设备管理 → 设备监测」，告警处理在「设备告警」。"
      />
    </div>
  </div>
</template>

<script setup>
/**
 * 设备台账页（补齐占位页）。
 *
 * 为什么单独做一页：排产要按「工序 → 设备能力」找人找机，
 * 现场要能查到「这台机在哪、能干什么工序、当前什么状态」。
 * 监测曲线与告警是另外两页，这里只做台账视角，避免一页塞太多东西。
 */
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import { fetchEquipments, fetchStepTypes } from '@/api/equipment'

const router = useRouter()
const loading = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})
const stepTypeMap = ref({})

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '设备编码 / 名称' },
  {
    prop: 'status',
    label: '状态',
    type: 'select',
    options: [
      { value: 'normal', label: '正常' },
      { value: 'wearing', label: '磨损' },
      { value: 'abnormal', label: '异常' }
    ]
  },
  { prop: 'workshop', label: '车间', type: 'select', options: [] }
])

const columns = [
  { prop: 'code', label: '设备编码', width: 130 },
  { prop: 'name', label: '设备名称', minWidth: 150 },
  { prop: 'model', label: '型号', width: 130 },
  { prop: 'workshop_name', label: '车间', width: 120 },
  { prop: 'workstation_name', label: '工位', width: 130 },
  { prop: 'agv_load_point', label: '装卸点', width: 100 },
  { prop: 'status', label: '状态', width: 90, slot: 'status' },
  { prop: 'capabilities', label: '可做工序', minWidth: 200, slot: 'capabilities' },
  { prop: 'actions', label: '操作', width: 150, slot: 'actions' }
]

function statusType(status) {
  if (status === 'normal') return 'success'
  if (status === 'wearing') return 'warning'
  return 'danger'
}

function capKey(c) {
  return typeof c === 'string' ? c : c.id || c.step_type || JSON.stringify(c)
}

function capLabel(c) {
  if (typeof c === 'string') return stepTypeMap.value[c] || c
  const code = c.step_type || ''
  // 后端能力项自带中文名（step_type_label），优先用它，省一次字典查询
  const base = c.step_type_label || stepTypeMap.value[code] || code
  const level = c.precision_level_label ? ` · ${c.precision_level_label}` : ''
  return base + level
}

async function load() {
  loading.value = true
  try {
    const data = await fetchEquipments({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || []
    total.value = data.count || 0
  } catch (e) {
    ElMessage.error('设备台账加载失败')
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

function goMonitor() {
  router.push('/equipment/monitor')
}

function goAlarm() {
  router.push('/equipment/alarms')
}

onMounted(async () => {
  await load()
  try {
    // 注意：这个接口不是数组，而是 {step_types: [{value,label}, ...]}
    const data = await fetchStepTypes()
    const list = Array.isArray(data) ? data : data.step_types || data.results || []
    const map = {}
    list.forEach((t) => {
      if (t.value !== undefined) map[t.value] = t.label
      else if (t.code !== undefined) map[t.code] = t.name || t.code
    })
    stepTypeMap.value = map
  } catch (e) {
    console.error('[EquipmentList] 工序类型加载失败', e)
  }
})
</script>

<style scoped>
.sw-muted {
  color: #a0a4ab;
}
.sw-cap {
  margin-right: 4px;
}
.sw-tip {
  margin-top: 12px;
}
</style>
