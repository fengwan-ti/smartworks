<template>
  <div class="sw-page am-page">
    <div class="sw-card">
      <div class="am-head">
        <div>
          <div class="am-title">AGV 地图动画</div>
          <div class="am-sub">
            回放已派车和执行中的任务。路网含 {{ nodes.length }} 个节点、{{ edges.length }} 条边，距离单位为毫米。
          </div>
        </div>
        <div class="am-kpi" v-if="routes.length">
          <span class="hi">有任务 <b>{{ activeAgvCount }}</b> 台</span>
          <span class="hi">总里程 <b>{{ (totalMm / 1000).toFixed(1) }}</b> m</span>
          <span class="hi">预计跑完 <b>{{ fmtDuration(etaSeconds) }}</b></span>
        </div>
      </div>

      <div class="am-toolbar">
        <el-button type="primary" :disabled="!activeAgvCount" @click="togglePlay">
          {{ playing ? '暂停' : '播放' }}
        </el-button>
        <el-button :disabled="!activeAgvCount" @click="resetAnim">重置</el-button>
        <span class="am-label">倍速</span>
        <el-radio-group v-model="rate" size="small">
          <el-radio-button :value="1">1×</el-radio-button>
          <el-radio-button :value="2">2×</el-radio-button>
          <el-radio-button :value="5">5×</el-radio-button>
          <el-radio-button :value="10">10×</el-radio-button>
        </el-radio-group>
        <span class="am-label">进度</span>
        <el-slider
          v-model="progressPct"
          :min="0"
          :max="100"
          :step="0.5"
          :disabled="!activeAgvCount"
          class="am-slider"
          @input="onScrub"
        />
        <span class="am-clock">{{ fmtDuration(elapsed) }}</span>
        <span class="am-spacer"></span>
        <span class="am-label">显示</span>
        <el-checkbox v-model="showTrail" size="small">轨迹</el-checkbox>
        <el-checkbox v-model="showNodes" size="small">路网节点</el-checkbox>
      </div>

      <div class="am-hint" :class="{ 'is-playing': playing }">
        <span class="dot-mark"></span>
        {{ hintText }}
      </div>

      <div class="am-canvas" v-loading="loading">
        <div class="am-readout am-forge" aria-hidden="true">
          <b>{{ !activeAgvCount ? '待命' : playing ? '回放中' : elapsed >= maxSeconds ? '回放结束' : elapsed ? '已暂停' : '就绪' }}</b>
          {{ rate }}×
        </div>
        <svg class="am-compass am-forge" viewBox="0 0 48 62" aria-label="上方为北">
          <text x="24" y="10" text-anchor="middle" fill="currentColor">N</text>
          <circle cx="24" cy="37" r="17" fill="none" stroke="currentColor" opacity=".45" />
          <path d="M2 37h9m26 0h9M24 50v9" fill="none" stroke="currentColor" />
          <path d="M24 15l8 32-8-6-8 6Z" fill="currentColor" />
          <path d="M24 22l5 20-5-4Z" fill="#10171a" />
        </svg>
        <svg :viewBox="viewBox" class="am-svg" preserveAspectRatio="xMidYMid meet">
          <g v-if="nodes.length" class="am-forge am-scale" :transform="`translate(${PAD} ${scaleInfo.s * (bounds.y1 - bounds.y0) + PAD + 45})`">
            <path :d="`M0 -5V0H${scaleBar.width}V-5 M${scaleBar.width / 2} 0V-3`" fill="none" stroke="currentColor" />
            <text :x="scaleBar.width + 7" y="2" fill="currentColor">{{ scaleBar.label }}</text>
          </g>
          <!-- 底图：通道 -->
          <g class="am-forge" stroke="#39484c" stroke-width="7" stroke-linecap="round">
            <line v-for="(e, i) in edgeLines" :key="'rail' + i"
                  :x1="e.x1" :y1="e.y1" :x2="e.x2" :y2="e.y2" />
          </g>
          <line
            v-for="(e, i) in edgeLines"
            :key="'e' + i"
            :x1="e.x1"
            :y1="e.y1"
            :x2="e.x2"
            :y2="e.y2"
            stroke="var(--am-road, #E1E7ED)"
            :stroke-width="2"
            :stroke-dasharray="e.bidi ? '' : '7 6'"
          />

          <!-- 每台车走过的轨迹（按段上色：空驶虚线 / 载货实线） -->
          <template v-if="showTrail">
            <g v-for="(leg, i) in trailLegs" :key="'t' + i" fill="none"
               stroke-linejoin="round" stroke-linecap="round">
              <polyline :points="leg.points"
                        :stroke="leg.type === 'empty' ? 'var(--am-empty, #B0BEC5)' : leg.color"
                        :stroke-width="leg.type === 'empty' ? 3 : 5"
                        :stroke-dasharray="leg.type === 'empty' ? '10 8' : ''"
                        :opacity="leg.flowOffset == null ? 0.55 : 0.85" />
              <polyline v-if="leg.flowOffset != null" class="am-flow" :points="leg.points"
                        stroke="var(--am-flow, #fff)" stroke-width="2" stroke-dasharray="7 21"
                        :stroke-dashoffset="leg.flowOffset" aria-hidden="true" />
            </g>
          </template>

          <!-- 路网节点 -->
          <g v-if="showNodes">
            <g v-for="n in nodes" :key="'n' + n.code" :transform="`translate(${px(n.code).x} ${px(n.code).y})`">
              <title>{{ n.code }} {{ n.name }}</title>
              <circle class="am-classic" :r="n.node_type === 'dock' ? 5 : n.node_type === 'charger' ? 4.5 : 3"
                      :fill="n.node_type === 'dock' ? '#0F9DA8' : n.node_type === 'charger' ? '#27AE60' : '#B7C2CE'" />
              <g class="am-forge">
                <g v-if="n.node_type === 'dock'">
                  <path d="M-4-8H4L8-4V4L4 8H-4L-8 4V-4Z" fill="#182220" stroke="#efb761" stroke-width="1.5" />
                  <rect x="-3" y="-3" width="6" height="6" fill="#efb761" />
                </g>
                <g v-else-if="n.node_type === 'charger'">
                  <circle r="9" fill="#102923" stroke="#52c9b0" stroke-width="1.5" />
                  <path fill="#52c9b0" d="M2-7L-5 1H-1L-2 7L5-1H1Z" />
                </g>
                <circle v-else r="3.5" fill="#192426" stroke="#98aaa8" stroke-width="1.6" />
              </g>
            </g>
            <g class="am-forge am-node-code">
              <text v-for="label in stationLabels" :key="label.code" :x="label.x" :y="label.y"
                    text-anchor="middle">{{ label.code }}</text>
            </g>
          </g>

          <!-- 任务起终点（有任务的才画，避免图上太乱） -->
          <g v-for="p in taskPins" :key="p.type + p.code">
            <circle :cx="px(p.code).x" :cy="px(p.code).y" :r="11" fill="none"
                    :stroke="p.type === 'from' ? 'var(--am-pick, #E17B2A)' : 'var(--am-drop, #162E58)'"
                    stroke-width="2" opacity="0.7" />
          </g>

          <!-- AGV 当前位置 -->
          <g v-for="f in frames" :key="'a' + f.code" class="am-agv">
            <circle :cx="f.x" :cy="f.y" :r="16" :fill="f.color" opacity="0.16" />
            <g v-if="f.dwell" :transform="`translate(${f.x} ${f.y}) rotate(-90)`" fill="none">
              <circle r="16" stroke="var(--am-surface, white)" stroke-width="4" />
              <circle r="16" :stroke="f.color" stroke-width="2.5" opacity="0.2" />
              <circle r="16" :stroke="f.color" stroke-width="2.5" stroke-linecap="round"
                      pathLength="100" stroke-dasharray="100" :stroke-dashoffset="100 - f.dwell.pct" />
            </g>
            <rect class="am-classic" :x="f.x - 9" :y="f.y - 7" width="18" height="14" rx="4"
                  :fill="f.color" stroke="#fff" stroke-width="2" />
            <g class="am-forge" :transform="`translate(${f.x} ${f.y})`" :color="f.color">
              <path d="M-9-10H9V10H-9Z" fill="#0c1315" stroke="currentColor" />
              <path d="M-8-8H8M-8 8H8" stroke="currentColor" stroke-dasharray="2 1.5" stroke-width="2" />
              <path d="M-9-7H9L12-4V4L9 7H-9L-12 4V-4Z" fill="currentColor" stroke="#10171a" />
              <path d="M-9-3V3M9-3V3" stroke="#11191b" stroke-width="2" />
              <path d="M-7-5H7" stroke="#fff" stroke-opacity=".5" />
            </g>
            <text :x="f.x" :y="f.y + 3.5" text-anchor="middle" class="am-agv-id" fill="#fff">
              {{ f.seq }}
            </text>
            <text :x="f.x" :y="f.y + (f.seq % 2 === 0 ? 29 : -21)"
                  text-anchor="middle" class="am-agv-label" :fill="f.color">
              {{ f.code }}{{ f.dwell ? ' 装卸' : '' }}
            </text>
          </g>
        </svg>

        <div class="am-legend">
          <span><i class="dot dock"></i>装卸点</span>
          <span><i class="dot charger"></i>充电位</span>
          <span><i class="line-solid"></i>双向</span>
          <span><i class="line-dash"></i>单向</span>
          <span><i class="line-empty"></i>空驶段</span>
          <span><i class="line-loaded"></i>载货段</span>
          <span class="am-forge"><i class="dot pickup"></i>取货点</span>
          <span class="am-forge"><i class="dot dropoff"></i>送货点</span>
        </div>
      </div>

      <!-- 每台车的执行序列 -->
      <div class="am-table" v-if="rows.length">
        <div class="am-table-head">
          <span class="c1">车辆</span>
          <span class="c2">状态</span>
          <span class="c3">电量</span>
          <span class="c4">任务序列（空驶 → 载货）</span>
          <span class="c5">进度</span>
        </div>
        <div v-for="r in rows" :key="r.code" class="am-row">
          <span class="c1">
            <i class="swatch" :style="{ background: r.color }"></i>{{ r.code }}
          </span>
          <span class="c2">
            <el-tag v-if="r.dwell" class="am-countdown" size="small" type="warning" effect="plain">
              装卸 {{ r.dwell.remaining }} 秒
            </el-tag>
            <el-tag v-else size="small" :type="r.statusType" effect="plain">{{ r.statusLabel }}</el-tag>
          </span>
          <span class="c3">
            <i class="am-forge am-battery" :class="{ low: Number(r.battery) <= 10 }" aria-hidden="true">
              <i :style="{ width: r.battery + '%' }"></i>
            </i>{{ r.battery }}%
          </span>
          <span class="c4">
            <template v-if="r.tasks.length">
              <span v-for="(t, i) in r.tasks" :key="t.code" class="am-chip">
                {{ i > 0 ? '→' : '' }}{{ t.from_node_code }}→{{ t.to_node_code }}
              </span>
            </template>
            <span v-else class="am-idle">无在执行任务（停在 {{ r.node || '未知节点' }}）</span>
          </span>
          <span class="c5">
            <span class="am-bar"><i :style="{ width: r.pct + '%', background: r.color }"></i></span>
            <em>{{ r.pct.toFixed(0) }}%</em>
          </span>
        </div>
      </div>

      <div class="am-foot">
        <div>
          预计用时为<b>行驶里程 ÷ 台账车速 + 各趟装卸时间</b>。{{ handlingText }}
          灰色虚线表示空驶，彩色实线表示载货。车辆到达送货点后停留，路线不可达的车辆停在原地。
        </div>
        <div class="am-note">
          派车后，车辆台账即显示运行中。搬运任务点击「开始」后才从「已派车」转为「执行中」。
          回放从车辆登记位置出发，先执行已开始的任务，再按下发的计划时间行驶。没有计划时间的任务按优先级和编号排列。
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * W6 · AGV 地图动画。
 *
 * 为什么放在前端算路径：
 *   要动画就得知道"车从 A 到 B 具体经过哪些节点"，后端只存了起终点与计划里程。
 *   路网只有 29 个节点，前端跑一遍 Dijkstra 是毫秒级；
 *   为这个再加一个"返回路径几何"的接口，等于给后端加一份和路径规划重复的职责。
 *   所以这里前端按 road-edges 建图现算，口径与后端 shortest-path 一致（同权重 Dijkstra）。
 *
 * 三条约束（写在代码里，防止以后被"优化"掉）：
 *   1. 不造车：只画台账里 is_active 的车，没有任务的车停在 current_node，不虚构轨迹
 *   2. 不猜路：起点与任务起点不可达时不画直线，直接原地不动
 *   3. 不美化数字：进度按时间轴算（里程 ÷ 车速 + 装卸停留），ETA 取最慢那台，都不做平滑
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  fetchAgvs,
  fetchRoadEdges,
  fetchRoadNodes,
  fetchTransportTasks
} from '@/api/logistics'

