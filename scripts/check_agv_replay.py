"""D-5 离线复核。运行 python scripts/check_agv_replay.py，需 Node 和已安装的 frontend 依赖。

直接调用项目 Python 调度算法和编译后的 AgvMap.vue。只模拟分页接口及挂载钩子，
不连接数据库或浏览器。输入来自 data 中的车、路网、距离矩阵，以及
demo_w5_schedule.py 的九组起终点、循环优先级和单件数量。

本轮实测三台车各停留 3 次，共 9 次，每次 120 秒。最慢的 AGV-02
按 T08、T07、T09 顺序行驶 116463 毫米，回放 505.57875 秒，
保留一位小数与调度的 505.6 秒一致。模拟分页共取回 402 条任务。
"""
import ast
import json
import runpy
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGISTICS = ROOT / "backend/apps/logistics"


def data(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def scenario():
    schedule = runpy.run_path(str(LOGISTICS / "scheduling.py"))
    demo = LOGISTICS / "management/commands/demo_w5_schedule.py"
    tree = ast.parse(demo.read_text(encoding="utf-8"))
    pairs = next(ast.literal_eval(s.value) for s in tree.body
                 if isinstance(s, ast.Assign) and s.targets[0].id == "DEMO_PAIRS")
    jobs = [{"code": f"T{i+1:02}", "from": a, "to": b, "priority": 1 + i % 3, "weight": 1}
            for i, (a, b) in enumerate(pairs[:9])]
    agvs = [dict(a, node=a["current_node"], current_node_code=a["current_node"], status="running")
            for a in data("agvs-v1.json")["agvs"]]
    matrix = data("road-network-v1-matrix.json")
    ids = matrix["node_ids"]
    dist = {code: dict(zip(ids, row)) for code, row in zip(ids, matrix["matrix"])}
    plan = schedule["plan_multi_agv"](agvs=agvs, tasks=jobs, dist=dist)
    by_code = {t["code"]: t for t in jobs}
    tasks = []
    start = datetime(2026, 12, 1, 8)
    for vehicle in plan["plans"]:
        for leg in vehicle["legs"]:
            task = by_code[leg["task_code"]]
            tasks.append(dict(code=task["code"], priority=task["priority"], status="assigned",
                              agv_code=vehicle["agv_code"], from_node_code=task["from"],
                              to_node_code=task["to"], handling_seconds=schedule["DEFAULT_HANDLING_SECONDS"],
                              plan_start=(start + timedelta(seconds=leg["start_s"])).isoformat(timespec="seconds")))
    network = data("road-network-v1.json")
    edges = [dict(e, from_code=e["from"], to_code=e["to"], distance=str(e["distance"]))
             for e in network["edges"]]
    return dict(agvs=agvs, tasks=tasks, nodes=network["nodes"], edges=edges, plan=plan)


CHECK = r"""
const fs = require('node:fs')
const assert = require('node:assert/strict')
const { parse, compileScript, compileTemplate } = require('vue/compiler-sfc')
const { transformSync } = require('esbuild')
const data = JSON.parse(fs.readFileSync(0, 'utf8'))
const filename = 'src/views/logistics/AgvMap.vue'
const { descriptor, errors } = parse(fs.readFileSync(filename, 'utf8'), { filename })
assert.deepEqual(errors, [])
const script = compileScript(descriptor, { id: 'replay' })
assert.deepEqual(compileTemplate({ source: descriptor.template.content, filename,
  id: 'replay', compilerOptions: { bindingMetadata: script.bindings } }).errors, [])
const code = transformSync(script.content, { format: 'cjs' }).code
const page = (items, { page, page_size }) => ({
  count: items.length,
  results: items.slice((page - 1) * page_size, page * page_size)
})
const requests = []
const api = {
  fetchRoadNodes: params => page(data.nodes, params),
  fetchRoadEdges: params => page(data.edges, params),
  fetchAgvs: params => page(data.agvs, params),
  fetchTransportTasks: params => {
    requests.push([params.status, params.page])
    return page(data.tasks.filter(t => t.status === params.status)
      .sort((a, b) => a.code.localeCompare(b.code)), params)
  }
}
const imports = {
  'vue': { ...require('vue'), onMounted() {}, onBeforeUnmount() {} },
  'element-plus': { ElMessage: { error(msg) { throw Error(msg) } } },
  '@/api/logistics': api
}
const component = { exports: {} }
new Function('module', 'require', code)(component, name => imports[name])
const map = component.exports.default.setup({}, { expose() {} })

async function check() {
  await map.load()
  assert.equal(map.tasks.value.length, 9)
  const expected = data.plan.makespan_s
  const actual = map.maxSeconds.value
  assert.equal(Number(actual.toFixed(1)), expected)
  let stops = 0
  for (const r of map.activeRoutes.value) {
    const plan = data.plan.plans.find(p => p.agv_code === r.code)
    const seq = r.tasks.map(t => t.code)
    assert.deepEqual(seq, plan.seq)
    assert.equal(Number(r.totalS.toFixed(1)), plan.elapsed_s)
    assert.equal(r.totalMm, plan.empty_mm + plan.loaded_mm)
    const dwell = r.timeline.filter(e => e.kind === 'dwell')
    assert.equal(dwell.length, seq.length)
    for (const e of dwell) {
      assert.ok(Math.abs(e.t1 - e.t0 - 120) < 1e-6)
      const start = e.t0 + 0.1, end = e.t1 - 0.1
      assert.deepEqual(map.positionAt(r, start), map.px(e.node))
      assert.deepEqual(map.positionAt(r, end), map.px(e.node))
      assert.equal(map.travelledMm(r, start), map.travelledMm(r, end))
      map.elapsed.value = start
      const frame = () => map.frames.value.find(f => f.code === r.code)
      const row = () => map.rows.value.find(item => item.code === r.code)
      assert.equal(row().dwell.remaining, 120)
      assert.ok(!map.trailLegs.value.some(leg => leg.color === r.color && leg.flowOffset != null))
      map.elapsed.value = (e.t0 + e.t1) / 2
      assert.ok(Math.abs(frame().dwell.pct - 50) < 1e-6)
      map.elapsed.value = end
      assert.equal(row().dwell.remaining, 1)
      map.elapsed.value = e.t1
      assert.equal(frame().dwell, null)
      stops++
    }
    console.log(r.code, seq.join(' -> '), r.totalMm + ' mm', r.dwellS + ' s dwell', r.totalS.toFixed(1) + ' s')
  }
  assert.equal(stops, 9)
  console.log('PASS plan =', expected, 's, replay =', actual, 's, stationary intervals =', stops)

  // 手动驱动帧队列，快速暂停再继续时仍然只允许一个回调。
  const queue = new Map()
  let nextId = 0
  global.requestAnimationFrame = cb => { queue.set(++nextId, cb); return nextId }
  global.cancelAnimationFrame = id => queue.delete(id)
  const advance = ts => {
    assert.equal(queue.size, 1)
    const [[id, cb]] = queue
    queue.delete(id)
    cb(ts)
  }
  map.resetAnim()
  map.togglePlay()
  map.togglePlay()
  map.togglePlay()
  advance(0)
  advance(500)
  assert.equal(map.elapsed.value, 1)
  const leg = map.activeRoutes.value[0].timeline.find(e => e.kind === 'move' && e.leg.type === 'loaded')
  map.onScrub((leg.t0 + 1) * 100 / actual)
  assert.equal(queue.size, 0)
  assert.ok(map.trailLegs.value.some(l => l.type === 'loaded' && l.flowOffset < 0))
  map.togglePlay()
  advance(1000)
  advance(1000000)
  assert.equal(queue.size, 0)
  assert.equal(map.playing.value, false)
  assert.ok(map.frames.value.every(f => !f.dwell))
  assert.ok(map.trailLegs.value.every(l => l.flowOffset == null))
  map.resetAnim()
  assert.equal(map.trailLegs.value.length, 0)
  console.log('PASS dwell countdown + ring, loaded flow, pause/resume, seek, end and reset')

  // 手动派发、同优先级、无计划时间、在执行任务和跨接口重复记录。
  const t = { ...data.tasks[0], plan_start: null, priority: 3 }
  data.tasks = [
    { ...t, code: 'A' }, { ...t, code: 'B' }, { ...t, code: 'C', priority: 1 },
    { ...t, code: 'D', plan_start: '2026-12-01T08:30:00' },
    { ...t, code: 'E' }, { ...t, code: 'E', status: 'running' }
  ]
  await map.load()
  assert.deepEqual(map.activeRoutes.value[0].tasks.map(t => t.code), ['E', 'D', 'C', 'A', 'B'])
  assert.equal(map.rows.value.find(row => row.code === t.agv_code).statusLabel, '执行中')
  console.log('PASS running -> scheduled -> manual by priority/code, duplicate removed')

  // 模拟每页最多 200 条，验证两种状态都能读到第 201 条。
  requests.length = 0
  data.tasks = ['assigned', 'running'].flatMap(status =>
    Array.from({ length: 201 }, (_, i) => ({ ...t, status, code: status + i })))
  await map.load()
  assert.equal(map.tasks.value.length, 402)
  assert.deepEqual(requests.sort(), [['assigned', 1], ['assigned', 2], ['running', 1], ['running', 2]])
  console.log('PASS 201 assigned + 201 running, 4 pages, 402 unique tasks')
}
check().catch(e => { console.error(e); process.exitCode = 1 })
"""

if __name__ == "__main__":
    subprocess.run(["node", "-e", CHECK], cwd=ROOT / "frontend", check=True,
                   input=json.dumps(scenario()).encode("utf-8"))
