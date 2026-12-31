<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="sw-head">
        <div class="sw-actions">
          <el-select v-model="kind" aria-label="库存类别" style="width: 126px" @change="load">
            <el-option label="全部库存" value="all" />
            <el-option label="原料" value="material" />
            <el-option label="成品" value="product" />
          </el-select>
          <el-date-picker
            v-model="asOf"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="统计基准日"
            style="width: 170px"
            @change="load"
          />
          <el-button type="primary" :loading="loading" @click="load">刷新</el-button>
        </div>
        <div class="sw-summary">
          <span>基准日 <b>{{ summary.as_of || '—' }}</b></span>
          <span>在库批次 <b>{{ summary.batch_count ?? '—' }}</b></span>
          <span>在库总量 <b>{{ summary.total_qty == null ? '—' : fmt(summary.total_qty) }}</b></span>
        </div>
      </div>

      <div class="sw-buckets">
        <button v-for="(b, i) in buckets" :key="b.label" type="button"
                class="sw-bucket" :class="bucketClass(i)" :aria-pressed="selectedBucket === b.label"
                @click="selectedBucket = selectedBucket === b.label ? '' : b.label">
          <div class="sw-bucket-label">{{ b.label }}</div>
          <div class="sw-bucket-qty">{{ fmt(b.qty) }}</div>
          <div class="sw-bucket-meta">
            {{ b.batch_count }} 个批次 ｜ 占比 {{ b.ratio }}%
          </div>
          <el-progress
            :percentage="Math.min(100, Number(b.ratio) || 0)"
            :show-text="false"
            :stroke-width="6"
            :color="bucketColor(i)"
          />
        </button>
      </div>

      <div class="sw-toolbar batch-bar">
        <strong>批次明细</strong>
        <el-tag v-if="selectedBucket" closable @close="selectedBucket = ''">{{ selectedBucket }}</el-tag>
        <span class="sw-sub">{{ visibleItems.length }} 个批次</span>
        <el-tag v-if="summary.over_90_qty > 0" type="warning">超 90 天库存 {{ fmt(summary.over_90_qty) }}</el-tag>
      </div>
      <BaseTable
        v-loading="loading"
        :columns="columns"
        :rows="visibleItems"
        :total="visibleItems.length"
        :show-pagination="false"
      >
        <template #kind="{ row }">
          <el-tag :type="row.product_code ? 'success' : 'info'" size="small">
            {{ row.product_code ? '成品' : '原料' }}
          </el-tag>
        </template>
        <template #item_code="{ row }">
          {{ row.product_code || row.material_code || '—' }}
          <span class="sw-sub" v-if="row.product_name || row.material_name"> · {{ row.product_name || row.material_name }}</span>
        </template>
        <template #age_days="{ row }">
          <el-tag :type="ageType(row.age_days)" size="small" effect="light">
            {{ row.age_days }} 天
          </el-tag>
        </template>
        <template #qty="{ row }">
          <b>{{ fmt(row.qty) }}</b>
        </template>
      </BaseTable>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import BaseTable from '@/components/BaseTable.vue'
import { stockAging } from '@/api/inventory'

const loading = ref(false)
const summary = ref({})
const items = ref([])
const asOf = ref('')
const kind = ref('all')
const selectedBucket = ref('')
const visibleItems = computed(() => selectedBucket.value
  ? items.value.filter(row => row.bucket === selectedBucket.value)
  : items.value)

const columns = [
  { prop: 'batch_no', label: '批次号', width: 180 },
  { prop: 'kind', label: '类别', width: 100, slot: 'kind' },
  { prop: 'item_code', label: '物料 / 产品', minWidth: 200, slot: 'item_code' },
  { prop: 'in_date', label: '入库日期', width: 120 },
  { prop: 'age_days', label: '库龄', width: 110, slot: 'age_days' },
  { prop: 'qty', label: '结余数量', width: 120, slot: 'qty' }
]

const buckets = computed(() => summary.value.buckets || [])

function fmt(v) {
  const n = Number(v)
  if (Number.isNaN(n)) return '0'
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 3, useGrouping: false })
}

function bucketClass(i) {
  if (i >= 3) return 'sw-bucket-warn'
  if (i === 2) return 'sw-bucket-mid'
  return ''
}

function bucketColor(i) {
  return ['var(--el-color-primary)', 'var(--el-color-success)', 'var(--el-color-warning)', 'var(--el-color-danger)'][i] || 'var(--el-color-danger)'
}

function ageType(days) {
  const n = Number(days)
  if (n <= 30) return 'success'
  if (n <= 90) return 'warning'
  return 'danger'
}

let requestId = 0
async function load() {
  const id = ++requestId
  loading.value = true
  try {
    const params = {}
    if (asOf.value) params.as_of = asOf.value
    if (kind.value !== 'all') params.kind = kind.value
    const data = await stockAging(params)
    if (id !== requestId) return
    selectedBucket.value = ''
    summary.value = data || {}
    items.value = data.items || []
  } catch (e) {
    if (id !== requestId) return
    summary.value = {}
    items.value = []
    selectedBucket.value = ''
    ElMessage.error('库龄数据加载失败')
  } finally {
    if (id === requestId) loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.sw-head, .sw-actions, .sw-summary, .batch-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.sw-head {
  justify-content: space-between;
  margin-bottom: 16px;
}
.sw-summary { font-size: 13px; color: var(--el-text-color-secondary); gap: 20px; }
.sw-summary b { color: var(--el-text-color-primary); }
.sw-buckets {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr));
  gap: 12px;
  margin-bottom: 20px;
}
.sw-bucket {
  text-align: left;
  color: var(--el-text-color-primary);
  background: var(--el-fill-color-lighter);
  padding: 12px 14px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 5px;
  cursor: pointer;
  font: inherit;
}
.sw-bucket-warn { border-color: var(--el-color-danger-light-5); }
.sw-bucket-mid { border-color: var(--el-color-warning-light-5); }
.sw-bucket:hover, .sw-bucket:focus-visible, .sw-bucket[aria-pressed="true"] {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}
.sw-bucket-label { font-size: 13px; }
.sw-bucket-qty {
  font: bold 22px Consolas, monospace;
  margin: 5px 0;
}
.sw-bucket-meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 10px;
}
.batch-bar { font-size: 14px; }
</style>