const nodes = ref([])
const edges = ref([])
const agvs = ref([])
const tasks = ref([])
const loading = ref(false)

const showTrail = ref(true)
const showNodes = ref(true)

// 动画状态
const playing = ref(false)
const rate = ref(2)
const elapsed = ref(0)        // 动画内经过的秒数（已乘倍速前的时间）
let rafId = null
let lastTs = null

const COLORS = ['#E17B2A', '#0F9DA8', '#7B1FA2', '#C0392B', '#2E7D32', '#546E7A']
  .map((color, i) => `var(--am-vehicle-${i + 1}, ${color})`)

// ---------------- 坐标换算（与路径规划页同一套） ----------------
const PAD = 60
const SPAN_W = 1120
const SPAN_H = 520

const bounds = computed(() => {
  if (!nodes.value.length) return { x0: 0, x1: 1, y0: 0, y1: 1 }
  const xs = nodes.value.map((n) => n.x)
  const ys = nodes.value.map((n) => n.y)
  return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) }
})

const scaleInfo = computed(() => {
  const b = bounds.value
  const w = b.x1 - b.x0 || 1
  const h = b.y1 - b.y0 || 1
  const s = Math.min((SPAN_W - PAD * 2) / w, (SPAN_H - PAD * 2) / h)
  return { s, b }
})

