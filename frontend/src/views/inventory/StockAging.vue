<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="sw-head">
        <div>
          <div class="sw-title">库存库龄分析</div>
          <div class="sw-sub">
            统计基准日 <b>{{ summary.as_of || '—' }}</b>
            ｜ 在库批次 <b>{{ summary.batch_count || 0 }}</b> 个
            ｜ 在库总量 <b>{{ fmt(summary.total_qty) }}</b>
          </div>
        </div>
        <div class="sw-actions">
          <el-date-picker
            v-model="asOf"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="统计基准日"
            style="width: 170px"
            @change="load"
          />
          <el-button type="primary" plain @click="load">刷新</el-button>
        </div>
      </div>

      <el-row :gutter="12" class="sw-buckets">
        <el-col v-for="(b, i) in buckets" :key="b.label" :span="4">
          <div class="sw-bucket" :class="bucketClass(i)">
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
          </div>
        </el-col>
      </el-row>

      <el-alert
        v-if="summary.over_90_qty > 0"
        class="sw-tip"
        type="warning"
        :closable="false"
        show-icon
        :title="`超 90 天库存 ${fmt(summary.over_90_qty)}，建议优先消化`"
        description="库龄超过 90 天通常意味着呆滞：要么订单预测偏乐观，要么安全库存设得过高。这批料应先出，避免过期或占用资金。"
      />
      <el-alert
        v-else
        class="sw-tip"
        type="success"
        :closable="false"
        show-icon
        title="没有超过 90 天的库存"
        description="当前在库批次都在 90 天以内，周转正常。"
      />

      <BaseTable
        :columns="columns"
        :rows="items"
        :total="items.length"
        :show-pagination="false"
      >
        <template #age_days="{ row }">
          <el-tag :type="ageType(row.age_days)" size="small" effect="light">
            {{ row.age_days }} 天
          </el-tag>
        </template>
        <template #qty="{ row }">
          <b>{{ fmt(row.qty) }}</b>
        </template>
      </BaseTable>
      <div class="sw-muted sw-foot">
        说明：库龄 = 统计基准日 − 批次入库日期；数量取批次当前结余（已扣除领料与发货）。
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 库龄分析页（补齐占位页）。
 *
 * 后端早就实现了 stock_aging（分桶 + 超 90 天预警），但界面上没有入口。
 * 这一页只读：按 0-30 / 31-60 / 61-90 / 91-180 / >180 分桶，
 * 下面列出每个批次的库龄明细，仓库管理员据此决定先出哪批料。
 */
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import BaseTable from '@/components/BaseTable.vue'
import { stockAging } from '@/api/inventory'

const loading = ref(false)
const summary = ref({})
const items = ref([])
const asOf = ref('')

const columns = [
  { prop: 'batch_no', label: '批次号', width: 180 },
  { prop: 'material_code', label: '物料编码', width: 130 },
  { prop: 'material_name', label: '物料名称', minWidth: 150 },
  { prop: 'warehouse_name', label: '仓库', width: 140 },
  { prop: 'in_date', label: '入库日期', width: 120 },
  { prop: 'age_days', label: '库龄', width: 110, slot: 'age_days' },
  { prop: 'qty', label: '结余数量', width: 120, slot: 'qty' }
]

const buckets = computed(() => summary.value.buckets || [])

function fmt(v) {
  const n = Number(v)
  if (Number.isNaN(n)) return '0'
  return n.toFixed(2)
}

function bucketClass(i) {
  if (i >= 3) return 'sw-bucket-warn'
  if (i === 2) return 'sw-bucket-mid'
  return ''
}

function bucketColor(i) {
  return ['#0b7b84', '#2f9e6e', '#d8a12a', '#c05a1e', '#b02a1e'][i] || '#0b7b84'
}

function ageType(days) {
  const n = Number(days)
  if (n <= 30) return 'success'
  if (n <= 90) return 'warning'
  return 'danger'
}

async function load() {
  loading.value = true
  try {
    const params = {}
    if (asOf.value) params.as_of = asOf.value
    const data = await stockAging(params)
    summary.value = data || {}
    items.value = data.items || []
  } catch (e) {
    ElMessage.error('库龄数据加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.sw-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 14px;
}
.sw-title {
  font-size: 16px;
  font-weight: 600;
  color: #162e58;
}
.sw-sub {
  font-size: 12px;
  color: #6b7280;
  margin-top: 4px;
}
.sw-actions {
  display: flex;
  gap: 8px;
}
.sw-buckets {
  margin-bottom: 6px;
}
.sw-bucket {
  border: 1px solid #e8eaee;
  border-radius: 6px;
  padding: 10px 12px;
  background: #fafbfc;
}
.sw-bucket-warn {
  border-color: #f0c9a8;
  background: #fdf6f1;
}
.sw-bucket-mid {
  border-color: #efe2bc;
  background: #fdfaf0;
}
.sw-bucket-label {
  font-size: 12px;
  color: #6b7280;
}
.sw-bucket-qty {
  font-size: 18px;
  font-weight: 600;
  color: #162e58;
  margin: 4px 0 2px;
}
.sw-bucket-meta {
  font-size: 11px;
  color: #9aa0a8;
  margin-bottom: 6px;
}
.sw-muted {
  color: #9aa0a8;
  font-size: 12px;
}
.sw-foot {
  margin-top: 8px;
}
.sw-tip {
  margin-top: 12px;
}
</style>
