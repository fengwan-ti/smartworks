<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm :fields="searchFields" :loading="loading" @search="onSearch" />
      <BaseTable
        :columns="columns" :rows="rows" :total="total"
        :page="page" :page-size="pageSize" @change="onPageChange"
      >
        <template #reported_qty="{ row }">
          <span class="wip-qty">{{ row.reported_qty }}</span>
        </template>
      </BaseTable>
    </div>
  </div>
</template>

<script setup>
/** 在制品监控 —— /production/wip/ 按工单+工序聚合报工（不依赖 B）。 */
import { STEP_LABEL } from './stepLabels'
import { computed, onMounted, ref } from 'vue'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import { listWip } from '@/api/production'

const loading = ref(false)
const rows = ref([])
const total = ref(0)
const query = ref({})
const page = ref(1)
const pageSize = ref(10)

const searchFields = ref([
  { prop: 'work_order_id', label: '工单ID', type: 'input' }
])

const columns = computed(() => [
  { prop: 'work_order_id', label: '工单ID', width: 120 },
  { prop: 'operation_seq', label: '工序序号', width: 100 },
  { prop: 'step_type', label: '工序类型', minWidth: 100 },
  { prop: 'reported_qty', label: '累计报工', width: 110, slot: 'reported_qty' },
  { prop: 'good_qty', label: '累计合格', width: 110 },
  { prop: 'defect_qty', label: '累计不良', width: 110 },
  ...(rows.value.some(r => r.wip_qty != null) ? [{ prop: 'wip_qty', label: '在制数量', width: 110 }] : []),
  { prop: 'last_end_time', label: '最近完工', minWidth: 160 }
])

async function load() {
  loading.value = true
  try {
    const data = await listWip({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = (data.results || data || []).map(row => ({
      ...row,
      step_type: STEP_LABEL[row.step_type] || row.step_type || '—',
      reported_qty: row.reported_qty ?? Number((Number(row.good_qty) + Number(row.defect_qty)).toFixed(3)),
      last_end_time: row.last_end_time?.replace('T', ' ').slice(0, 16) || '—'
    }))
    total.value = data.count ?? rows.value.length
  } finally {
    loading.value = false
  }
}

function onSearch(params) {
  query.value = params
  page.value = 1
  load()
}
function onPageChange({ page: p, pageSize: size }) {
  page.value = p
  pageSize.value = size
  load()
}

onMounted(load)
</script>

<style scoped>
.wip-qty {
  font-weight: 700;
  color: var(--el-color-primary);
}
</style>