const viewBox = computed(() => {
  const { s, b } = scaleInfo.value
  return `0 0 ${(b.x1 - b.x0) * s + PAD * 2} ${(b.y1 - b.y0) * s + PAD * 2}`
})

// 保持比例尺和路网共用 mm 到 SVG 坐标的换算，换路网后仍显示真实距离。
const scaleBar = computed(() => {
  const s = scaleInfo.value.s
  const maxMm = 100 / s
  const unit = 10 ** Math.floor(Math.log10(maxMm))
  const mm = [5, 2, 1].find((n) => n * unit <= maxMm) * unit
  return { width: mm * s, label: mm >= 1000 ? mm / 1000 + ' m' : mm + ' mm' }
})

const nodeMap = computed(() => {
  const m = {}
  nodes.value.forEach((n) => { m[n.code] = n })
  return m
})

function px(code) {
  const n = nodeMap.value[code]
  if (!n) return { x: 0, y: 0 }
  const { s, b } = scaleInfo.value
  // 路网 y 向北为正，SVG y 向下为正 → 翻转
  return { x: PAD + (n.x - b.x0) * s, y: PAD + (b.y1 - n.y) * s }
}

const edgeLines = computed(() =>
  edges.value
    .filter((e) => nodeMap.value[e.from_code] && nodeMap.value[e.to_code])
    .map((e) => ({
      x1: px(e.from_code).x,
      y1: px(e.from_code).y,
      x2: px(e.to_code).x,
      y2: px(e.to_code).y,
      bidi: !!e.is_bidirectional
    }))
)

