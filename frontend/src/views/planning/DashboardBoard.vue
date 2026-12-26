<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="head">
        <div class="title">生产概览 <span v-if="data?.plan" class="plan-code">{{ data.plan.code }}</span></div>
        <div class="actions">
          <el-button @click="load">刷新</el-button>
        </div>
      </div>
      <template v-if="data">
        <div class="kpi-row">
          <div class="kpi"><div class="kpi-num">{{ data.work_order_count }}</div><div class="kpi-label">工单总数</div></div>
          <div class="kpi" :class="{ warn: data.delayed_count > 0 }">
            <div class="kpi-num">{{ data.delayed_count }}</div><div class="kpi-label">延迟工单</div>
          </div>
          <div class="kpi">
            <div class="kpi-num">{{ data.operations.done }}/{{ data.operations.total }}</div>
            <div class="kpi-label">工序完成</div>
          </div>
          <div class="kpi">
            <div class="kpi-num">{{ data.reported.good_qty }}</div><div class="kpi-label">报工良品</div>
          </div>
          <div class="kpi">
            <div class="kpi-num">{{ data.reported.defect_qty }}</div><div class="kpi-label">报工不良</div>
          </div>
          <div class="kpi" v-if="data.plan">
            <div class="kpi-num">{{ data.plan.kpi.makespan_hours }}h</div>
            <div class="kpi-label">方案总跨度</div>
          </div>
          <div class="kpi" v-if="data.plan">
            <div class="kpi-num">{{ data.plan.kpi.on_time_rate }}%</div>
            <div class="kpi-label">方案准时率</div>
          </div>
        </div>

        <el-row :gutter="16" class="mini-row">
          <el-col :xs="24" :sm="12" :lg="8">
            <el-card shadow="never" class="mini-card">
              <div class="card-sub-title">延迟工单</div>
              <template v-if="data.delayed_work_orders.length">
                <div v-for="w in data.delayed_work_orders.slice(0, 5)" :key="w.code" class="mini-line">
                  <el-tag size="small" type="danger">延迟</el-tag>
                  <span>{{ w.code }} · {{ w.product_code }}</span>
                  <span class="mini-sub">交期 {{ w.due_date }}</span>
                </div>
              </template>
              <el-empty v-else description="没有延迟工单" :image-size="46" />
            </el-card>
          </el-col>
          <el-col :xs="24" :sm="12" :lg="9">
            <el-card shadow="never" class="mini-card">
              <div class="card-sub-title">单机瓶颈</div>
              <el-table :data="data.bottlenecks" border size="small" v-if="data.bottlenecks.length">
                <el-table-column prop="label" label="工序" width="80" />
                <el-table-column prop="equipment" label="设备" min-width="96" />
                <el-table-column prop="capacity_per_hour" label="件/h" width="70" align="right" />
                <el-table-column label="负荷" width="70" align="right">
                  <template #default="{ row }">{{ row.load == null ? '—' : row.load + '%' }}</template>
                </el-table-column>
              </el-table>
              <el-empty v-else description="没有单台瓶颈" :image-size="46" />
            </el-card>
          </el-col>
          <el-col :xs="24" :sm="24" :lg="7">
            <el-card shadow="never" class="mini-card">
              <div class="card-sub-title">物料齐套</div>
              <template v-if="data.kit">
                <div class="mini-line"><b>{{ data.kit.mps_code }}</b></div>
                <div class="mini-line"><el-tag :type="data.kit.ready ? 'success' : 'danger'" size="small">
                  {{ data.kit.ready ? '齐套' : '缺料 ' + data.kit.shortage_count + ' 项' }}
                </el-tag>
                <span class="mini-sub" v-if="data.kit.checked_at">{{ data.kit.checked_at.replace('T', ' ').slice(0, 16) }}</span></div>
              </template>
              <el-empty v-else description="暂无检查记录" :image-size="46" />
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="16">
          <el-col :xs="24" :sm="15">
            <div class="card-sub-title">工单工序进度</div>
            <div ref="chartEl" class="chart"></div>
          </el-col>
          <el-col :xs="24" :sm="9">
            <div class="card-sub-title">最新方案设备负荷</div>
            <el-table :data="loadRows" border size="small" max-height="184">
              <el-table-column prop="name" label="设备" />
              <el-table-column prop="load" label="负荷%" width="90" align="right" />
            </el-table>
            <div class="card-sub-title" style="margin-top: 16px">工单状态分布</div>
            <el-table :data="statusRows" border size="small">
              <el-table-column prop="label" label="状态" />
              <el-table-column prop="count" label="数量" width="80" align="right" />
            </el-table>
          </el-col>
        </el-row>

        <div class="card-sub-title">工单明细</div>
        <el-table :data="data.work_orders" border stripe size="small">
          <el-table-column prop="code" label="工单号" min-width="148" />
          <el-table-column prop="product_code" label="产品" min-width="120" />
          <el-table-column prop="qty" label="数量" width="90" align="right" />
          <el-table-column prop="due_date" label="交期" width="110" />
          <el-table-column prop="status_label" label="状态" width="90" />
          <el-table-column label="工序" width="90" align="center">
            <template #default="{ row }">{{ row.operations_done }}/{{ row.operations_total }}</template>
          </el-table-column>
          <el-table-column prop="good_qty" label="报工良品" width="100" align="right" />
          <el-table-column prop="defect_qty" label="不良" width="80" align="right" />
          <el-table-column label="延迟" width="80" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.delayed" size="small" type="danger">延迟</el-tag>
              <span v-else>—</span>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </div>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { forgeTheme, reducedMotion } from '@/composables/useMotion'
