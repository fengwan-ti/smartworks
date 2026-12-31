<template>
  <div class="sw-page">
    <div class="sw-card pp-panel">
      <div class="pp-head">
        <div class="pp-title">车间路网</div>
        <div class="pp-health" v-if="health">
          <span class="hi"><b>{{ health.node_count }}</b> 节点</span>
          <span class="hi"><b>{{ health.edge_count }}</b> 边</span>
          <span class="hi">连通分量 <b>{{ health.components }}</b></span>
          <span class="hi">平均绕行比 <b>{{ health.avg_detour_ratio }}</b></span>
          <span class="hi">矩阵耗时 <b>{{ health.cost_ms }} ms</b></span>
        </div>
      </div>

      <div class="pp-toolbar">
        <span class="pp-label">起点</span>
        <NodePicker
          v-model="from"
          :options="nodeOptions"
          placeholder="选择起点"
          @hover="onPickerHover"
        />
        <el-button class="pp-exchange" :disabled="!from || !to || loading" @click="swapNodes"
                   title="交换起终点" aria-label="交换起终点">
          <el-icon><Switch /></el-icon>
        </el-button>
        <span class="pp-label">终点</span>
        <NodePicker
          v-model="to"
          :options="nodeOptions"
          placeholder="选择终点"
          @hover="onPickerHover"
        />

        <el-select v-model="algorithm" aria-label="路径算法" :disabled="loading" style="width: 150px">
          <el-option label="Dijkstra" value="dijkstra" />
          <el-option label="A*" value="astar" />
        </el-select>
        <el-button type="primary" :loading="loading" @click="onPlan">计算最短路径</el-button>
        <el-button @click="onReset">清除</el-button>

        <div class="pp-result" v-if="result">
          <span class="ok">最短距离 <b>{{ (result.distance / 1000).toFixed(2) }}</b> 米</span>
          <span class="dim">{{ result.path.length }} 个节点 · {{ result.path.length - 1 }} 段</span>
        </div>
      </div>

      <div class="pp-path" aria-live="polite">
        <span class="pp-label">路径</span>
        <span class="pp-codes" v-if="result">{{ result.path.join(' → ') }}</span>
        <span v-else class="pp-codes">{{ from || '—' }} → {{ to || '—' }}</span>
      </div>

      <div class="pp-canvas" v-loading="loading">
        <svg :viewBox="viewBox" class="pp-svg" preserveAspectRatio="xMidYMid meet">
          <!-- 边 -->
          <line
            v-for="(e, i) in edges"
            :key="'e' + i"
            :x1="px(e.from_code).x"
            :y1="px(e.from_code).y"
            :x2="px(e.to_code).x"
            :y2="px(e.to_code).y"
            :stroke="isPathEdge(e) ? 'var(--pp-route)' : (isHoverEdge(e) ? 'var(--pp-focus)' : 'var(--pp-rail)')"
            :stroke-width="isPathEdge(e) ? 5 : (isHoverEdge(e) ? 3 : 2)"
            :stroke-dasharray="e.is_bidirectional ? '' : '8 6'"
          />

          <!-- 路径高亮 -->
          <polyline
            v-if="pathPoints"
            :points="pathPoints"
            fill="none"
            stroke="var(--pp-route)"
            stroke-width="7"
            stroke-linejoin="round"
            stroke-linecap="round"
            opacity="0.85"
          />

          <!-- 起终点外圈（画在节点下面，避免遮挡） -->
          <circle
            v-if="from"
            :cx="px(from).x"
            :cy="px(from).y"
            :r="radiusOf(from) + 10"
            fill="none"
            stroke="var(--pp-start)"
            stroke-width="3"
          />
          <circle
            v-if="to"
            :cx="px(to).x"
            :cy="px(to).y"
            :r="radiusOf(to) + 10"
            fill="none"
            stroke="var(--pp-end)"
            stroke-width="3"
          />

          <!-- 节点 -->
          <g v-for="n in nodes" :key="n.code" class="node-g">
            <!-- 透明命中区：半径放大，鼠标容易点中 -->
            <circle
              :cx="px(n.code).x"
              :cy="px(n.code).y"
              :r="radiusOf(n.code) + 12"
              fill="transparent"
              class="hit"
              @mouseenter="hoverCode = n.code"
              tabindex="0"
              role="button"
              :aria-label="n.code + ' ' + n.name"
              @focus="hoverCode = n.code"
              @blur="hoverCode = ''"
              @keydown.enter.prevent="onNodeClick(n.code)"
              @keydown.space.prevent="onNodeClick(n.code)"
              @mouseleave="hoverCode = ''"
              @click="onNodeClick(n.code)"
            />
            <circle
              :cx="px(n.code).x"
              :cy="px(n.code).y"
              :r="radiusOf(n.code)"
              :fill="fillOf(n)"
              :stroke="isHovered(n.code) ? 'var(--pp-focus)' : 'var(--pp-rim)'"
              :stroke-width="isHovered(n.code) ? 3 : 2"
              pointer-events="none"
            />
            <text
              v-if="n.code === from || n.code === to"
              :x="px(n.code).x"
              :y="px(n.code).y - radiusOf(n.code) - 14"
              text-anchor="middle"
              class="badge-txt"
              :fill="n.code === from ? 'var(--pp-start)' : 'var(--pp-end)'"
            >{{ n.code === from ? '起' : '终' }}</text>
            <text
              v-if="n.node_type === 'dock' || n.node_type === 'charger' || n.code === from || n.code === to"
              :x="px(n.code).x"
              :y="px(n.code).y + radiusOf(n.code) + (n.code === from || n.code === to ? 24 : 15)"
              text-anchor="middle" class="pp-node-code"
            >{{ n.code }}</text>
          </g>

          <!-- 悬停标签（最后画，保证在最上层）。靠右的节点自动左翻，避免被画布裁掉 -->
          <g v-if="hoveredNode" class="hover-label" pointer-events="none">
            <rect
              :x="labelPos.rectX"
              :y="labelPos.rectY"
              :width="hoverLabelWidth"
              height="26"
              rx="5"
              fill="var(--pp-tooltip)"
              stroke="var(--pp-rail)"
              opacity="0.94"
            />
            <text
              :x="labelPos.textX"
              :y="labelPos.textY"
              :text-anchor="labelPos.anchor"
              class="hover-txt"
              fill="#fff"
            >{{ hoveredNode.code }}　{{ hoveredNode.name }}</text>
          </g>
        </svg>

        <div class="pp-legend">
          <span><i class="dot lane"></i>通道</span>
          <span><i class="dot dock"></i>装卸点</span>
          <span><i class="dot charger"></i>充电位</span>
          <span><i class="line-solid"></i>双向</span>
          <span><i class="line-dash"></i>单向</span>
          <span><i class="ring green"></i>起点</span>
          <span><i class="ring red"></i>终点</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