// ---------------- 建图与最短路（Dijkstra，同后端口径） ----------------
const adj = computed(() => {
  const g = {}
  const push = (a, b, d) => {
    if (!g[a]) g[a] = []
    g[a].push({ to: b, d })
  }
  edges.value.forEach((e) => {
    if (!e.is_active && e.is_active !== undefined) return
    // distance 从 DRF 出来是字符串（DecimalField），必须转数字，
    // 否则 "12345.0" + "6789.0" 会变成字符串拼接，一路 NaN 到进度条
    const d = Number(e.distance)
    if (!Number.isFinite(d) || d <= 0) return
    push(e.from_code, e.to_code, d)
    if (e.is_bidirectional) push(e.to_code, e.from_code, d)
  })
  return g
})

/** 返回 { codes: [...], mm } 或 null（不可达） */
function shortest(fromCode, toCode) {
  if (!fromCode || !toCode) return null
  if (fromCode === toCode) return { codes: [fromCode], mm: 0 }
  const g = adj.value
  const dist = { [fromCode]: 0 }
  const prev = {}
  const done = {}
  const heap = [{ code: fromCode, d: 0 }]

  while (heap.length) {
    // 29 个节点，线性取最小比堆更快也更省事
    let bi = 0
    for (let i = 1; i < heap.length; i += 1) if (heap[i].d < heap[bi].d) bi = i
    const cur = heap.splice(bi, 1)[0]
    if (done[cur.code]) continue
    done[cur.code] = true
    if (cur.code === toCode) break
    for (const nb of g[cur.code] || []) {
      const nd = cur.d + nb.d
      if (dist[nb.to] === undefined || nd < dist[nb.to]) {
        dist[nb.to] = nd
        prev[nb.to] = cur.code
        heap.push({ code: nb.to, d: nd })
      }
    }
  }

  if (dist[toCode] === undefined) return null
  const codes = [toCode]
  while (codes[0] !== fromCode) {
    const p = prev[codes[0]]
    if (!p) return null
    codes.unshift(p)
  }
  return { codes, mm: dist[toCode] }
}

// ---------------- 每台车的路线 ----------------
const runningStatuses = ['assigned', 'running']

function compareTasks(a, b) {
  // 调度会优化同一台车的任务顺序，不能再用原始优先级覆盖已下发的计划。
  if (a.status !== b.status) return a.status === 'running' ? -1 : 1
  if (!!a.plan_start !== !!b.plan_start) return a.plan_start ? -1 : 1
  return String(a.plan_start || '').localeCompare(String(b.plan_start || ''))
    || a.priority - b.priority
    || a.code.localeCompare(b.code)
}

const routes = computed(() => {
  const list = []
  const activeAgvs = agvs.value.filter((a) => a.is_active !== false)

  activeAgvs.forEach((agv, idx) => {
    const myTasks = tasks.value
      .filter((t) => t.agv_code === agv.code && runningStatuses.includes(t.status))
      .sort(compareTasks)

    const legs = []
    let cur = agv.current_node_code
    let totalMm = 0
    let ok = true
    const speed = Number(agv.speed) || 1000

    for (const t of myTasks) {
      if (!cur || !t.from_node_code || !t.to_node_code) { ok = false; break }

      // 空驶：当前位置 → 任务起点
      if (cur !== t.from_node_code) {
        const seg = shortest(cur, t.from_node_code)
        if (!seg) { ok = false; break }
        legs.push({ type: 'empty', codes: seg.codes, mm: seg.mm, task: t.code })
        totalMm += seg.mm
      }
      // 每趟的装卸合计记在本趟载货段末尾，最后一趟也要计入。
      const seg2 = shortest(t.from_node_code, t.to_node_code)
      if (!seg2) { ok = false; break }
      legs.push({
        type: 'loaded', codes: seg2.codes, mm: seg2.mm, task: t.code,
        handling: Number(t.handling_seconds || 0)
      })
      totalMm += seg2.mm
      cur = t.to_node_code
    }

    // 时间轴：走一段 + 卸/装停留。装卸秒数由后端给（scheduling.DEFAULT_HANDLING_SECONDS），
    // 前端不再自己写 120 —— 两边一旦不一致，动画和调度算的 ETA 就会对不上。
    const timeline = []
    let clock = 0
    let dwellS = 0
    if (ok) {
      for (const leg of legs) {
        const dur = leg.mm / speed
        timeline.push({ kind: 'move', leg, t0: clock, t1: clock + dur })
        clock += dur
        if (leg.type === 'loaded' && leg.handling > 0) {
          timeline.push({
            kind: 'dwell', leg, node: leg.codes[leg.codes.length - 1],
            t0: clock, t1: clock + leg.handling
          })
          clock += leg.handling
          dwellS += leg.handling
        }
      }
    }

    list.push({
      code: agv.code,
      seq: idx + 1,
      color: COLORS[idx % COLORS.length],
      status: agv.status,
      status_label: agv.status_label,
      battery: Number(agv.battery),
      speed: Number(agv.speed) || 1000,
      node: agv.current_node_code,
      tasks: myTasks,
      legs: ok ? legs : [],
      timeline,
      totalS: clock,
      dwellS,
      totalMm: ok ? totalMm : 0,
      reachable: ok,
      startPoint: cur && !myTasks.length ? px(agv.current_node_code) : null,
      startCode: agv.current_node_code
    })
  })

  return list
})

const activeRoutes = computed(() => routes.value.filter((r) => r.legs.length))

const activeAgvCount = computed(() => activeRoutes.value.length)

const totalMm = computed(() =>
  activeRoutes.value.reduce((s, r) => s + r.totalMm, 0))

/** 全部跑完所需秒数：取最慢那台（各车并行）。含装卸停留，与调度口径同源 */
const etaSeconds = computed(() => {
  let m = 0
  activeRoutes.value.forEach((r) => {
    if (r.totalS > m) m = r.totalS
  })
  return Math.round(m)
})

