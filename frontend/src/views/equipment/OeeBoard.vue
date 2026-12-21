<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="sw-head">
        <div>
          <div class="sw-title">设备综合效率（OEE）</div>
          <div class="sw-sub">
            设备 {{ summary.equipment_total || 0 }} 台，其中计入 OEE 的
            <b>{{ countedEquipments.length }}</b> 台
            ｜ 报工 {{ reportCount }} 条
          </div>
        </div>
        <el-button type="primary" plain @click="load">刷新</el-button>
      </div>

      <el-row :gutter="14" class="sw-rates">
        <el-col :span="6">
          <div class="sw-rate">
            <div class="sw-rate-label">可用率</div>
            <div class="sw-rate-value">{{ pct(availability) }}</div>
            <div class="sw-rate-meta">正常设备 {{ normalCount }} / {{ countedEquipments.length }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="sw-rate">
            <div class="sw-rate-label">性能率</div>
            <div class="sw-rate-value sw-muted-value">未采集</div>
            <div class="sw-rate-meta">缺理论节拍，见下方说明</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="sw-rate">
            <div class="sw-rate-label">质量率</div>
            <div class="sw-rate-value">{{ pct(quality) }}</div>
            <div class="sw-rate-meta">良品 {{ fmt(goodQty) }} / 报工 {{ fmt(goodQty + defectQty) }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="sw-rate sw-rate-hl">
            <div class="sw-rate-label">OEE 上限参考</div>
            <div class="sw-rate-value">{{ pct(oeeCeiling) }}</div>
            <div class="sw-rate-meta">= 可用率 × 质量率（性能率按 100%）</div>
          </div>
        </el-col>
      </el-row>

      <el-alert
        class="sw-tip"
        type="warning"
        :closable="false"
        show-icon
        title="为什么不直接给一个 OEE 数字"
        description="OEE = 可用率 × 性能率 × 质量率。性能率需要「理论节拍」与「实际产出」对比，而产线还没有采集实际节拍（时序数据是模拟生成的，不含件数）。所以这里只给可用率与质量率，并把二者的乘积标为「OEE 上限参考」——按性能率 100% 算的上限值，不是真实 OEE。把这点写清楚，比编一个数字更可靠。"
      />

      <h4 class="sw-h4">各设备状态（OEE 分母口径）</h4>
      <BaseTable
        :columns="columns"
        :rows="countedEquipments"
        :total="countedEquipments.length"
        :show-pagination="false"
      >
        <template #status="{ row }">
          <el-tag :type="statusType(row.status)" size="small" effect="light">
            {{ row.status_label || row.status }}
          </el-tag>
        </template>
        <template #is_up="{ row }">
          <el-tag :type="row.status === 'normal' ? 'success' : 'danger'" size="small" effect="plain">
            {{ row.status === 'normal' ? '可用' : '不可用' }}
          </el-tag>
        </template>
        <template #oee_excluded="{ row }">
          <span class="sw-muted">{{ row.oee_excluded ? '已排除' : '计入' }}</span>
        </template>
        <template #latest="{ row }">
          <span class="sw-muted">
            振动 {{ pick(row, 'vibration') }} ｜ 温度 {{ pick(row, 'temperature') }} ｜
            电流 {{ pick(row, 'current') }}
          </span>
        </template>
      </BaseTable>

      <div class="sw-muted sw-foot">
        口径说明：可用率 = 状态为「正常」的设备数 / 计入 OEE 的设备数；
        质量率 = Σ良品 / Σ(良品+不良)，来自报工记录；
        标了 oee_excluded 的设备（如清洗机）不参与 OEE 计算。
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * OEE 页（补齐占位页），刻意只给「两个率 + 一个上限参考」。
 *
 * 设计取向：宁可少给一个数字，也不编一个看起来专业的假 OEE。
 * 性能率需要「理论节拍」，当前时序数据只有传感器读数、没有件数，
 * 所以性能率明确标成「未采集」，OEE 只给上限参考并在页面上写清原因。
 */
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import BaseTable from '@/components/BaseTable.vue'
import { fetchMonitorOverview } from '@/api/equipment'
import { listReports } from '@/api/production'

const loading = ref(false)
const summary = ref({})
const equipments = ref([])
const goodQty = ref(0)
const defectQty = ref(0)
const reportCount = ref(0)

const columns = [
  { prop: 'code', label: '设备编码', width: 130 },
  { prop: 'name', label: '设备名称', minWidth: 150 },
  { prop: 'status', label: '当前状态', width: 110, slot: 'status' },
  { prop: 'is_up', label: '是否可用', width: 100, slot: 'is_up' },
  { prop: 'oee_excluded', label: 'OEE 口径', width: 110, slot: 'oee_excluded' },
  { prop: 'latest', label: '最新读数', minWidth: 320, slot: 'latest' }
]

/** 参与 OEE 计算的设备：排除 oee_excluded 的 */
const countedEquipments = computed(() =>
  equipments.value.filter((e) => !e.oee_excluded)
)

const normalCount = computed(
  () => countedEquipments.value.filter((e) => e.status === 'normal').length
)

const availability = computed(() => {
  const total = countedEquipments.value.length
  if (!total) return 0
  return (normalCount.value / total) * 100
})

const quality = computed(() => {
  const total = Number(goodQty.value) + Number(defectQty.value)
  if (!total) return 0
  return (Number(goodQty.value) / total) * 100
})

const oeeCeiling = computed(() => (availability.value * quality.value) / 100)

function pct(v) {
  const n = Number(v)
  if (Number.isNaN(n)) return '—'
  return n.toFixed(2) + '%'
}

function fmt(v) {
  const n = Number(v)
  if (Number.isNaN(n)) return '0'
  return n.toFixed(0)
}

function statusType(s) {
  if (s === 'normal') return 'success'
  if (s === 'wearing') return 'warning'
  return 'danger'
}

function pick(row, channel) {
  const item = row.latest && row.latest[channel]
  if (!item) return '—'
  const unit = channel === 'vibration' ? 'mm/s' : channel === 'temperature' ? '℃' : 'A'
  return Number(item.value).toFixed(2) + unit
}

async function load() {
  loading.value = true
  try {
    const overview = await fetchMonitorOverview()
    summary.value = overview.summary || {}
    equipments.value = overview.equipments || []
  } catch (e) {
    ElMessage.error('设备概览加载失败')
  }

  try {
    // 报工量用于算质量率：一次拉 500 条足够覆盖演示数据
    const data = await listReports({ page_size: 500 })
    const rows = data.results || []
    reportCount.value = data.count || rows.length
    goodQty.value = rows.reduce((s, r) => s + Number(r.good_qty || 0), 0)
    defectQty.value = rows.reduce((s, r) => s + Number(r.defect_qty || 0), 0)
  } catch (e) {
    console.error('[OeeBoard] 报工数据加载失败', e)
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
.sw-rates {
  margin-bottom: 8px;
}
.sw-rate {
  border: 1px solid #e8eaee;
  border-radius: 6px;
  padding: 14px;
  background: #fafbfc;
}
.sw-rate-hl {
  border-color: #b8d4d6;
  background: #f2f9f9;
}
.sw-rate-label {
  font-size: 12px;
  color: #6b7280;
}
.sw-rate-value {
  font-size: 26px;
  font-weight: 600;
  color: #162e58;
  margin: 6px 0 2px;
}
.sw-muted-value {
  color: #a0a4ab;
  font-size: 20px;
}
.sw-rate-meta {
  font-size: 11px;
  color: #9aa0a8;
}
.sw-h4 {
  margin: 18px 0 8px;
  font-size: 13px;
  color: #162e58;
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