/** 起终点由列表或路网选取，沿路距离按后端最短路径换算为米。 */
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import NodePicker from '@/components/NodePicker.vue'
import { listRoadEdges, listRoadNodes, networkHealth, shortestPath } from '@/api/logistics'

const nodes = ref([])
const edges = ref([])
const health = ref(null)
const from = ref('')
const algorithm = ref('dijkstra')
const to = ref('')
const result = ref(null)
const loading = ref(false)

/** 图上悬停的节点 */
const hoverCode = ref('')
/** 选择器里悬停的节点（手在下拉里时鼠标不在图上，所以要单独记） */
const pickerHoverCode = ref('')

function onPickerHover(code) {
  pickerHoverCode.value = code || ''
}

const effectiveHover = computed(() => pickerHoverCode.value || hoverCode.value)

const hoveredNode = computed(() =>
  effectiveHover.value ? nodes.value.find((n) => n.code === effectiveHover.value) : null)

const canvasW = computed(() => {
  const { s: sc, b } = scaleInfo.value
  return (b.x1 - b.x0) * sc + PAD * 2
})

const canvasH = computed(() => {
  const { s: sc, b } = scaleInfo.value
  return (b.y1 - b.y0) * sc + PAD * 2
})

/** 标签位置：默认画在节点右侧；右侧放不下就翻到左侧 */
const labelPos = computed(() => {
  const n = hoveredNode.value
  if (!n) return { rectX: 0, rectY: 0, textX: 0, textY: 0, anchor: 'start' }
  const p = px(n.code)
  const r = radiusOf(n.code)
  const w = hoverLabelWidth.value
  const gap = 8
  const padding = 10
  const rectY = Math.min(Math.max(p.y - 13, 4), canvasH.value - 30)

  if (p.x + r + gap + w > canvasW.value - 4) {
    // 右翻左
    const rectX = Math.max(4, p.x - r - gap - w)
    return {
      rectX,
      rectY,
      textX: rectX + padding,
      textY: p.y + 4,
      anchor: 'start'
    }
  }
  const rectX = p.x + r + gap
  return {
    rectX,
    rectY,
    textX: rectX + padding,
    textY: p.y + 4,
    anchor: 'start'
  }
})