/** 某时刻已走里程（停留时不再前进） */
function travelledMm(route, t) {
  let mm = 0
  for (const ev of route.timeline) {
    if (ev.kind === 'dwell') {
      if (t < ev.t1) break
      continue
    }
    if (t >= ev.t1) {
      mm += ev.leg.mm
      continue
    }
    mm += Math.max(0, t - ev.t0) * route.speed
    break
  }
  return Math.min(mm, route.totalMm)
}

/** 某时刻坐标：移动段内插值，停留段停在终点不动 */
function positionAt(route, t) {
  if (!route.legs.length) {
    const p = route.startCode ? px(route.startCode) : { x: 0, y: 0 }
    return p
  }
  const last = route.timeline[route.timeline.length - 1]
  for (const ev of route.timeline) {
    if (t <= ev.t1 || ev === last) {
      if (ev.kind === 'dwell') return px(ev.node)
      const mm = Math.min(Math.max(0, t - ev.t0) * route.speed, ev.leg.mm)
      const ratio = ev.leg.mm > 0 ? mm / ev.leg.mm : 1
      return pointOnLeg(ev.leg, Math.min(ratio, 1))
    }
  }
  return px(route.startCode || '')
}

// ---------------- 位置插值 ----------------
function pointOnLeg(leg, ratio) {
  const codes = leg.codes
  if (!codes || codes.length === 0) return { x: 0, y: 0 }
  if (codes.length === 1) return px(codes[0])
  // 按节点等分近似（同一段路上各边长度差异不大，且只影响视觉平滑度）
  const segCount = codes.length - 1
  const f = ratio * segCount
  const i = Math.min(Math.floor(f), segCount - 1)
  const local = f - i
  const a = px(codes[i])
  const b = px(codes[i + 1])
  return { x: a.x + (b.x - a.x) * local, y: a.y + (b.y - a.y) * local }
}

// 共用回放时钟。抵达时开始停留，离站时清除。
const phases = computed(() => {
  const t = elapsed.value
  return new Map(routes.value.map((r) => {
    const ev = r.timeline.find((e) => e.t0 <= t && t < e.t1)
    const dwell = ev?.kind === 'dwell' ? {
      pct: 100 * (t - ev.t0) / (ev.t1 - ev.t0),
      remaining: Math.ceil(ev.t1 - t)
    } : null
    return [r.code, { ev, dwell }]
  }))
})

const frames = computed(() =>
  routes.value.map((r) => {
    const p = positionAt(r, Math.min(elapsed.value, r.totalS))
    return { code: r.code, seq: r.seq, color: r.color, ...p, dwell: phases.value.get(r.code).dwell }
  })
)

// 车辆经过工位时让出标签位置，避免车号与站点编号叠在一起。
const stations = computed(() => nodes.value
  .filter((n) => n.node_type === 'dock' || n.node_type === 'charger')
  .map((n) => {
    const { x, y } = px(n.code)
    return { code: n.code, x, y: y + 26 }
  }))
const stationLabels = computed(() => stations.value.filter((n) =>
  !frames.value.some((f) => Math.abs(f.x - n.x) < 51 && Math.abs(f.y - n.y) < 38)
))

/** 已走过的轨迹段（按已走里程裁掉未走部分） */
const trailLegs = computed(() => {
  const out = []
  routes.value.forEach((r) => {
    if (!r.legs.length) return
    let rest = travelledMm(r, elapsed.value)
    const { ev } = phases.value.get(r.code)
    for (const leg of r.legs) {
      if (rest <= 0) break
      const used = Math.min(rest, leg.mm)
      const ratio = leg.mm > 0 ? used / leg.mm : 1
      const codes = leg.codes
      const segCount = codes.length - 1
      const f = ratio * segCount
      const full = Math.floor(f)
      const pts = []
      for (let i = 0; i <= full && i < codes.length; i += 1) {
        const p = px(codes[i])
        pts.push(`${p.x},${p.y}`)
      }
      if (full < segCount) {
        const local = f - full
        const a = px(codes[full])
        const b = px(codes[full + 1])
        pts.push(`${a.x + (b.x - a.x) * local},${a.y + (b.y - a.y) * local}`)
      }
      if (pts.length >= 2) {
        // 只有正在载货行驶的路段叠加顺向流线。
        const flowOffset = ev?.kind === 'move' && ev.leg === leg && leg.type === 'loaded'
          ? -((elapsed.value - ev.t0) * 8 % 28) : null
        out.push({ points: pts.join(' '), type: leg.type, color: r.color, flowOffset })
      }
      rest -= leg.mm
    }
  })
  return out
})

/** 任务起终点标记（去重） */
const taskPins = computed(() => {
  const seen = new Set()
  const out = []
  activeRoutes.value.forEach((r) => {
    r.tasks.forEach((t) => {
      const k1 = 'from' + t.from_node_code
      if (!seen.has(k1)) { seen.add(k1); out.push({ code: t.from_node_code, type: 'from' }) }
      const k2 = 'to' + t.to_node_code
      if (!seen.has(k2)) { seen.add(k2); out.push({ code: t.to_node_code, type: 'to' }) }
    })
  })
  return out
})

// ---------------- 播放控制 ----------------
const maxSeconds = computed(() => {
  let m = 0
  activeRoutes.value.forEach((r) => {
    const s = r.totalS || 0
    if (s > m) m = s
  })
  return m || 1
})

