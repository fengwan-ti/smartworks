<template>
  <div class="sw-page" :class="forgeTheme ? 'oee-forge' : 'oee-classic'">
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
      <div
        class="oee-period"
        role="radiogroup"
        aria-label="OEE 统计时段"
        :class="{ 'is-static': reducedMotion }"
        :style="{ '--selected-index': periodIndex }"
      >
        <label v-for="period in periods" :key="period.days">
          <input
            v-model="days"
            type="radio"
            name="oee-period"
            :value="period.days"
            @change="load(false)"
          />
          <span>{{ period.label }}</span>
        </label>
      </div>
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
        <div class="sw-metric__value"><MotionValue :value="pct(kpi.oee)" /></div>
        <div class="sw-metric__foot">{{ kpi.equipmentCount }} 台设备 · 时间加权</div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">可用率 A</div>
        <div class="sw-metric__value"><MotionValue :value="pct(kpi.availability)" /></div>
        <div class="sw-metric__foot">运行 / 计划</div>
      </div>
      <div class="sw-metric" :class="{ 'sw-metric--warn': kpi.performance > 1 }">
        <div class="sw-metric__label">性能 P</div>
        <div class="sw-metric__value"><MotionValue :value="pct(kpi.performance)" /></div>
        <div class="sw-metric__foot">
          产出 / 理论产出
          <span v-if="overPerfRows.length" class="sw-warn-text">
            · {{ overPerfCodes.length }} 台 P&gt;1
          </span>
        </div>
      </div>
      <div class="sw-metric">
        <div class="sw-metric__label">良品率 Q</div>
        <div class="sw-metric__value"><MotionValue :value="pct(kpi.quality)" /></div>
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
        <div ref="timeEl" class="sw-chart" :class="{ 'oee-dial': timeDial }"></div>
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
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import echarts from '@/charts'
import { computeOee, fetchOeeSummary } from '@/api/equipment'
import MotionValue from '@/components/MotionValue.vue'
import { forgeTheme, reducedMotion } from '@/composables/useMotion'

const loading = ref(false)
const computing = ref(false)
const rows = ref([])
const statDate = ref(todayStr())
const days = ref(1)
const periods = [
  { days: 1, label: '当天' },
  { days: 7, label: '近 7 天' },
  { days: 30, label: '近 30 天' }
]
const periodIndex = computed(() => periods.findIndex((period) => period.days === days.value))
const includeExcluded = ref(false)
const selectedCode = ref('')
let requestId = 0

const rankEl = ref(null)
const timeEl = ref(null)
const timeDial = ref(false)
let rankChart = null
let timeChart = null
const chartStates = new WeakMap()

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

function applySummary(data) {
  rows.value = data.rows || []
  kpi.oee = Number(data.overall_oee || 0)
  kpi.availability = weighted(rows.value, 'availability')
  kpi.performance = weighted(rows.value, 'performance')
  kpi.quality = weighted(rows.value, 'quality')
  kpi.equipmentCount = equipmentRows.value.length
  if (!equipmentRows.value.some((row) => row.equipment_code === selectedCode.value)) {
    selectedCode.value = equipmentRows.value[0]?.equipment_code || ''
  }
}