const hoverLabelWidth = computed(() => {
  const n = hoveredNode.value
  if (!n) return 0
  const text = `${n.code}　${n.name}`
  let w = 22
  for (const ch of text) {
    w += /[\u4e00-\u9fa5]/.test(ch) ? 13 : 8
  }
  return w
})

// ---------------- 坐标换算 ----------------
const PAD = 70
const SPAN_W = 1120
const SPAN_H = 540

const bounds = computed(() => {
  if (!nodes.value.length) return { x0: 0, x1: 1, y0: 0, y1: 1 }
  const xs = nodes.value.map((n) => n.x)
  const ys = nodes.value.map((n) => n.y)
  return {
    x0: Math.min(...xs),
    x1: Math.max(...xs),
    y0: Math.min(...ys),
    y1: Math.max(...ys)
  }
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
  const usedW = (b.x1 - b.x0) * s + PAD * 2
  const usedH = (b.y1 - b.y0) * s + PAD * 2
  return `0 0 ${usedW} ${usedH}`
})

const nodeMap = computed(() => {
  const m = {}
  nodes.value.forEach((n) => {
    m[n.code] = n
  })
  return m
})

function px(code) {
  const n = nodeMap.value[code]
  if (!n) return { x: 0, y: 0 }
  const { s, b } = scaleInfo.value
  // 路网 y 轴向北为正，SVG y 向下为正 → 翻转
  return {
    x: PAD + (n.x - b.x0) * s,
    y: PAD + (b.y1 - n.y) * s
  }
}

// ---------------- 渲染辅助 ----------------
const nodeOptions = computed(() =>
  [...nodes.value].sort((a, b) => {
    const rank = (n) => (n.node_type === 'dock' ? 0 : n.node_type === 'charger' ? 1 : 2)
    return rank(a) - rank(b) || a.code.localeCompare(b.code)
  })
)

const pathSet = computed(() => new Set(result.value ? result.value.path : []))
const pathPairs = computed(() => {
  const s = new Set()
  if (!result.value) return s
  const p = result.value.path
  for (let i = 0; i < p.length - 1; i += 1) {
    s.add(p[i] + '|' + p[i + 1])
    s.add(p[i + 1] + '|' + p[i])
  }
  return s
})

function isOnPath(code) {
  return pathSet.value.has(code)
}

function isPathEdge(e) {
  return pathPairs.value.has(e.from_code + '|' + e.to_code)
}

/** 悬停时把它相邻的边也提亮，帮助看清这个点连哪几条路 */
function isHoverEdge(e) {
  const h = effectiveHover.value
  if (!h) return false
  return e.from_code === h || e.to_code === h
}

function isHovered(code) {
  return effectiveHover.value === code
}