const progressPct = computed({
  get: () => Math.min(100, (elapsed.value / maxSeconds.value) * 100),
  set: () => {}
})

function pauseAnim() {
  playing.value = false
  if (rafId !== null) cancelAnimationFrame(rafId)
  rafId = null
  lastTs = null
}

function onScrub(v) {
  pauseAnim()
  elapsed.value = (v / 100) * maxSeconds.value
}

function togglePlay() {
  if (playing.value) return pauseAnim()
  if (elapsed.value >= maxSeconds.value) elapsed.value = 0
  playing.value = true
  rafId = requestAnimationFrame(tick)
}

function tick(ts) {
  rafId = null
  if (!playing.value) return
  if (lastTs === null) lastTs = ts
  const dt = (ts - lastTs) / 1000
  lastTs = ts
  elapsed.value = Math.min(elapsed.value + dt * rate.value, maxSeconds.value)
  if (elapsed.value >= maxSeconds.value) return pauseAnim()
  rafId = requestAnimationFrame(tick)
}

function resetAnim() {
  pauseAnim()
  elapsed.value = 0
}

// ---------------- 表格 ----------------
const statusTypeOf = (s) => ({
  idle: 'info', running: 'success', charging: 'warning', fault: 'danger'
}[s] || 'info')

const rows = computed(() =>
  routes.value.map((r) => ({
    code: r.code,
    color: r.color,
    // 有任务时展示当前任务状态，没任务时展示台账状态。
    statusLabel: r.tasks.length
      ? (r.tasks[0].status === 'running' ? '执行中' : '已派车')
      : (r.status_label || r.status),
    statusType: r.tasks[0]?.status === 'assigned' ? 'primary' : statusTypeOf(r.status),
    battery: r.battery.toFixed(0),
    dwell: phases.value.get(r.code).dwell,
    node: r.node,
    tasks: r.tasks,
    pct: r.totalS > 0 ? Math.min(100, (elapsed.value / r.totalS) * 100) : 0
  }))
)

const handlingText = computed(() => {
  const times = tasks.value.map((t) => t.handling_seconds)
  if (times.some((t) => t == null)) return '未提供装卸时间的任务仅计算行驶时间。'
  if (times.length && new Set(times).size === 1) return `每趟装卸停留 ${fmtDuration(times[0])}。`
  return '装卸时长由搬运任务接口提供。'
})

const hintText = computed(() => {
  if (loading.value) return '正在加载路网与车辆'
  if (!nodes.value.length) return '路网为空，请先用 import_road_network 导入节点和道路。'
  if (!tasks.value.length) return '当前没有已派车或执行中的任务。请在「调度工作台」生成并下发方案，再刷新地图。'
  if (!activeAgvCount.value) return '没有可回放的路线，请检查车辆位置和路网连通性。'
  if (!playing.value && elapsed.value === 0) return '点「播放」开始回放；灰色虚线是空驶，彩色实线是载货'
  if (elapsed.value >= maxSeconds.value) return '回放结束，点「重置」可再放一遍'
  return `车辆在送货点停留时，里程保持不变，时间进度继续推进。${handlingText.value}`
})

function fmtDuration(sec) {
  const s = Math.max(0, Math.round(sec))
  const m = Math.floor(s / 60)
  return m > 0 ? `${m} 分 ${String(s % 60).padStart(2, '0')} 秒` : `${s} 秒`
}

// ---------------- 数据 ----------------
// StandardPagination 最多返回 200 条。按实际收到的条数判断还有没有下一页。
async function fetchAllPages(fetchPage, params = {}) {
  const items = []
  for (let page = 1; ; page += 1) {
    const { results = [], count = 0 } = await fetchPage({ ...params, page, page_size: 200 })
    items.push(...results)
    if (!results.length || items.length >= count) return items
  }
}