async function load(autoFallback = true) {
  // 方向键可以快速连切时段，旧响应和首次日期回退都不能覆盖新选择。
  const id = ++requestId
  loading.value = true
  try {
    const data = await fetchOeeSummary({
      stat_date: statDate.value,
      days: days.value,
      include_excluded: includeExcluded.value ? 1 : 0
    })
    if (id !== requestId) return
    if (autoFallback && !(data.rows || []).some((r) => Number(r.planned_minutes) > 0)) {
      const latest = await fallbackToLatestDate()
      if (id !== requestId) return
      if (latest && latest !== statDate.value) {
        statDate.value = latest
        ElMessage.info(`所选日期没有设备运行数据，已切到最近有数据的一天：${latest}`)
        return load(false)
      }
    }
    applySummary(data)
  } catch (e) {
    if (id !== requestId) return
    console.error('[OEE] 加载失败', e)
    applySummary({})
  } finally {
    if (id === requestId) loading.value = false
  }
  await nextTick()
  if (id !== requestId) return
  renderRankChart()
  renderTimeChart()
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

// ECharts 在画布上绘制，主题需要与页面控件同步切换。
const palette = computed(() => forgeTheme.value ? {
  run: '#52c9b0', setup: '#efb761', down: '#ff8069', idle: '#8da4b4',
  surface: '#1c282c', text: '#eee7d5', secondary: '#9cafae', grid: '#415053',
  dial: '#efb761', title: '#eee7d5', caption: '#9cafae'
} : {
  run: '#3E9E6A', setup: '#C99A2E', down: '#B5432C', idle: '#9AA5A8',
  surface: '#fff', text: '#2C3A42', secondary: '#697586', grid: '#EEE',
  dial: '#1E2B33', title: '#5C5850', caption: '#8A8272'
})

function instrumentAxis(numeric = false) {
  if (!forgeTheme.value) return {}
  return {
    axisLine: { show: true, lineStyle: { color: '#778987' } },
    axisTick: { show: true, length: 6, lineStyle: { color: '#778987' } },
    ...(numeric ? { minorTick: { show: true, splitNumber: 5, length: 3 } } : {})
  }
}

function barFinish(color) {
  if (!forgeTheme.value) return color
  return {
    type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
    colorStops: [
      { offset: 0, color: '#fff1cf' }, { offset: 0.12, color },
      { offset: 0.76, color }, { offset: 1, color: `${color}a8` }
    ]
  }
}

// 同类图只更新变化的值。图形类型改变、切换主题或进入空态时完整替换坐标轴、图例和系列。
function updateChart(chart, kind, option) {
  if (chart === timeChart) timeDial.value = kind === 'donut'
  const previous = chartStates.get(chart)
  const signature = JSON.stringify(option)
  const reduced = reducedMotion.value
  const forge = forgeTheme.value
  const preferenceChanged = previous && (previous.reduced !== reduced || previous.forge !== forge)
  const unchanged = previous?.kind === kind && previous.signature === signature
  if (unchanged && !preferenceChanged) return

  const animate = !reduced && !preferenceChanged && kind !== 'empty'
  if (forge && option.tooltip) {
    option.tooltip = {
      ...option.tooltip,
      backgroundColor: '#10171a', borderColor: palette.value.grid,
      textStyle: { color: palette.value.text },
      axisPointer: { ...option.tooltip.axisPointer, shadowStyle: { color: 'rgba(239,183,97,0.08)' } }
    }
  }
  chart.setOption({
    ...option,
    animation: animate,
    animationDuration: animate ? (kind === 'donut' ? 520 : 420) : 0,
    animationDurationUpdate: animate ? 300 : 0,
    animationEasing: 'cubicOut',
    animationEasingUpdate: 'cubicOut',
    animationDelay: animate && kind !== 'donut' ? (i) => Math.min(i * 18, 108) : 0,
    stateAnimation: { duration: reduced ? 0 : 140 }
  }, { notMerge: previous?.kind !== kind || preferenceChanged || reduced })
  chartStates.set(chart, { signature, kind, reduced, forge })
}

function emptyChart(chart, text) {
  updateChart(chart, 'empty', {
    title: {
      text, left: 'center', top: 'middle',
      textStyle: { fontSize: 13, fontWeight: 'normal', color: palette.value.secondary }
    }
  })
}

function renderRankChart() {
  if (!rankEl.value) return
  if (!rankChart) rankChart = echarts.init(rankEl.value)
  if (!equipmentRows.value.length) return emptyChart(rankChart, '所选时段暂无 OEE 记录')

  const c = palette.value
  const forge = forgeTheme.value
  const items = equipmentRows.value.map((row) => ({
    name: `${row.equipment_code} ${row.equipment_name}`,
    value: row.oee
  }))

  updateChart(rankChart, 'rank',
    {
      grid: { left: 8, right: 56, top: 12, bottom: 8, containLabel: true },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        valueFormatter: pct
      },
      xAxis: {
        type: 'value',
        ...instrumentAxis(true),
        max: ({ max }) => max > 1 ? Math.ceil(max * 10) / 10 : 1,
        axisLabel: { color: c.secondary, formatter: (v) => `${Math.round(v * 100)}%` },
        splitLine: { lineStyle: { color: c.grid } }
      },
      yAxis: {
        type: 'category',
        ...instrumentAxis(),
        inverse: true,
        data: items.map((i) => i.name),
        axisLabel: { fontSize: 11, color: forge ? c.text : c.secondary }
      },
      series: [
        {
          type: 'bar',
          showBackground: forge,
          backgroundStyle: { color: '#10171a', borderColor: '#33464a', borderWidth: 1, borderRadius: 2 },
          data: items.map((i) => ({
            name: i.name,
            value: i.value,
            itemStyle: {
              borderRadius: forge ? 2 : [0, 4, 4, 0],
              color: barFinish(i.value >= 0.85 ? c.run : i.value >= 0.6 ? c.setup : c.down)
            }
          })),
          barMaxWidth: 18,
          label: {
            show: true,
            position: 'right',
            formatter: (p) => pct(p.value),
            ...(forge ? { fontFamily: 'Consolas, monospace', fontWeight: 600, color: c.text } : {}),
            fontSize: 11
          }
        }
      ]
    }
  )
}

