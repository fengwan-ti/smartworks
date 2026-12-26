<template>
  <div class="sw-page">
    <!-- 顶部筛选：日期 + 天数 + 重算。默认今天；今天没数据时自动落到最近有数据的一天 -->
    <div class="sw-toolbar sw-toolbar--card">
      <strong style="font-size: 14px">OEE 分析</strong>
      <el-date-picker
        v-model="statDate"
        type="date"
        size="small"
        value-format="YYYY-MM-DD"
        :clearable="false"
        style="width: 140px; margin-left: 12px"
        @change="() => load(false)"
      />
      <el-select v-model="days" size="small" style="width: 110px" @change="() => load(false)">
        <el-option :value="1" label="当天" />
        <el-option :value="7" label="近 7 天" />
        <el-option :value="30" label="近 30 天" />
      </el-select>
      <el-checkbox v-model="includeExcluded" size="small" style="margin-left: 8px" @change="() => load(false)">
        含不计入设备
      </el-checkbox>
      <div style="margin-left: auto; display: flex; gap: 8px">
        <el-button size="small" :loading="loading" @click="load(false)">刷新</el-button>
        <el-button size="small" type="primary" :loading="computing" @click="onCompute">
          重算所选日
        </el-button>
      </div>
    </div>

    <!-- 四个 KPI：OEE 与三率并列，让「低在哪一环」一眼看出 -->
    <div class="sw-metrics">
      <div class="sw-metric" :class="oeeClass(kpi.oee)">
        <div class="sw-metric__label">OEE</div>
        <div class="sw-metric__value">{{ pct(kpi.oee) }}</div>
        <div class="sw-metric__foot">{{ kpi.equipmentCount }} 台设备 · 时间加权</div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">可用率 A</div>
        <div class="sw-metric__value">{{ pct(kpi.availability) }}</div>
        <div class="sw-metric__foot">运行 / 计划</div>
      </div>
      <div class="sw-metric" :class="{ 'sw-metric--warn': kpi.performance > 1 }">
        <div class="sw-metric__label">性能 P</div>
        <div class="sw-metric__value">{{ pct(kpi.performance) }}</div>
        <div class="sw-metric__foot">
          产出 / 理论产出
          <span v-if="overPerfRows.length" class="sw-warn-text">
            · {{ overPerfCodes.length }} 台 P&gt;1
          </span>
        </div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">良品率 Q</div>
        <div class="sw-metric__value">{{ pct(kpi.quality) }}</div>
        <div class="sw-metric__foot">良品 / 总产出</div>
      </div>
    </div>

    <!-- P>1 必须显形：OEE 不截断，数字就这么高，页面不提示等于白告警 -->
    <el-alert
      v-if="overPerfRows.length"
      class="sw-oee-warn"
      type="warning"
      :closable="false"
      show-icon
    >
      <template #title>
        <strong>{{ overPerfCodes.length }} 台设备性能 P &gt; 100%，共 {{ overPerfRows.length }} 条异常记录</strong>
        <span class="sw-oee-warn__sub">
          涉及 {{ overPerfCodes.join('、') }}，异常日期为 {{ overPerfDates }}。
          P 与 OEE 按实际计算值显示，请核对产能定额、运行时长和报工归属。
        </span>
      </template>
    </el-alert>

    <div class="sw-grid sw-grid--two">
      <!-- 左：设备对比。横向条形，按 OEE 升序 —— 最差的排最上面 -->
      <div class="sw-card">
        <div class="sw-toolbar">
          <strong style="font-size: 14px">设备 OEE 对比</strong>
          <span class="sw-sub" style="margin-left: 8px">按计划分钟加权，OEE 从低到高排列</span>
        </div>
        <div ref="rankEl" class="sw-chart"></div>
      </div>

      <!-- 右：时间构成。OEE 只告诉你损失多少，这张图告诉你损失在哪一类 -->
      <div class="sw-card">
        <div class="sw-toolbar">
          <strong style="font-size: 14px">时间构成</strong>
          <el-select
            v-model="selectedCode"
            size="small"
            placeholder="选设备"
            style="width: 150px; margin-left: auto"
            @change="renderTimeChart"
          >
            <el-option
              v-for="row in equipmentRows"
              :key="row.equipment_code"
              :value="row.equipment_code"
              :label="`${row.equipment_code} ${row.equipment_name}`"
            />
          </el-select>
        </div>
        <div ref="timeEl" class="sw-chart"></div>
      </div>
    </div>

    <!-- 明细表：日期、设备、五个时间、产出、三率 -->
    <div class="sw-card">
      <div class="sw-toolbar">
        <strong style="font-size: 14px">明细</strong>
        <span class="sw-sub" style="margin-left: 8px">
          P 超过 100% 的记录标黄，每台设备每天一条
        </span>
      </div>
      <el-table :data="rows" size="small" empty-text="所选日期范围没有 OEE 记录，可点击右上角「重算所选日」">
        <el-table-column prop="stat_date" label="日期" width="110" />
        <el-table-column label="设备" min-width="150">
          <template #default="{ row }">
            <div>{{ row.equipment_name }}</div>
            <div class="sw-sub">{{ row.equipment_code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="计划 / 运行" width="120">
          <template #default="{ row }">
            {{ row.planned_minutes }} / {{ row.run_minutes }} 分
          </template>
        </el-table-column>
        <el-table-column label="换型 / 故障 / 待机" width="160">
          <template #default="{ row }">
            <span class="sw-sub">
              {{ row.setup_minutes }} / {{ row.down_minutes }} / {{ row.idle_minutes }} 分
            </span>
          </template>
        </el-table-column>
        <el-table-column label="产出 / 良品" width="130">
          <template #default="{ row }">
            {{ fmtQty(row.output_qty) }} / {{ fmtQty(row.good_qty) }}
          </template>
        </el-table-column>
        <el-table-column label="产量来源" width="150">
          <template #default="{ row }">
            <el-tag
              :type="qtySourceTag(row.qty_source)"
              size="small"
              effect="plain"
            >
              {{ qtySourceLabel(row) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="A" width="80">
          <template #default="{ row }">{{ pct(row.availability) }}</template>
        </el-table-column>
        <el-table-column label="P" width="130">
          <template #default="{ row }">
            <span :class="{ 'sw-warn-text': isOverPerf(row) }">
              {{ performanceLabel(row) }}
            </span>
            <el-tag
              v-if="isOverPerf(row)"
              size="small"
              type="warning"
              effect="dark"
              style="margin-left: 4px"
            >
              P&gt;1
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Q" width="80">
          <template #default="{ row }">{{ pct(row.quality) }}</template>
        </el-table-column>
        <el-table-column label="OEE" width="90" fixed="right">
          <template #default="{ row }">
            <el-tag :type="oeeTag(row.oee)" size="small" effect="light">
              {{ pct(row.oee) }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
/**
 * OEE 分析（W7）。
 *
 * 为什么 OEE 要拆成 A×P×Q 三个数摆四个卡片，而不是只给一个大数字：
 *   只给 OEE=59%，没人知道该修什么。拆开之后：
 *     A 低 → 停机/换型/待料太多，是现场管理问题
 *     P 低 → 机台跑得慢或定额定高了，是工艺/定额问题
 *     Q 低 → 废品多，是质量问题
 *   三个数指向三个不同的责任人，这是这三个数存在的唯一理由。
 *
 * 数据口径（答辩会被问）：
 *   时间：D 自己的 eq_equipment_status_log，按区间与当天窗口求交集，跨天拆开算
 *   产量：**优先实测**——报工 (工单, 工序序号) 对排产工序表的 equipment_id（D-3 起）；
 *         只有报工没工单 / 工序没定设备时才回退「工序类型 + 运行分钟占比」近似，
 *         行上「产量来源」标签如实标：实测 / 近似 / 实测+近似
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import echarts from '@/charts'
import { computeOee, fetchOeeSummary } from '@/api/equipment'

const loading = ref(false)
const computing = ref(false)
const rows = ref([])
const statDate = ref(todayStr())
const days = ref(1)
const includeExcluded = ref(false)
const selectedCode = ref('')

const rankEl = ref(null)
const timeEl = ref(null)
let rankChart = null
let timeChart = null

const kpi = reactive({
  oee: 0, availability: 0, performance: 0, quality: 0, equipmentCount: 0
})

function todayStr() {
  const d = new Date()
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

function pct(v) {
  const n = Number(v || 0)
  // 快照保留四位小数，1.0001 应显示 100.01%，避免告警行看起来恰好是 100%。
  if (n > 1 && n < 1.00005) return '>100%'
  const digits = n > 1 && n < 1.001 ? 2 : 1
  return `${(n * 100).toFixed(digits)}%`
}

function fmtQty(v) {
  const n = Number(v || 0)
  return Number.isInteger(n) ? String(n) : n.toFixed(1)
}

function oeeTag(v) {
  const n = Number(v || 0)
  if (n >= 0.85) return 'success'
  if (n >= 0.6) return 'warning'
  return 'danger'
}

/** 兼容小数字符串，以及精度高于日快照的后端告警。 */
function isOverPerf(row) {
  return Number(row.performance) > 1 || row.performance_over_1 === true ||
    (Array.isArray(row.warnings) && row.warnings.includes('PERFORMANCE_OVER_1'))
}

function performanceLabel(row) {
  if (isOverPerf(row) && Number(row.performance) <= 1) return '>100%'
  return pct(row.performance)
}

// 一台设备在多天超限，只计一台，保留全部日记录供核对。
const overPerfRows = computed(() => rows.value.filter(isOverPerf))
const overPerfCodes = computed(() =>
  [...new Set(overPerfRows.value.map((r) => r.equipment_code))]
)
const overPerfDates = computed(() => {
  const dates = [...new Set(overPerfRows.value.map((r) => r.stat_date))].sort()
  if (dates.length <= 3) return dates.join('、')
  return `${dates[0]} 至 ${dates[dates.length - 1]} 期间的 ${dates.length} 天`
})

function qtySourceLabel(row) {
  if (row.qty_source_label) return row.qty_source_label
  const map = {
    MEASURED_BY_OPERATION: '实测（报工→工序设备）',
    ALLOCATED_BY_STEP_TYPE: '近似（按工序类型分摊）',
    MIXED_MEASURED_AND_ALLOCATED: '实测 + 近似',
    MANUAL: '手工录入',
    DEMO_SEED: '演示数据（种子）',
    NO_REPORT: '无报工',
    NO_OUTPUT: '无产出',
    NO_CAPABILITY: '无能力配置'
  }
  return map[row.qty_source] || '—'
}

function qtySourceTag(source) {
  if (source === 'MEASURED_BY_OPERATION') return 'success'
  if (source === 'MIXED_MEASURED_AND_ALLOCATED') return 'warning'
  if (source === 'ALLOCATED_BY_STEP_TYPE') return 'info'
  return 'info'
}

function oeeClass(v) {
  const n = Number(v || 0)
  if (n >= 0.85) return 'sw-metric--ok'
  if (n > 0 && n < 0.6) return 'sw-metric--danger'
  return ''
}

/** 三率按计划分钟加权：只排 1 小时的设备不该和排满 8 小时的等权。 */
function weighted(rows, field) {
  let w = 0
  let sum = 0
  rows.forEach((r) => {
    const m = Number(r.planned_minutes || 0)
    if (m <= 0) return
    w += m
    sum += Number(r[field] || 0) * m
  })
  return w > 0 ? sum / w : 0
}

// 图表与下拉框共用按设备分组的日快照，排名与总览使用相同的时间权重。
const equipmentRows = computed(() => {
  const groups = new Map()
  for (const row of rows.value) {
    if (!groups.has(row.equipment_code)) groups.set(row.equipment_code, [])
    groups.get(row.equipment_code).push(row)
  }
  return [...groups.values()].map((group) => ({
    equipment_code: group[0].equipment_code,
    equipment_name: group[0].equipment_name,
    oee: weighted(group, 'oee')
  })).sort((a, b) => a.oee - b.oee)
})

/**
 * 当天没有 OEE 记录时（早班还没跑完、或演示数据只到昨天），自动落到最近有数据的一天。
 * 不做这一步，晚上/清晨打开页面就是 0.0%，看起来像功能坏了 —— 这比数字不准更伤。
 * 只在「首次进入」时回退，用户手动选日期不回退，否则会抢用户的选择。
 */
async function fallbackToLatestDate() {
  const probe = await fetchOeeSummary({
    stat_date: statDate.value,
    days: 14,
    include_excluded: includeExcluded.value ? 1 : 0
  })
  const valid = (probe.rows || []).filter((r) => Number(r.planned_minutes) > 0)
  if (!valid.length) return ''
  return valid.reduce((a, b) => (a.stat_date > b.stat_date ? a : b)).stat_date
}

async function load(autoFallback = true) {
  loading.value = true
  let empty = false
  try {
    const data = await fetchOeeSummary({
      stat_date: statDate.value,
      days: days.value,
      include_excluded: includeExcluded.value ? 1 : 0
    })
    rows.value = data.rows || []
    kpi.oee = Number(data.overall_oee || 0)
    kpi.availability = weighted(rows.value, 'availability')
    kpi.performance = weighted(rows.value, 'performance')
    kpi.quality = weighted(rows.value, 'quality')
    kpi.equipmentCount = equipmentRows.value.length
    // 有行不等于有数据：当天记录可能是 planned=0 的空壳（早班还没开始计时），
    // 这时候 overall_oee 必然是 0，不能当成「有数据」。
    empty = !rows.value.some((r) => Number(r.planned_minutes) > 0)

    // 默认选 OEE 最低的那台：演示时先看最差的，才有话可说
    if (!equipmentRows.value.some((row) => row.equipment_code === selectedCode.value)) {
      selectedCode.value = equipmentRows.value[0]?.equipment_code || ''
    }
    await nextTick()
    renderRankChart()
    renderTimeChart()
  } catch (e) {
    console.error('[OEE] 加载失败', e)
  } finally {
    loading.value = false
  }

  if (empty && autoFallback) {
    const latest = await fallbackToLatestDate()
    if (latest && latest !== statDate.value) {
      statDate.value = latest
      ElMessage.info(`所选日期没有设备运行数据，已切到最近有数据的一天：${latest}`)
      await load(false)
    }
  }
}

async function onCompute() {
  computing.value = true
  try {
    const res = await computeOee({ stat_date: statDate.value, include_excluded: includeExcluded.value })
    ElMessage.success(`已重算 ${res.count} 台设备（${res.stat_date}）`)
    await load(false)
  } catch (e) {
    console.error('[OEE] 重算失败', e)
  } finally {
    computing.value = false
  }
}

function renderRankChart() {
  if (!rankEl.value) return
  if (!rankChart) rankChart = echarts.init(rankEl.value)

  const items = equipmentRows.value.map((row) => ({
    name: `${row.equipment_code} ${row.equipment_name}`,
    value: row.oee
  }))

  rankChart.setOption(
    {
      grid: { left: 8, right: 56, top: 12, bottom: 8, containLabel: true },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        valueFormatter: pct
      },
      xAxis: {
        type: 'value',
        max: ({ max }) => max > 1 ? Math.ceil(max * 10) / 10 : 1,
        axisLabel: { formatter: (v) => `${Math.round(v * 100)}%` },
        splitLine: { lineStyle: { color: '#EEE' } }
      },
      yAxis: {
        type: 'category',
        inverse: true,
        data: items.map((i) => i.name),
        axisLabel: { fontSize: 11 }
      },
      series: [
        {
          type: 'bar',
          data: items.map((i) => ({
            value: i.value,
            itemStyle: {
              color: i.value >= 0.85 ? '#3E9E6A' : i.value >= 0.6 ? '#C99A2E' : '#B5432C'
            }
          })),
          barMaxWidth: 18,
          label: {
            show: true,
            position: 'right',
            formatter: (p) => pct(p.value),
            fontSize: 11
          }
        }
      ]
    },
    true
  )
}

function renderTimeChart() {
  if (!timeEl.value) return
  if (!timeChart) timeChart = echarts.init(timeEl.value)

  const hit = rows.value.filter((r) => r.equipment_code === selectedCode.value)
  const label = hit.length ? `${hit[0].equipment_code} ${hit[0].equipment_name}` : '未选择'

  // 多天时按天堆叠，单天时一根柱
  const dates = [...new Set(hit.map((r) => r.stat_date))]
  const pick = (field) => dates.map((d) => {
    const r = hit.find((x) => x.stat_date === d)
    return r ? Number(r[field] || 0) : 0
  })

  const COLORS = {
    run: '#3E9E6A', setup: '#C99A2E', down: '#B5432C', idle: '#9AA5A8'
  }
  const LABELS = { run: '运行', setup: '换型', down: '故障', idle: '待机' }

  // 单天：一根柱子细得看不清，改成环形图 —— 「这一天的时间去哪了」本来就是占比问题
  if (dates.length === 1) {
    const r = hit[0] || {}
    const data = ['run', 'setup', 'down', 'idle']
      .map((k) => ({
        name: LABELS[k],
        value: Number(r[`${k}_minutes`] || 0),
        itemStyle: { color: COLORS[k] }
      }))
      .filter((d) => d.value > 0)

    timeChart.setOption(
      {
        title: [
          {
            text: label,
            left: 'center',
            top: 4,
            textStyle: { fontSize: 12, fontWeight: 'normal', color: '#5C5850' }
          },
          {
            text: pct(r.oee),
            left: 'center',
            top: '38%',
            textAlign: 'center',
            textStyle: {
              fontSize: 23,
              fontWeight: 600,
              color: '#1E2B33',
              fontFamily: 'Microsoft YaHei, sans-serif'
            }
          },
          {
            text: '当日 OEE',
            left: 'center',
            top: '55%',
            textAlign: 'center',
            textStyle: {
              fontSize: 11,
              fontWeight: 'normal',
              color: '#8A8272',
              fontFamily: 'Microsoft YaHei, sans-serif'
            }
          }
        ],
        tooltip: {
          trigger: 'item',
          formatter: (p) => `${p.name} ${p.value} 分（${p.percent}%）`
        },
        legend: {
          bottom: 4,
          itemWidth: 10,
          itemHeight: 10,
          itemGap: 14,
          textStyle: { fontSize: 11, color: '#5C5850' },
          formatter: (name) => {
            const item = data.find((d) => d.name === name)
            return item ? `${name} ${item.value}分` : name
          }
        },
        series: [
          {
            type: 'pie',
            radius: ['54%', '74%'],
            center: ['50%', '47%'],
            avoidLabelOverlap: true,
            itemStyle: { borderColor: '#fff', borderWidth: 2 },
            label: { show: false },
            labelLine: { show: false },
            emphasis: {
              label: {
                show: true,
                fontSize: 12,
                formatter: '{b}\n{c}分 {d}%',
                color: '#2C3A42'
              }
            },
            data
          }
        ]
      },
      true
    )
    return
  }

  timeChart.setOption(
    {
      title: {
        text: label,
        left: 'center',
        top: 4,
        textStyle: { fontSize: 12, fontWeight: 'normal', color: '#5C5850' }
      },
      grid: { left: 8, right: 20, top: 44, bottom: 52, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: {
        bottom: 4,
        itemWidth: 10,
        itemHeight: 10,
        itemGap: 16,
        textStyle: { fontSize: 11, color: '#5C5850' }
      },
      xAxis: { type: 'category', data: dates, axisLabel: { fontSize: 11 } },
      yAxis: {
        type: 'value',
        name: '分钟',
        nameTextStyle: { fontSize: 11, color: '#8A8272' },
        axisLabel: { fontSize: 11 },
        splitLine: { lineStyle: { color: '#EEE' } }
      },
      series: [
        { name: '运行', type: 'bar', stack: 't', barMaxWidth: 34, data: pick('run_minutes'), itemStyle: { color: COLORS.run } },
        { name: '换型', type: 'bar', stack: 't', barMaxWidth: 34, data: pick('setup_minutes'), itemStyle: { color: COLORS.setup } },
        { name: '故障', type: 'bar', stack: 't', barMaxWidth: 34, data: pick('down_minutes'), itemStyle: { color: COLORS.down } },
        { name: '待机', type: 'bar', stack: 't', barMaxWidth: 34, data: pick('idle_minutes'), itemStyle: { color: COLORS.idle } }
      ]
    },
    true
  )
}

function onResize() {
  rankChart && rankChart.resize()
  timeChart && timeChart.resize()
}

onMounted(() => {
  load()
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  rankChart && rankChart.dispose()
  timeChart && timeChart.dispose()
})
</script>

<style scoped>
.sw-toolbar--card {
  background: #fff;
  border: 1px solid #ebe6dc;
  border-radius: 4px;
  padding: 10px 14px;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
}
.sw-grid--two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.sw-chart {
  height: 280px;
  width: 100%;
}
.sw-warn-text {
  color: #c99a2e;
  font-weight: 600;
}
.sw-oee-warn {
  margin-bottom: 12px;
}
.sw-oee-warn__sub {
  margin-left: 6px;
  color: #8a6d1f;
}
@media (max-width: 1100px) {
  .sw-grid--two {
    grid-template-columns: 1fr;
  }
}
</style>