import { usePolling } from '@/composables/usePolling'
import * as echarts from 'echarts'
import { fetchDashboard } from '@/api/planning'

const data = ref(null)
const chartEl = ref(null)
const loadRows = ref([])
const statusRows = ref([])
let chart = null

const STATUS_LABEL = {
  draft: '草稿', planned: '已排产', released: '已下达',
  in_production: '生产中', completed: '已完工', closed: '已关闭', cancelled: '已取消',
}

async function load() {
  data.value = await fetchDashboard()
  loadRows.value = Object.entries(data.value.plan?.kpi?.equipment_load || {}).map(
    ([id, load]) => ({ name: `设备#${id}`, load }),
  )
  statusRows.value = Object.entries(data.value.status_count || {}).map(
    ([k, v]) => ({ label: STATUS_LABEL[k] || k, count: v }),
  )
  await nextTick()
  render()
}

function render() {
  if (!chartEl.value || !data.value) return
  if (!chart) chart = echarts.init(chartEl.value)
  const rows = data.value.work_orders || []
  const forge = forgeTheme.value
  const ink = forge ? '#c3d1ca' : '#536477'
  chart.setOption({
    animation: !reducedMotion.value,
    animationDuration: 400,
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' },
      backgroundColor: forge ? '#111c20' : '#fff', borderColor: forge ? '#526568' : '#dcdfe6',
      textStyle: { color: ink } },
    legend: { data: ['已完成工序', '未完成工序'], textStyle: { color: ink } },
    grid: { left: 15, right: 24, top: 42, bottom: 10, containLabel: true },
    xAxis: { type: 'category', data: rows.map((r) => r.code),
      axisLabel: { color: ink, rotate: 25, formatter: v => v.slice(-4) } },
    yAxis: { type: 'value', minInterval: 1, axisLabel: { color: ink },
      splitLine: { lineStyle: { color: forge ? '#394a4e' : '#e4e7ed' } } },
    series: [
      { name: '已完成工序', type: 'bar', stack: 'ops', data: rows.map((r) => r.operations_done),
        barMaxWidth: 38, itemStyle: { color: forge ? '#52c9b0' : '#67c23a' } },
      { name: '未完成工序', type: 'bar', stack: 'ops',
        data: rows.map((r) => Math.max(r.operations_total - r.operations_done, 0)),
        itemStyle: { color: forge ? '#efb761' : '#e6a23c' } },
    ],
  })
}

function onResize() { chart && chart.resize() }
watch([forgeTheme, reducedMotion], render, { flush: 'post' })
// 生产看板常挂在车间大屏上，60 秒刷一次（比告警慢，因为工单变化没那么频繁）
usePolling(load, 60000)

onMounted(() => { load(); window.addEventListener('resize', onResize) })
onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  if (chart) { chart.dispose(); chart = null }
})
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.title { font-size: 16px; font-weight: 600; color: var(--sw-primary); }
.plan-code { font-size: 13px; color: var(--el-text-color-secondary); margin-left: 8px; font-weight: 400; }
.kpi-row { display: flex; gap: 12px; flex-wrap: wrap; margin: 6px 0 14px; }
.mini-row { margin-bottom: 8px; row-gap: 10px; }
.mini-card { height: 100%; --el-card-padding: 14px; }
.mini-line { display: flex; gap: 8px; align-items: center; margin-bottom: 6px; font-size: 13px; flex-wrap: wrap; }
.mini-sub { margin-left: auto; font-size: 12px; color: var(--el-text-color-secondary); }
.kpi { flex: 1; min-width: 110px; background: var(--well, #f5f7fa); border-radius: 5px; padding: 10px 12px; border-left: 3px solid var(--sw-primary); }
.kpi.warn { background: var(--el-color-danger-light-9); border-color: var(--el-color-danger); }
.kpi.warn .kpi-num { color: var(--el-color-danger); }
.kpi-num { font-size: 20px; font-weight: 600; color: var(--sw-primary); }
.kpi-label { font-size: 12px; color: var(--el-text-color-secondary); }
.card-sub-title { font-size: 14px; font-weight: 600; color: var(--el-text-color-primary); margin: 12px 0 10px; }
.mini-card .card-sub-title { margin-top: 0; }
.chart { width: 100%; height: 300px; }
</style>
