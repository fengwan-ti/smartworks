<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="spc-bar">
        <el-select v-model="standardItem" filterable placeholder="选择检验项" style="width: 300px" :disabled="loading" @change="clearResult">
          <el-option v-for="o in itemOptions" :key="o.id" :label="itemLabel(o)" :value="o.id" />
        </el-select>
        <el-button type="primary" :loading="loading" :disabled="!standardItem" @click="loadSpc">分析</el-button>
      </div>
    </div>

    <div v-if="result && values.length" class="sw-card">
      <div class="spc-bar spc-summary">
        <b>{{ result.item_name || '测量值' }}</b>
        <span>样本 {{ values.length }}</span>
        <el-tag :type="controlCount ? 'danger' : 'success'">超控制限 {{ controlCount }}</el-tag>
        <el-tag v-if="result.out_of_spec != null && (result.lsl != null || result.usl != null)"
          :type="result.out_of_spec ? 'warning' : 'success'">超规格限 {{ result.out_of_spec }}</el-tag>
      </div>
      <div class="kpi-row">
        <div class="kpi">
          <span class="kpi-label">CL 中心线</span>
          <span class="kpi-value">{{ centerLine ?? '—' }}</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">UCL 上控限</span>
          <span class="kpi-value">{{ result.ucl ?? '—' }}</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">LCL 下控限</span>
          <span class="kpi-value">{{ result.lcl ?? '—' }}</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">Cp</span>
          <span class="kpi-value">{{ result.cp ?? '—' }}</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">Cpk</span>
          <span class="kpi-value" :class="{ bad: result.cpk != null && Number(result.cpk) < 1.33 }">{{ result.cpk ?? '—' }}</span>
        </div>
      </div>
      <div ref="chartRef" class="spc-chart" />
    </div>
    <div v-else class="sw-card" v-loading="loading">
      <el-empty :description="result ? '暂无测量记录' : '待分析'" :image-size="72" />
    </div>
  </div>
</template>

<script setup>
/** SPC 分析 —— /quality/spc/，X-R 控制图 + Cp/Cpk。 */
import * as echarts from 'echarts'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { forgeTheme, reducedMotion } from '@/composables/useMotion'
import { listAllStandardItems, getSpc } from '@/api/quality'

const loading = ref(false)
const standardItem = ref(null)
const itemOptions = ref([])
const result = ref(null)
const chartRef = ref()
let chart = null

const values = computed(() => result.value?.values ?? result.value?.points?.map(p => Number(p.value)) ?? [])
const centerLine = computed(() => result.value?.mean ?? result.value?.cl)
const controlCount = computed(() => result.value?.out_of_control ?? values.value.filter(v =>
  (result.value.ucl != null && v > Number(result.value.ucl)) ||
  (result.value.lcl != null && v < Number(result.value.lcl))
).length)

function itemLabel(o) {
  return [o.standard_name || (o.standard && `标准 #${o.standard}`), o.item_name || o.name].filter(Boolean).join(' / ')
}

function clearResult() {
  chart?.dispose()
  chart = null
  result.value = null
}

async function loadItems() {
  const data = await listAllStandardItems({ page_size: 200 })
  itemOptions.value = data.results || data || []
}

async function loadSpc() {
  loading.value = true
  try {
    const data = await getSpc({ item_id: standardItem.value })
    clearResult()
    result.value = data
    await nextTick()
    renderChart()
  } finally {
    loading.value = false
  }
}

function renderChart() {
  if (!chartRef.value) return
  if (!chart) {
    chart = echarts.init(chartRef.value)
  }
  const forge = forgeTheme.value
  const ink = forge ? '#c3d1ca' : '#536477'
  const grid = forge ? '#394a4e' : '#e4e7ed'
  const line = forge ? '#efb761' : '#409eff'
  const danger = forge ? '#ff8069' : '#f56c6c'
  const limits = [
    [result.value.ucl, 'UCL', danger],
    [centerLine.value, 'CL', forge ? '#52c9b0' : '#67c23a'],
    [result.value.lcl, 'LCL', danger]
  ].filter(([v]) => v != null)
  const marks = limits.map(([v, name, color]) => ({
    yAxis: Number(v), lineStyle: { color, type: name === 'CL' ? 'solid' : 'dashed' },
    label: { formatter: name, color }
  }))
  const yBounds = limits.map(([v]) => Number(v))
  chart.setOption({
    animation: !reducedMotion.value, animationDuration: 420,
    tooltip: { trigger: 'axis', backgroundColor: forge ? '#111c20' : '#fff',
      borderColor: grid, textStyle: { color: ink } },
    grid: { left: 14, right: 54, top: 30, bottom: 16, containLabel: true },
    xAxis: { type: 'category', data: values.value.map((_, i) => i + 1), axisLabel: { color: ink } },
    yAxis: { type: 'value', scale: true, axisLabel: { color: ink },
      min: ({ min }) => Math.min(min, ...yBounds),
      max: ({ max }) => Math.max(max, ...yBounds),
      splitLine: { lineStyle: { color: grid } } },
    series: [
      {
        name: '测量值', type: 'line', data: values.value,
        symbol: 'circle', symbolSize: 6,
        lineStyle: { color: line }, itemStyle: { color: line },
        markLine: {
          silent: true, symbol: 'none',
          data: marks
        }
      }
    ]
  })
}

function resizeChart() { chart?.resize() }
watch([forgeTheme, reducedMotion], renderChart, { flush: 'post' })
onMounted(() => window.addEventListener('resize', resizeChart))
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  chart?.dispose()
})

loadItems()
</script>

<style scoped>
.spc-bar {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}
.spc-summary {
  margin-bottom: 12px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.spc-summary b {
  font-size: 15px;
  color: var(--sw-primary);
}
.kpi-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.kpi {
  display: flex;
  flex-direction: column;
  background: var(--well, #f5f7fa);
  padding: 10px 14px;
  border-radius: 5px;
  gap: 5px;
}
.kpi-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.kpi-value {
  color: var(--sw-primary);
  font-variant-numeric: tabular-nums;
  font-size: 20px;
  font-weight: 700;
}
.kpi-value.bad {
  color: var(--el-color-danger);
}
.spc-chart {
  width: 100%;
  height: 320px;
  background: var(--well, transparent);
  border: 1px solid var(--el-border-color);
  border-radius: 5px;
}
</style>