async function load() {
  loading.value = true
  try {
    const [nodeList, edgeList, agvList, assigned, running] = await Promise.all([
      fetchAllPages(fetchRoadNodes, { is_active: true }),
      fetchAllPages(fetchRoadEdges, { is_active: true }),
      fetchAllPages(fetchAgvs, { is_active: true }),
      fetchAllPages(fetchTransportTasks, { status: 'assigned', ordering: 'code' }),
      fetchAllPages(fetchTransportTasks, { status: 'running', ordering: 'code' })
    ])
    nodes.value = nodeList
    edges.value = edgeList
    agvs.value = agvList
    // 两个请求之间开始执行的任务可能出现两次，优先保留 running。
    tasks.value = [...new Map([...assigned, ...running].map((t) => [t.code, t])).values()]
  } catch (e) {
    console.error('[AgvMap] 加载失败', e)
    ElMessage.error('路网或车辆数据加载失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

onMounted(load)

onBeforeUnmount(pauseAnim)
</script>

<style scoped>
.am-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid #eef1f5;
}
.am-title { font-size: 18px; font-weight: 700; color: #162e58; }
.am-sub { margin-top: 4px; font-size: 12px; color: #6b7280; }
.am-kpi { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; color: #6b7280; }
.am-kpi b { color: #162e58; font-size: 14px; }

.am-toolbar {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding: 14px 0 8px;
}
.am-label { font-size: 13px; color: #6b7280; }
.am-slider { width: 180px; margin: 0 6px; }
.am-clock { font-family: Consolas, Monaco, monospace; font-size: 13px; color: #162e58; min-width: 74px; }
.am-spacer { flex: 1 1 auto; }

.am-hint {
  display: flex; align-items: center; gap: 8px;
  font-size: 12.5px; color: #0b7b84;
  background: #f0f8f9; border: 1px solid #d8ecee;
  border-radius: 6px; padding: 7px 12px; margin-bottom: 10px;
}
.dot-mark { position: relative; width: 7px; height: 7px; border-radius: 50%; background: #0f9da8; flex: none; }
.am-flow { display: none; }
@media (prefers-reduced-motion: no-preference) {
  html:not([data-motion='reduced']) .am-flow { display: inline; }
  html:not([data-motion='reduced']) .am-hint.is-playing .dot-mark::after {
    content: ''; position: absolute; inset: -1px; border-radius: 50%;
    border: 1px solid #0f9da8; animation: am-pulse 2.2s ease-out infinite;
  }
}
@keyframes am-pulse {
  0% { transform: scale(1); opacity: 0.65; }
  75%, 100% { transform: scale(2.1); opacity: 0; }
}

.am-canvas {
  position: relative; border: 1px solid #eef1f5; border-radius: 10px;
  background: #fbfcfd; padding: 6px;
}
.am-svg { width: 100%; height: 520px; display: block; }
.am-agv-id { font-size: 10px; font-weight: 700; }
.am-agv-label { font-size: 11px; font-weight: 700; paint-order: stroke; stroke: white; stroke-width: 3px; }
.am-countdown { font-variant-numeric: tabular-nums; }

.am-legend {
  display: flex; gap: 18px; flex-wrap: wrap;
  padding: 8px 12px 4px; font-size: 12px; color: #6b7280;
}
.am-legend span { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
.dot.dock { background: #0f9da8; }
.dot.charger { background: #27ae60; }
.line-solid, .line-dash { width: 22px; height: 0; border-top: 2px solid #c9d2dc; display: inline-block; }
.line-dash { border-top-style: dashed; }
.line-empty { width: 22px; height: 0; border-top: 3px dashed #b0bec5; display: inline-block; }
.line-loaded { width: 22px; height: 0; border-top: 4px solid #e17b2a; display: inline-block; }

.am-table { margin-top: 14px; border: 1px solid #eef1f5; border-radius: 8px; overflow: hidden; }
.am-table-head, .am-row {
  display: grid;
  grid-template-columns: 110px 92px 70px 1fr 150px;
  align-items: center; gap: 8px; padding: 9px 12px; font-size: 12.5px;
}
.am-table-head { background: #f5f7fa; color: #6b7280; font-weight: 600; }
.am-row { border-top: 1px solid #f2f5f8; color: #364152; }
.swatch { width: 9px; height: 9px; border-radius: 2px; display: inline-block; margin-right: 6px; }
.am-chip { font-family: Consolas, Monaco, monospace; color: #162e58; margin-right: 4px; }
.am-idle { color: #9aa7b4; }
.am-bar { display: inline-block; width: 92px; height: 7px; background: #eef1f5; border-radius: 4px; overflow: hidden; vertical-align: middle; }
.am-bar i { display: block; height: 100%; }
.am-row em { font-style: normal; margin-left: 8px; color: #6b7280; }

.am-foot { padding-top: 12px; font-size: 12px; color: #6b7280; line-height: 1.75; }
.am-note { margin-top: 6px; color: #8a97a6; }

/* 地图局部主题。轨迹、车身、表格共用同一套车辆色，切换主题不重置回放。 */
.am-forge, .am-legend .am-forge { display: none; }
html[data-theme="forge"] .am-page {
  --am-surface: #10171a;
  --am-ink: #eee7d5;
  --am-muted: #9cafae;
  --am-rim: #415053;
  --am-brass: #efb761;
  --am-jade: #52c9b0;
  --am-vehicle-1: var(--am-brass);
  --am-vehicle-2: var(--am-jade);
  --am-vehicle-3: #96bfff;
  --am-vehicle-4: #ff8069;
  --am-vehicle-5: #d4a7fa;
  --am-vehicle-6: #c8d888;
  --am-road: #748582;
  --am-empty: #c0cbc8;
  --am-flow: #10171a;
  --am-pick: #ff916d;
  --am-drop: #93c9ff;
  color: var(--am-ink);
}
html[data-theme="forge"] .am-classic { display: none; }
html[data-theme="forge"] .am-forge { display: inline; }
html[data-theme="forge"] .am-head { flex-wrap: wrap; border-color: var(--am-rim); }
html[data-theme="forge"] .am-title { color: var(--am-ink); letter-spacing: .03em; }
html[data-theme="forge"] .am-title::before {
  content: ''; display: inline-block; width: 21px; height: 14px; margin-right: 9px;
  background: repeating-linear-gradient(115deg, var(--am-brass) 0 4px, transparent 4px 7px);
}
html[data-theme="forge"] .am-page :is(.am-sub, .am-label, .am-kpi, .am-foot, .am-note, .am-row em, .am-idle) {
  color: var(--am-muted);
}
html[data-theme="forge"] .am-kpi {
  border: 1px solid var(--am-rim); border-radius: 4px;
  background: var(--am-surface); box-shadow: inset 0 2px 4px #0006; gap: 0;
}
html[data-theme="forge"] .am-kpi .hi { padding: 7px 12px; white-space: nowrap; }
html[data-theme="forge"] .am-kpi .hi + .hi { border-left: 1px solid var(--am-rim); }
html[data-theme="forge"] .am-kpi b {
  margin-left: 4px; font-family: Consolas, monospace; color: var(--am-brass); font-size: 16px;
}
html[data-theme="forge"] .am-slider { flex: 1 1 135px; max-width: 330px; }
html[data-theme="forge"] .am-clock {
  padding: 6px 9px; min-width: 96px; text-align: center; font-variant-numeric: tabular-nums;
  color: var(--am-jade); background: var(--am-surface);
  border: 1px solid var(--am-rim); border-radius: 3px; box-shadow: inset 0 2px 4px #0006;
}
html[data-theme="forge"] .am-hint {
  color: #bcdad2; background: #152525; border-color: #35504e; border-radius: 3px;
}
html[data-theme="forge"] .dot-mark { background: var(--am-jade); }
html[data-theme="forge"] .am-canvas {
  border: 1px solid #556265; border-radius: 5px; padding: 0;
  background-color: var(--am-surface);
  background-image: linear-gradient(#638b8616 1px, transparent 1px),
    linear-gradient(90deg, #638b8616 1px, transparent 1px),
    radial-gradient(ellipse at center, #1b3133aa, transparent 82%);
  background-size: 24px 24px, 24px 24px, 100% 100%;
  box-shadow: inset 0 0 0 4px #202c2f, inset 0 0 0 5px #384448, inset 0 5px 28px #0009;
}
html[data-theme="forge"] .am-svg { height: clamp(365px, 48vh, 570px); }
.am-readout, .am-compass {
  position: absolute; pointer-events: none; color: var(--am-muted); font: bold 12px Consolas, monospace;
}
.am-readout { top: 17px; left: 20px; }
.am-readout b { font-weight: 500; color: var(--am-jade); margin-right: 10px; }
.am-readout::before {
  content: ''; display: inline-block; width: 6px; height: 6px; vertical-align: 1px; margin-right: 7px;
  border: 1px solid var(--am-jade); transform: rotate(45deg);
}
.am-compass { width: 40px; top: 16px; right: 17px; }
.am-scale, .am-node-code { font: 11px Consolas, monospace; color: var(--am-muted); pointer-events: none; }
.am-node-code { fill: #b2c2bf; stroke: #10171a; stroke-width: 4px; paint-order: stroke; }
html[data-theme="forge"] .am-agv-id { fill: #10171a; font: bold 11px Consolas, monospace; }
html[data-theme="forge"] .am-agv-label {
  font-size: 12px; font-family: Consolas, monospace; stroke: #10171a; stroke-width: 4px;
}
html[data-theme="forge"] .am-legend {
  color: #c3cfcb; padding: 10px 14px; border-top: 1px solid var(--am-rim);
  border-radius: 0 0 4px 4px; background: #182327; gap: 9px 22px;
}
html[data-theme="forge"] .am-legend span.am-forge { display: inline-flex; }
html[data-theme="forge"] .am-legend::before,
html[data-theme="forge"] .am-legend::after {
  content: ''; width: 8px; height: 8px; align-self: center;
  background: linear-gradient(135deg, #727e7e 43%, #162025 44% 58%, #626e6c 59%);
  border: 1px solid #0a1012; border-radius: 50%; box-shadow: 0 1px 0 #ffffff24;
}
html[data-theme="forge"] .am-legend::after { margin-left: auto; }
html[data-theme="forge"] .dot.dock {
  background: var(--am-brass); border-radius: 0;
  clip-path: polygon(25% 0,75% 0,100% 25%,100% 75%,75% 100%,25% 100%,0 75%,0 25%);
}
html[data-theme="forge"] .dot.charger {
  background: var(--am-jade); clip-path: polygon(70% 0,0 56%,43% 56%,30% 100%,100% 42%,58% 42%);
  border-radius: 0; height: 14px;
}
.dot.pickup { border: 2px solid var(--am-pick); }
.dot.dropoff { border: 2px solid var(--am-drop); }
html[data-theme="forge"] .am-legend :is(.line-solid, .line-dash) { border-color: var(--am-road); }
html[data-theme="forge"] .line-empty { border-color: var(--am-empty); }
html[data-theme="forge"] .line-loaded { border-color: var(--am-brass); }
html[data-theme="forge"] .am-table { border-color: var(--am-rim); border-radius: 4px; overflow-x: auto; }
html[data-theme="forge"] .am-table :is(.am-table-head, .am-row) {
  grid-template-columns: 105px 95px 84px minmax(122px, 1fr) 150px;
  min-width: 616px; font-variant-numeric: tabular-nums;
}
html[data-theme="forge"] .am-table-head { background: #243337; color: #b8c7c3; }
html[data-theme="forge"] .am-row { border-color: #344347; color: var(--am-ink); }
html[data-theme="forge"] .am-chip { color: #d7e0da; white-space: nowrap; }
html[data-theme="forge"] .am-bar {
  background: var(--am-surface); border-radius: 1px; height: 9px;
  mask-image: repeating-linear-gradient(90deg, black 0 7px, transparent 7px 9px);
}
html[data-theme="forge"] .am-battery {
  display: inline-block; width: 22px; height: 11px; position: relative; margin-right: 7px;
  border: 1px solid currentColor; border-radius: 2px; padding: 1px; color: var(--am-jade);
}
.am-battery i { display: block; height: 100%; background: currentColor; }
.am-battery::after {
  content: ''; position: absolute; right: -3px; top: 2px; width: 2px; height: 5px; background: currentColor;
}
html[data-theme="forge"] .am-battery.low { color: #ff8069; }
</style>