/** 半径：基准 + 悬停放大 1.6 倍 + 起终点略大 */
function radiusOf(code) {
  const n = nodeMap.value[code]
  const base = !n ? 5 : n.node_type === 'dock' ? 9 : n.node_type === 'charger' ? 8 : 5.5
  let r = base
  if (code === from.value || code === to.value) r = base * 1.25
  if (isHovered(code)) r = base * 1.6 + 2
  return r
}

function fillOf(n) {
  if (isOnPath(n.code)) return 'var(--pp-route)'
  if (isHovered(n.code)) return 'var(--pp-focus)'
  if (n.node_type === 'dock') return 'var(--pp-dock)'
  if (n.node_type === 'charger') return 'var(--pp-charge)'
  return 'var(--pp-lane)'
}

const pathPoints = computed(() => {
  if (!result.value) return ''
  return result.value.path
    .map((c) => {
      const p = px(c)
      return `${p.x},${p.y}`
    })
    .join(' ')
})

// ---------------- 点图选点 ----------------
let requestId = 0
watch([from, to, algorithm], () => {
  requestId++
  result.value = null
  loading.value = false
}, { flush: 'sync' })

function swapNodes() {
  const start = from.value
  from.value = to.value
  to.value = start
  onPlan()
}

function onNodeClick(code) {
  if (!from.value) {
    from.value = code
    return
  }
  if (!to.value) {
    if (code === from.value) {
      ElMessage.warning('终点不能与起点相同')
      return
    }
    to.value = code
    onPlan()
    return
  }
  // 已有一组，重新开始
  from.value = code
  to.value = ''
}

// ---------------- 数据与操作 ----------------
async function load() {
  loading.value = true
  try {
    const [nodePage, edgePage, h] = await Promise.all([
      listRoadNodes({ is_active: true }),
      listRoadEdges({ is_active: true }),
      networkHealth()
    ])
    nodes.value = nodePage.results || []
    edges.value = edgePage.results || []
    health.value = h
  } catch (e) {
    console.error('[PathPlanner] 加载路网失败', e)
  } finally {
    loading.value = false
  }
}

async function onPlan() {
  if (!from.value || !to.value) {
    ElMessage.warning('请先选择起点和终点')
    return
  }
  if (from.value === to.value) {
    ElMessage.warning('起点与终点相同')
    return
  }
  const id = ++requestId
  loading.value = true
  try {
    const data = await shortestPath(from.value, to.value, algorithm.value)
    if (id !== requestId) return
    if (!data || !data.path || !data.path.length) {
      ElMessage.error('两点之间不可达')
      result.value = null
    } else {
      result.value = data
    }
  } catch (e) {
    console.error('[PathPlanner] 计算失败', e)
  } finally {
    if (id === requestId) loading.value = false
  }
}

function onReset() {
  from.value = ''
  to.value = ''
  result.value = null
  hoverCode.value = ''
  pickerHoverCode.value = ''
}

onMounted(async () => {
  await load()
  // 默认给一组有演示意义的起终点：原料收发料口 → 成品仓发货口
  const codes = new Set(nodes.value.map((n) => n.code))
  if (codes.has('N004')) from.value = 'N004'
  else if (codes.has('N001')) from.value = 'N001'
  if (codes.has('N029')) to.value = 'N029'
  if (from.value && to.value) onPlan()
})
</script>