function renderTimeChart() {
  if (!timeEl.value) return
  if (!timeChart) timeChart = echarts.init(timeEl.value)

  const hit = rows.value.filter((r) => r.equipment_code === selectedCode.value)
  if (!hit.length) return emptyChart(timeChart, '所选时段暂无时间记录')
  const label = `${hit[0].equipment_code} ${hit[0].equipment_name}`

  // 多天时按天堆叠，单天时绘制环形仪表。
  const dates = [...new Set(hit.map((r) => r.stat_date))]
  const pick = (field) => dates.map((d) => {
    const r = hit.find((x) => x.stat_date === d)
    return r ? Number(r[field] || 0) : 0
  })

  const c = palette.value
  const forge = forgeTheme.value
  const LABELS = { run: '运行', setup: '换型', down: '故障', idle: '待机' }

  // 单天：一根柱子细得看不清，改成环形图 —— 「这一天的时间去哪了」本来就是占比问题
  if (dates.length === 1) {
    const r = hit[0] || {}
    const data = ['run', 'setup', 'down', 'idle']
      .map((k) => ({
        name: LABELS[k],
        value: Number(r[`${k}_minutes`] || 0),
        itemStyle: { color: c[k] }
      }))
      .filter((d) => d.value > 0)

    if (!data.length) return emptyChart(timeChart, '所选设备暂无计划时间')
    updateChart(timeChart, 'donut',
      {
        title: [
          {
            text: label,
            left: 'center',
            top: 0,
            padding: 2,
            textStyle: { fontSize: 12, fontWeight: 'normal', color: c.title }
          },
          {
            text: pct(r.oee),
            left: 'center',
            top: '38%',
            textStyle: {
              fontSize: 23,
              fontWeight: 600,
              color: c.dial,
              fontFamily: forge ? 'Consolas, monospace' : 'Microsoft YaHei, sans-serif'
            }
          },
          {
            text: '当日 OEE',
            left: 'center',
            top: forge ? '50%' : '55%',
            textStyle: {
              fontSize: 11,
              fontWeight: 'normal',
              color: c.caption,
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
          textStyle: { fontSize: 11, color: c.title },
          formatter: (name) => {
            const item = data.find((d) => d.name === name)
            return item ? `${name} ${item.value}分` : name
          }
        },
        series: [
          {
            type: 'pie',
            animationType: 'expansion',
            animationTypeUpdate: 'transition',
            radius: forge ? ['49%', '68%'] : ['54%', '74%'],
            center: ['50%', '47%'],
            avoidLabelOverlap: true,
            itemStyle: { borderColor: c.surface, borderWidth: 2, borderRadius: forge ? 1 : 3 },
            label: { show: false },
            labelLine: { show: false },
            emphasis: {
              scaleSize: reducedMotion.value ? 0 : 4,
              label: {
                show: true,
                fontSize: 12,
                formatter: '{b}\n{c}分 {d}%',
                color: c.text
              }
            },
            data
          }
        ]
      }
    )
    return
  }

  updateChart(timeChart, 'stack',
    {
      title: {
        text: label,
        left: 'center',
        top: 4,
        textStyle: { fontSize: 12, fontWeight: 'normal', color: c.title }
      },
      grid: { left: 8, right: 20, top: 44, bottom: 52, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: {
        bottom: 4,
        itemWidth: 10,
        itemHeight: 10,
        itemGap: 16,
        textStyle: { fontSize: 11, color: c.title }
      },
      xAxis: {
        type: 'category', data: dates, ...instrumentAxis(),
        axisLabel: { fontSize: 11, color: c.secondary }
      },
      yAxis: {
        type: 'value',
        ...instrumentAxis(true),
        name: '分钟',
        nameTextStyle: { fontSize: 11, color: c.caption },
        axisLabel: { fontSize: 11, color: c.secondary },
        splitLine: { lineStyle: { color: c.grid } }
      },
      series: Object.keys(LABELS).map((k) => ({
        name: LABELS[k], type: 'bar', stack: 't', barMaxWidth: 34,
        data: pick(`${k}_minutes`), itemStyle: { color: c[k] }
      }))
    }
  )
}

function onResize() {
  rankChart && rankChart.resize()
  timeChart && timeChart.resize()
}

watch([reducedMotion, forgeTheme], ([, forge], [, previousForge]) => {
  if (forge !== previousForge) onResize()
  if (rankChart) renderRankChart()
  if (timeChart) renderTimeChart()
}, { flush: 'post' })

onMounted(() => {
  load()
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  requestId++
  window.removeEventListener('resize', onResize)
  rankChart && rankChart.dispose()
  timeChart && timeChart.dispose()
})
</script>

<style scoped>
.sw-toolbar--card {
  padding: 10px 14px;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
}
.oee-classic .sw-toolbar--card {
  background: #fff;
  border: 1px solid #ebe6dc;
  border-radius: 4px;
}
.oee-period {
  position: relative;
  isolation: isolate;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  width: min(216px, 100%);
  padding: 3px;
  border-radius: 8px;
  background: #eef2f7;
  box-shadow: inset 0 0 0 1px #e0e6ee;
}
.oee-period::before {
  content: '';
  position: absolute;
  inset: 3px auto 3px 3px;
  width: calc((100% - 6px) / 3);
  border-radius: 6px;
  background: var(--sw-primary);
  box-shadow: 0 2px 4px rgb(31 56 100 / 16%);
  transform: translateX(calc(100% * var(--selected-index)));
  transition: transform 240ms cubic-bezier(.22, .8, .25, 1);
}
.oee-period label {
  position: relative;
  cursor: pointer;
}
.oee-period input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  margin: 0;
  opacity: 0;
  cursor: pointer;
}
.oee-period span {
  display: block;
  border-radius: 6px;
  color: #506078;
  text-align: center;
  font-size: 12px;
  line-height: 28px;
  white-space: nowrap;
  transition: color 160ms ease;
}
.oee-period input:checked + span {
  color: white;
  font-weight: 600;
}
.oee-period input:focus-visible + span {
  outline: 2px solid #3273c3;
  outline-offset: 2px;
}
.oee-period.is-static::before,
.oee-period.is-static span {
  transition: none;
}
.sw-grid--two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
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
.oee-forge .oee-period {
  border-radius: 4px;
  background: #10171a;
  box-shadow: inset 0 0 0 1px #415053, inset 0 2px 5px #090e10, 0 1px 0 #ffffff0d;
}
.oee-forge .oee-period::before {
  border-radius: 2px;
  background:
    repeating-linear-gradient(0deg, transparent 0 2px, #5f350f0d 2px 3px),
    linear-gradient(180deg, #ffda8f, #efb761 38%, #d79a46);
  box-shadow: inset 0 1px 0 #ffecbf, inset 0 -1px 0 #9c672e, 0 2px 3px #0007;
}
.oee-forge .oee-period span {
  border-radius: 2px;
  color: #9cafae;
}
.oee-forge .oee-period input:checked + span {
  color: #191c1a;
  text-shadow: 0 1px 0 #fff4;
}
.oee-forge .oee-period input:focus-visible + span {
  outline-color: #52c9b0;
}
.oee-forge .sw-warn-text {
  color: #efb761;
}
.oee-forge .sw-oee-warn__sub {
  color: #eee7d5;
}
.oee-forge .oee-dial {
  position: relative;
}
/* 刻度随饼图短边缩放，留出装饰环与扇区之间的间隙。 */
.oee-forge .oee-dial::before {
  content: '';
  pointer-events: none;
  position: absolute;
  left: 50%;
  top: 47%;
  transform: translate(-50%, -50%);
  width: min(78%, 218px);
  aspect-ratio: 1;
  border-radius: 50%;
  background:
    radial-gradient(circle closest-side, #182327, #10171a 56%, #415053 57%, #1c282c 58% 92%, transparent 92.5%),
    repeating-conic-gradient(from -.7deg, #efb761 0 1.4deg, transparent 1.4deg 30deg),
    radial-gradient(circle closest-side, #1c282c 95%, transparent 95.5%),
    repeating-conic-gradient(from -.35deg, #9cafae 0 .7deg, transparent .7deg 6deg);
  box-shadow: 0 0 0 2px #10171a, 0 0 0 3px #415053;
}
@media (max-width: 1100px) {
  .sw-grid--two {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 600px) {
  .oee-period {
    width: 100%;
  }
  .oee-period span {
    line-height: 36px;
  }
}
@media (forced-colors: active) {
  .oee-period input:checked + span {
    outline: 1px solid Highlight;
    color: Highlight;
  }
}
</style>
