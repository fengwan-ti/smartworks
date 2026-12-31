<template>
  <div class="sw-page">
    <el-card shadow="never">
      <div class="actions">
        <span>模型</span>
        <el-select v-model="model" aria-label="模型" :disabled="running" style="width: 160px">
          <el-option label="自动选模" value="auto" />
          <el-option label="SARIMA" value="sarima" />
          <el-option label="加权集成" value="ensemble" />
          <el-option label="指数平滑" value="exp_smoothing" />
          <el-option label="移动平均 MA(4)" value="moving_average" />
          <el-option label="季节朴素" value="seasonal_naive" />
        </el-select>
        <span>预测周期</span>
        <el-input-number v-model="horizon" aria-label="预测周数" :min="1" :max="26" :precision="0"
          :disabled="running" style="width: 126px" />
        <span>周</span>
        <el-button type="primary" :loading="running" :disabled="!products.length || !horizon" @click="run">运行预测</el-button>
      </div>
      <div class="chart-head">
        <el-select v-model="selected" aria-label="曲线产品" placeholder="产品" filterable
          :disabled="running" style="width: 236px" @change="loadSeries">
          <el-option v-for="p in products" :key="p.id" :label="p.code + ' · ' + p.name" :value="p.code" />
        </el-select>
        <strong v-if="current">历史 {{ current.history.periods.length }} 周</strong>
        <strong v-if="current?.forecast.length">预测 {{ current.forecast.length }} 周</strong>
      </div>
      <div v-loading="loading" class="chart-box">
        <div ref="chartEl" class="chart" />
        <el-empty v-if="!loading && !current" description="暂无历史订单" class="empty" />
      </div>
      <template v-if="results.length">
        <el-table :data="results" border size="small" row-key="product" :current-row-key="selected"
          highlight-current-row @row-click="selectProduct">
          <el-table-column prop="product" label="产品编码" width="120" />
          <el-table-column label="模型" width="120">
            <template #default="{ row }">
              <el-tag size="small" :type="row.model === 'ensemble' ? 'success' : 'info'">{{ row.model }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="MAPE" width="110" align="right">
            <template #default="{ row }">
              <el-tag :type="row.mape < row.baseline_seasonal_mape ? 'success' : 'warning'" size="small">{{ row.mape }}%</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="去年同期 MAPE" width="130" align="right">
            <template #default="{ row }">{{ row.baseline_seasonal_mape }}%</template>
          </el-table-column>
          <el-table-column prop="rmse" label="RMSE" width="100" align="right" />
          <el-table-column label="首周预测（件）" width="130" align="right">
            <template #default="{ row }">{{ row.forecast[0]?.qty }}</template>
          </el-table-column>
          <el-table-column :label="'未来 ' + results[0].forecast.length + ' 周（件）'" min-width="240">
            <template #default="{ row }">
              <span class="fc-inline">{{ row.forecast.map((f) => f.qty).join(' / ') }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click.stop="selectProduct(row)">曲线</el-button>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </el-card>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import echarts from '@/charts'
import request from '@/utils/request'
import { forgeTheme, reducedMotion } from '@/composables/useMotion'
import { ElMessage } from 'element-plus'
import { runForecast } from '@/api/order'
import { productOptions } from '@/api/masterdata'

const model = ref('auto')
const horizon = ref(8)
const running = ref(false)
const loading = ref(true)
const products = ref([])
const selected = ref('')
let seriesId = 0
const results = ref([])
const current = ref(null)
const chartEl = ref(null)
let chart = null

async function loadSeries() {
  const id = ++seriesId
  const product = selected.value
  const hit = results.value.find(row => row.product === product)
  if (hit || !product) {
    current.value = hit || null
    loading.value = false
    return
  }
  current.value = null
  loading.value = true
  try {
    const history = await request.get('/order/forecasts/history/', { params: { product, weeks: 52 } })
    if (id === seriesId && history.periods?.length) current.value = { product, history, forecast: [] }
  } finally {
    if (id === seriesId) loading.value = false
  }
}

async function run() {
  running.value = true
  try {
    const codes = products.value.map(product => product.code)
    const data = await runForecast({ products: codes, model: model.value, horizon: horizon.value })
    results.value = data.results || []
    if (data.errors?.length) ElMessage.warning(data.errors.map(e => e.product + ' · ' + e.message).join(' / '))
    if (results.value.length && !results.value.some(row => row.product === selected.value)) {
      selected.value = results.value[0].product
    }
    await loadSeries()
  } finally { running.value = false }
}

function selectProduct(row) {
  selected.value = row.product
  loadSeries()
}

function render() {
  if (!chartEl.value) return
  if (!current.value) { chart?.clear(); return }
  if (!chart) chart = echarts.init(chartEl.value)
  const { history: h, forecast: f } = current.value
  const x = [...h.periods, ...f.map(i => i.period)]
  const dark = forgeTheme.value
  const text = dark ? '#d7dfda' : '#44546b'
  const grid = dark ? '#35494a' : '#e6e8eb'
  const series = [{
    name: '历史需求', type: 'line', data: h.values, symbol: 'none',
    itemStyle: { color: dark ? '#52c9b0' : '#426bb5' }, lineStyle: { width: 2 },
    areaStyle: { opacity: .08 }
  }]
  if (f.length) {
    const values = [...h.periods.map(() => null), ...f.map(i => i.qty)]
    values[h.periods.length - 1] = h.values[h.values.length - 1]
    series.push({
      name: '预测需求', type: 'line', data: values, symbolSize: 5,
      itemStyle: { color: dark ? '#efb761' : '#c07923' }, lineStyle: { width: 2, type: 'dashed' }
    })
  }
  chart.setOption({
    animation: !reducedMotion.value, animationDuration: 480,
    tooltip: { trigger: 'axis', backgroundColor: dark ? '#10171a' : '#fff', textStyle: { color: text }, borderColor: grid },
    legend: { top: 10, textStyle: { color: text } },
    grid: { left: 22, right: 28, top: 56, bottom: 18, containLabel: true },
    xAxis: { type: 'category', data: x, axisLabel: { color: text, fontSize: 11, hideOverlap: true } },
    yAxis: {
      type: 'value', name: '件/周', nameTextStyle: { color: text },
      axisLabel: { color: text }, splitLine: { lineStyle: { color: grid } }
    },
    series
  }, true)
}
watch([model, horizon], () => {
  if (!results.value.length) return
  results.value = []
  if (current.value) current.value = { ...current.value, forecast: [] }
})
watch([current, forgeTheme, reducedMotion], render, { flush: 'post' })
function onResize() { chart?.resize() }
onMounted(async () => {
  window.addEventListener('resize', onResize)
  try {
    products.value = (await productOptions()).filter(p => p.code?.startsWith('PF-'))
    selected.value = products.value[0]?.code || ''
  } finally {
    loading.value = false
  }
  await loadSeries()
})
onBeforeUnmount(() => {
  seriesId++
  window.removeEventListener('resize', onResize)
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.actions, .chart-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  font-size: 14px;
}
.actions {
  padding-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-light);
}
.chart-head { margin: 14px 0; color: var(--sw-primary); }
.chart-head strong + strong { color: var(--mint, #24766e); }
.fc-inline { font-family: Consolas, monospace; font-size: 12px; }
.chart-box { position: relative; margin-bottom: 14px; }
.empty { position: absolute; inset: 0; }
.chart {
  width: 100%;
  height: clamp(300px, 40vh, 440px);
  background: var(--el-bg-color-page);
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
}
html.dark .chart {
  background: linear-gradient(90deg, #88c5b80b 1px, transparent 1px) 0 0 / 24px 24px, #111e21;
  box-shadow: inset 0 2px 6px #0004;
}
</style>