<style scoped>
.pp-panel {
  --pp-ink: #162e58;
  --pp-subtle: #6b7280;
  --pp-grid: #eef1f5;
  --pp-field: #fbfcfd;
  --pp-rail: #bac6d2;
  --pp-route: #d47728;
  --pp-focus: #459fa8;
  --pp-rim: #fff;
  --pp-start: #218946;
  --pp-end: #bc3528;
  --pp-dock: #117e8b;
  --pp-charge: #269953;
  --pp-lane: #8998a8;
  --pp-tooltip: #162e58;
}
html.dark .pp-panel {
  --pp-ink: var(--paper);
  --pp-subtle: var(--subtle);
  --pp-grid: var(--edge);
  --pp-field: #10191c;
  --pp-rail: #687d7d;
  --pp-route: var(--brass);
  --pp-focus: #a0e7dd;
  --pp-rim: #10171a;
  --pp-start: var(--mint);
  --pp-end: #ff8069;
  --pp-dock: #81b7e4;
  --pp-charge: var(--mint);
  --pp-lane: #a5b5b6;
  --pp-tooltip: #283d41;
}
.pp-head {
  flex-wrap: wrap;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--pp-grid);
}
.pp-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--pp-ink);
}
.pp-health {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--pp-subtle);
}
.pp-health b {
  color: var(--pp-ink);
  font-size: 14px;
}
.pp-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 14px 0 8px;
}
.pp-label {
  font-size: 13px;
  color: var(--pp-subtle);
}
.pp-result {
  margin-left: auto;
  display: flex;
  align-items: baseline;
  gap: 12px;
}
.pp-result .ok {
  font-size: 14px;
  color: var(--pp-ink);
}
.pp-result .ok b {
  font-size: 22px;
  color: var(--pp-route);
  margin: 0 2px;
}
.pp-result .dim {
  font-size: 12px;
  color: var(--pp-subtle);
}
.pp-canvas {
  position: relative;
  border: 1px solid var(--pp-grid);
  border-radius: 10px;
  background: var(--pp-field);
  padding: 6px;
}
.pp-svg {
  width: 100%;
  height: clamp(340px, 55vh, 630px);
  display: block;
}
.node-g .hit {
  cursor: pointer;
}
.badge-txt {
  font-size: 12px;
  font-weight: 700;
}
.hover-txt {
  font-size: 12px;
  font-weight: 600;
}
.pp-legend {
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
  padding: 8px 12px 4px;
  font-size: 12px;
  color: var(--pp-subtle);
}
.pp-legend span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}
.dot.lane {
  background: var(--pp-lane);
}
.dot.dock {
  background: var(--pp-dock);
}
.dot.charger {
  background: var(--pp-charge);
}
.line-solid,
.line-dash {
  width: 22px;
  height: 0;
  border-top: 2px solid var(--pp-rail);
  display: inline-block;
}
.line-dash {
  border-top-style: dashed;
}
.ring {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 3px solid;
  display: inline-block;
}
.ring.green {
  border-color: var(--pp-start);
}
.ring.red {
  border-color: var(--pp-end);
}
.pp-path {
  margin: 6px 0 12px;
  display: flex;
  gap: 14px;
  align-items: baseline;
  padding: 8px 12px;
  border: 1px solid var(--pp-grid);
  background: var(--pp-field);
  border-radius: 4px;
}
.pp-path .pp-label { flex: none; }
.pp-codes {
  color: var(--pp-ink);
  font: 600 14px/1.5 Consolas, monospace;
  overflow-wrap: anywhere;
}
.pp-node-code, .badge-txt {
  paint-order: stroke;
  stroke: var(--pp-field);
  stroke-width: 4px;
  pointer-events: none;
}
.pp-node-code { font: 12px Consolas, monospace; fill: var(--pp-subtle); }
.pp-exchange { padding: 8px; }
.node-g .hit:focus-visible { outline: 2px solid var(--pp-focus); }
html.dark .pp-canvas {
  background-image: linear-gradient(#638b8616 1px, transparent 1px),
    linear-gradient(90deg, #638b8616 1px, transparent 1px),
    radial-gradient(ellipse at center, #1b3133aa, transparent 82%);
  background-size: 24px 24px, 24px 24px, 100% 100%;
  box-shadow: inset 0 0 0 4px #202c2f, inset 0 0 0 5px #384448, inset 0 5px 28px #0009;
  border-radius: 5px;
}
html.dark .pp-health b, html.dark .pp-codes { color: var(--brass); }
html.dark .pp-legend { border-top: 1px solid var(--edge); background: #182327; padding: 10px; }
</style>
