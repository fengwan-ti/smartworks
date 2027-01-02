"""AGV 调度算法（任务 1 单机调度 + 任务 2 多机调度）。**纯函数，不碰数据库。**

为什么不写在 services.py 里：
    这两个函数是**算法**，输入是「车 + 任务 + 距离矩阵」，输出是「谁在什么时候走哪条」。
    它们不该知道 Django 模型长什么样 -- 不依赖数据库才能被单元测试直接调，
    也才能在 W6 换成 pulp/ortools 求解器时只替换这一个文件。

和 A 的 `apps/algorithms/scheduling/path/planner.py` 的分工（**不要重复造**）：
    · A 的 plan_route 解决「几何上怎么走最短」，无约束（纯 TSP）
    · 这里解决「带载重 / 电量 / 优先级 / 交期约束时，先干哪条、派给哪台车」
    两者共用同一份距离矩阵（`build_distance_matrix`），所以算出来的里程能对上。
    这里不重新实现 2-opt 的几何优化，只在**任务序列**上做 2-opt。

两个算法的关系：
    任务 1  plan_single_agv   一台车、多条任务 -> 顺序、分批、时间轴（含载重与电量约束）
    任务 2  plan_multi_agv    多台车、多条任务 -> 分配 + 排序（贪心 + 局部搜索）
    任务 2 内部对每台车调用任务 1 的代价函数，保证「分配结果」和「单车执行」口径一致。
"""
from math import inf

# 每完成一条搬运任务的装卸固定耗时（秒）。取 2 分钟：
# 现场 AGV 对接滚筒线、等工位确认，实测都在 1~3 分钟这个量级。
DEFAULT_HANDLING_SECONDS = 120

# 电量安全余量（%）：跑完这一批至少还剩这么多，否则视为不可行。
DEFAULT_BATTERY_RESERVE = 10.0

# 满电续航（毫米）。与 services.AGV_FULL_RANGE_MM 一致：5 km = 5,000,000 mm。
DEFAULT_FULL_RANGE_MM = 5_000_000

# 充电：电量低于阈值时先去充电桩；充一次固定时长（演示值 30 分钟）。
# 为什么用「阈值」而不是「跑不动才充」：现场不会让车跑到 0%，留余量才说得通。
DEFAULT_CHARGE_THRESHOLD = 20.0
DEFAULT_CHARGE_SECONDS = 1800.0


def _d(dist, a, b):
    """查距离。约定不可达为 None（与距离矩阵一致），这里转成 inf 参与比较。"""
    value = dist.get(a, {}).get(b) if isinstance(dist, dict) else None
    if value is None:
        return inf
    return float(value)


def _route_metrics(route, start_node, dist, speed, handling_seconds,
                   begin_at=0.0, windows=None, charge=None):
    """算一条任务序列的里程与时间轴。

    route: [{"code","from","to","weight",...}, ...]
    返回 dict：empty_mm / loaded_mm / elapsed_s / legs / wait_s / late_s /
               charge_events / battery_end

    空驶里程是**逐段**累加的：上一条任务卸完在哪，这一条就从那儿空驶过去。
    所以「任务顺序」直接决定空驶率 -- 这就是任务 1 优化的目标。

    **时间窗（windows）**：{任务 code: {"earliest": 秒, "latest": 秒}}，相对起点。
      早到就等（wait_s），超过 latest 记 late_s。不直接丢弃任务 ——
      丢弃后人看不懂「为什么这条没排上」，迟到至少能看见。
    **充电（charge）**：{"threshold": 20, "seconds": 1800, "node": "CHG",
                        "full_range_mm": 5000000, "start_battery": 80}
      每段跑完按里程扣电；下一段跑完会低于阈值就先去充电桩：
      去桩里程算空驶、充电时间算停等。多车共用一个桩的**排队**在
      plan_multi_agv 的汇总阶段用 _resolve_charge_queue 处理。
    """
    cur = start_node
    empty_mm = 0.0
    loaded_mm = 0.0
    clock = begin_at
    legs = []
    wait_s = late_s = 0.0
    charge_events = []
    battery = None
    full_range = threshold = charge_secs = 0.0
    charger = None
    if charge:
        battery = float(charge.get('start_battery', 100.0))
        full_range = float(charge.get('full_range_mm') or DEFAULT_FULL_RANGE_MM)
        threshold = float(charge.get('threshold', DEFAULT_CHARGE_THRESHOLD))
        charge_secs = float(charge.get('seconds', DEFAULT_CHARGE_SECONDS))
        charger = charge.get('node')

    for task in route:
        win = (windows or {}).get(task['code']) or {}
        earliest = win.get('earliest')
        latest = win.get('latest')
        if earliest is not None and clock < float(earliest):
            wait_s += float(earliest) - clock
            clock = float(earliest)

        empty = _d(dist, cur, task['from'])
        loaded = _d(dist, task['from'], task['to'])
        if empty == inf or loaded == inf:
            return None                      # 不可达：整条序列作废，不返回半条

        # 电量不足 → 先去充电桩：来回都算空驶，充电时间算停等
        if charge and charger:
            need_pct = (empty + loaded) / full_range * 100.0
            if battery - need_pct < threshold:
                to_charger = _d(dist, cur, charger)
                from_charger = _d(dist, charger, task['from'])
                if to_charger == inf or from_charger == inf:
                    return None
                arrive = clock + to_charger / float(speed)
                clock = arrive + charge_secs
                empty_mm += to_charger
                empty = from_charger
                battery = 100.0
                charge_events.append({
                    'before_task': task['code'],
                    'arrive_s': round(arrive - begin_at, 1),
                    'start_s': round(arrive - begin_at, 1),
                    'end_s': round(clock - begin_at, 1),
                    'seconds': charge_secs,
                    'queue_wait_s': 0.0,
                })

        leg_start = clock
        clock += (empty + loaded) / float(speed) + handling_seconds
        empty_mm += empty
        loaded_mm += loaded
        if charge and charger:
            battery = max(0.0, battery - (empty + loaded) / full_range * 100.0)
        if latest is not None and clock - begin_at > float(latest):
            late_s += (clock - begin_at) - float(latest)
        legs.append({
            'task_code': task['code'],
            'from': task['from'],
            'to': task['to'],
            'empty_mm': int(empty),
            'loaded_mm': int(loaded),
            'start_s': round(leg_start - begin_at, 1),
            'end_s': round(clock - begin_at, 1),
        })
        cur = task['to']

    return {
        'empty_mm': int(empty_mm),
        'loaded_mm': int(loaded_mm),
        'elapsed_s': round(clock - begin_at, 1),
        'legs': legs,
        'wait_s': round(wait_s, 1),
        'late_s': round(late_s, 1),
        'charge_events': charge_events,
        'battery_end': round(battery, 1) if battery is not None else None,
    }


def _seq_2opt(route, start_node, dist, speed, handling_seconds,
              windows=None, charge=None):
    """在**任务序列**上做 2-opt：反转一段，总时间变短就接受。

    注意不是几何 2-opt（那是 A 的活）：这里反转的是「先干哪几条任务」，
    代价函数包含空驶里程 + 载货里程 + 固定装卸时间。
    """
    if len(route) < 2:
        return route, False

    def cost(seq):
        metrics = _route_metrics(seq, start_node, dist, speed, handling_seconds,
                                 windows=windows, charge=charge)
        return inf if metrics is None else metrics['elapsed_s']

    best = cost(route)
    improved = False
    for _ in range(30):                      # 迭代上限，防止长序列卡死
        changed = False
        for i in range(len(route) - 1):
            for j in range(i + 1, len(route)):
                cand = route[:i] + route[i:j + 1][::-1] + route[j + 1:]
                value = cost(cand)
                if value < best - 1e-6:
                    route, best, changed, improved = cand, value, True, True
        if not changed:
            break
    return route, improved


def _split_by_capacity(tasks, capacity_kg):
    """按载重把任务分批（首次适应，保持优先级顺序）。

    没有载重信息的任务（weight=0）不参与装箱，全部进第一批 --
    强行给缺数据的任务编个重量，比不分批更糟。
    """
    batches, current, used = [], [], 0.0
    for task in tasks:
        weight = float(task.get('weight') or 0)
        if weight <= 0:
            # 没填重量的任务不占载重，跟着当前批走 -- 不当成一批，
            # 否则「4 条任务都不填重量」会变成 4 批、4 次往返。
            current.append(task)
            continue
        if used + weight > capacity_kg and current:
            batches.append(current)
            current, used = [], 0.0
        current.append(task)
        used += weight
    if current:
        batches.append(current)
    return batches


def plan_single_agv(*, start_node, tasks, dist, speed, capacity_kg=500,
                    battery=100.0, handling_seconds=DEFAULT_HANDLING_SECONDS,
                    full_range_mm=DEFAULT_FULL_RANGE_MM,
                    battery_reserve=DEFAULT_BATTERY_RESERVE):
    """**任务 1：单机调度。** 一台车怎么把这一堆任务干完。

    约束（三个，缺一个算法就会给出「看起来更优、现场干不了」的方案）：
        1. 载重：一批任务总重 <= capacity_kg（超了要分两趟回仓）
        2. 电量：本批里程的耗电 + 安全余量 <= 当前电量，否则标记需要充电
        3. 优先级：优先级高的批次排在前面（批次之间不因为几何近而颠倒）

    返回：
        {
          batches: [ {seq:[task...], empty_mm, loaded_mm, elapsed_s, legs, need_charge} ],
          total_empty_mm, total_loaded_mm, total_elapsed_s, empty_ratio,
          feasible, warnings: [...]
        }
    """
    if not tasks:
        return {
            'batches': [], 'total_empty_mm': 0, 'total_loaded_mm': 0,
            'total_elapsed_s': 0.0, 'empty_ratio': 0.0,
            'feasible': True, 'warnings': [],
        }

    ordered = sorted(tasks, key=lambda t: (t.get('priority', 3), t['code']))
    batches = _split_by_capacity(ordered, capacity_kg)

    warnings = []
    out = []
    clock = 0.0
    remain_battery = float(battery)
    total_empty = 0
    total_loaded = 0

    for batch in batches:
        # 批内先用最近邻构造（从当前节点出发），再 2-opt 改良
        remaining = batch[:]
        seq = []
        cur = start_node
        while remaining:
            nxt = min(remaining, key=lambda t: _d(dist, cur, t['from']))
            seq.append(nxt)
            remaining.remove(nxt)
            cur = nxt['to']
        seq, _ = _seq_2opt(seq, start_node, dist, speed, handling_seconds)

        metrics = _route_metrics(seq, start_node, dist, speed, handling_seconds,
                                 begin_at=clock)
        if metrics is None:
            warnings.append('批次内存在不可达的任务，该批已跳过')
            continue

        cost_pct = (metrics['empty_mm'] + metrics['loaded_mm']) / full_range_mm * 100
        need_charge = remain_battery - cost_pct < battery_reserve
        if need_charge:
            warnings.append(
                f'第 {len(out) + 1} 批完成后电量将低于 {battery_reserve}%，'
                f'建议先充电（本批耗电 {cost_pct:.2f}%）'
            )
        else:
            remain_battery -= cost_pct

        clock += metrics['elapsed_s']
        total_empty += metrics['empty_mm']
        total_loaded += metrics['loaded_mm']
        out.append({
            'seq': [t['code'] for t in seq],
            'tasks': seq,
            'empty_mm': metrics['empty_mm'],
            'loaded_mm': metrics['loaded_mm'],
            'elapsed_s': metrics['elapsed_s'],
            'legs': metrics['legs'],
            'need_charge': need_charge,
            'battery_cost_pct': round(cost_pct, 2),
        })

    total = total_empty + total_loaded
    return {
        'batches': out,
        'total_empty_mm': total_empty,
        'total_loaded_mm': total_loaded,
        'total_elapsed_s': round(clock, 1),
        'empty_ratio': round(total_empty / total, 3) if total else 0.0,
        'feasible': all(not b['need_charge'] for b in out),
        'warnings': warnings,
    }


def _best_insertion(route, task, start_node, dist, speed, handling_seconds,
                    windows=None, charge=None):
    """把一条任务插到现有序列的哪个位置最省时间。返回 (index, cost)。

    为什么不只往队尾追加：空驶里程取决于「上一条卸在哪」，
    插在中间经常能把空驶吃掉一大截（顺路捎一单）。
    """
    best_index, best_key = len(route), (inf, inf)
    for index in range(len(route) + 1):
        cand = route[:index] + [task] + route[index:]
        metrics = _route_metrics(cand, start_node, dist, speed, handling_seconds,
                                 windows=windows, charge=charge)
        if metrics is None:
            continue
        key = (metrics.get('late_s', 0.0), metrics['elapsed_s'])
        if key < best_key:
            best_index, best_key = index, key
    return best_index, best_key[1]


def plan_multi_agv(*, agvs, tasks, dist,
                   handling_seconds=DEFAULT_HANDLING_SECONDS,
                   max_iterations=100,
                   battery_reserve=DEFAULT_BATTERY_RESERVE,
                   full_range_mm=DEFAULT_FULL_RANGE_MM,
                   solver='greedy', time_limit=5,
                   windows=None, charge=None):
    """**任务 2：多机调度。** 多台车、多条任务 -> 谁干哪些、按什么顺序。

    两段式（这是本项目的算法骨架，答辩就讲这个）：
        1. 贪心构造：任务按（优先级, 编号）排序，逐条**插到"完成时间增量最小"的那台车**上。
           为什么不用「就近派车」：就近派车只看单条任务，会让近的车越干越多、
           远的车一直闲着，最终 makespan 反而更长 -- 这是 SPT 规则的经典缺陷。
        2. 局部搜索：反复尝试把一条任务搬到另一台车（含"搬进去插在哪个位置"），
           若 (makespan, 总空驶) 字典序变小就接受，直到不再改进或到迭代上限。

    agvs: [{"code","node","speed","capacity_kg","battery"}, ...]
    tasks: [{"code","from","to","priority","weight"}, ...]

    返回：
        {
          plans: [{agv_code, seq, legs, empty_mm, loaded_mm, elapsed_s, ...}],
          makespan_s, total_empty_mm, total_loaded_mm, empty_ratio,
          algorithm: "greedy_insertion+relocate",
          baseline: {...}   # 就近派车基线，用于证明算法有效
          improvement: {...}
        }
    """
    if not tasks or not agvs:
        return {
            'plans': [], 'makespan_s': 0.0, 'total_empty_mm': 0,
            'total_loaded_mm': 0, 'empty_ratio': 0.0,
            'algorithm': 'greedy_insertion+relocate',
            'baseline': None, 'improvement': None, 'unassigned': [],
        }

    ordered = sorted(tasks, key=lambda t: (t.get('priority', 3), t['code']))
    routes = {agv['code']: [] for agv in agvs}
    by_code = {agv['code']: agv for agv in agvs}

    def charge_of(agv):
        if not charge:
            return None
        return dict(charge, start_battery=float(agv.get('battery') or 100.0))

    def metrics_of(agv_code):
        agv = by_code[agv_code]
        return _route_metrics(routes[agv_code], agv['node'], dist,
                              agv['speed'], handling_seconds,
                              windows=windows, charge=charge_of(agv))

    # ---------- 1. 贪心插入 ----------
    unassigned = []
    for task in ordered:
        best = None
        for agv in agvs:
            code = agv['code']
            index, _ = _best_insertion(routes[code], task, agv['node'], dist,
                                       agv['speed'], handling_seconds,
                                       windows=windows, charge=charge_of(agv))
            cand = routes[code][:index] + [task] + routes[code][index:]
            metrics = _route_metrics(cand, agv['node'], dist, agv['speed'],
                                     handling_seconds,
                                     windows=windows, charge=charge_of(agv))
            if metrics is None:
                continue
            # 载重与电量约束：违反就不许放（宁可放不下，也不给一个现场干不了的方案）
            #
            # 载重按**单趟**判定：一条任务就是一趟，货装不上车才是"派不出去"。
            # 2026-11-15 用 16 条 legs 演示时踩到的坑：原来写的是整条路线重量求和，
            # 那是"所有货同时装在车上"的算法 —— 4 条 600 kg 累成 2400 kg，
            # 连 1000 kg 的 AGV-02 都一条接不了，而现场实际是跑 4 趟。
            # 分批（同一趟捎几单）由 _split_by_capacity 负责，这里不重复做。
            capacity = float(agv.get('capacity_kg') or 500)
            if any(float(t.get('weight') or 0) > capacity for t in cand):
                continue
            cost_pct = (metrics['empty_mm'] + metrics['loaded_mm']) / full_range_mm * 100
            if float(agv.get('battery') or 100) - cost_pct < battery_reserve:
                continue
            key = (metrics.get('late_s', 0.0), metrics['elapsed_s'], code)
            if best is None or key < best[0]:
                best = (key, code, index)
        if best is None:
            unassigned.append(task['code'])
            continue
        _, code, index = best
        routes[code] = routes[code][:index] + [task] + routes[code][index:]

    # ---------- 2. 局部搜索：搬一条任务换车 ----------
    def objective():
        rows = []
        for agv in agvs:
            m = metrics_of(agv['code'])
            if m is None:
                return (inf, inf)
            rows.append(m)
        makespan = max((m['elapsed_s'] for m in rows), default=0)
        empty = sum(m['empty_mm'] for m in rows)
        late = sum(m.get('late_s', 0.0) for m in rows)
        return (round(late, 1), round(makespan, 3), empty)

    best_obj = objective()
    improved = False
    for _ in range(max_iterations):
        moved = False
        for src in agvs:
            for dst in agvs:
                if src['code'] == dst['code']:
                    continue
                for task in list(routes[src['code']]):
                    trial_src = [t for t in routes[src['code']] if t['code'] != task['code']]
                    index, _ = _best_insertion(routes[dst['code']], task,
                                               dst['node'], dist, dst['speed'],
                                               handling_seconds,
                                               windows=windows,
                                               charge=charge_of(dst))
                    trial_dst = (routes[dst['code']][:index] + [task]
                                 + routes[dst['code']][index:])
                    # 约束复核（搬过去可能超载/超电量）；载重口径同上：单趟判定
                    capacity = float(dst.get('capacity_kg') or 500)
                    if any(float(t.get('weight') or 0) > capacity for t in trial_dst):
                        continue
                    m_dst = _route_metrics(trial_dst, dst['node'], dist,
                                           dst['speed'], handling_seconds,
                                           windows=windows,
                                           charge=charge_of(dst))
                    if m_dst is None:
                        continue
                    cost_pct = ((m_dst['empty_mm'] + m_dst['loaded_mm'])
                                / full_range_mm * 100)
                    if float(dst.get('battery') or 100) - cost_pct < battery_reserve:
                        continue

                    orig_src = list(routes[src['code']])
                    orig_dst = list(routes[dst['code']])
                    routes[src['code']] = trial_src
                    routes[dst['code']] = trial_dst
                    obj = objective()
                    if obj < best_obj:
                        best_obj, moved, improved = obj, True, True
                        break
                    # 不改进就**原样回滚**（不能用"删掉再加回"来凑，顺序会变）
                    routes[src['code']] = orig_src
                    routes[dst['code']] = orig_dst
                if moved:
                    break
            if moved:
                break
        if not moved:
            break

    # ---------- 3. 汇总 + 基线对比 ----------
    plans = []
    total_empty = total_loaded = 0
    makespan = 0.0
    for agv in agvs:
        code = agv['code']
        metrics = _route_metrics(routes[code], agv['node'], dist, agv['speed'],
                                 handling_seconds,
                                 windows=windows, charge=charge_of(agv))
        if metrics is None:
            metrics = {'empty_mm': 0, 'loaded_mm': 0, 'elapsed_s': 0.0, 'legs': [],
                       'wait_s': 0.0, 'late_s': 0.0, 'charge_events': [],
                       'battery_end': None}
        total_empty += metrics['empty_mm']
        total_loaded += metrics['loaded_mm']
        makespan = max(makespan, metrics['elapsed_s'])
        plans.append({
            'agv_code': code,
            'agv_name': agv.get('name', code),
            'start_node': agv['node'],
            'seq': [t['code'] for t in routes[code]],
            'legs': metrics['legs'],
            'empty_mm': metrics['empty_mm'],
            'loaded_mm': metrics['loaded_mm'],
            'elapsed_s': metrics['elapsed_s'],
            'wait_s': metrics.get('wait_s', 0.0),
            'late_s': metrics.get('late_s', 0.0),
            'charge_events': metrics.get('charge_events', []),
            'battery_end': metrics.get('battery_end'),
            'task_count': len(routes[code]),
        })

    # 充电桩排队：多台车按到达先后占用同一个桩，后到的等待时间计入该车工期
    queue_wait = _resolve_charge_queue(plans) if charge else 0.0
    if queue_wait:
        makespan = max((p['elapsed_s'] for p in plans), default=0.0)

    baseline = _baseline_nearest(agvs=agvs, tasks=ordered, dist=dist,
                                 handling_seconds=handling_seconds)
    total = total_empty + total_loaded
    result = {
        'plans': plans,
        'makespan_s': round(makespan, 1),
        'total_empty_mm': total_empty,
        'total_loaded_mm': total_loaded,
        'empty_ratio': round(total_empty / total, 3) if total else 0.0,
        'algorithm': 'greedy_insertion+relocate',
        'improved_by_search': improved,
        'baseline': baseline,
        'improvement': {
            'makespan_ratio': _ratio(baseline['makespan_s'], makespan),
            'empty_ratio_delta': round(baseline['empty_ratio']
                                       - (total_empty / total if total else 0), 3),
        } if baseline else None,
        'unassigned': unassigned,
        'time_windows': bool(windows),
        'charging': None if not charge else {
            'threshold': float(charge.get('threshold', DEFAULT_CHARGE_THRESHOLD)),
            'seconds': float(charge.get('seconds', DEFAULT_CHARGE_SECONDS)),
            'node': charge.get('node'),
            'charger_queue_wait_s': queue_wait,
        },
    }

    # 上位替代：CP-SAT 分配 + 2-opt；只在比贪心更好时采用，避免退化
    # 带了时间窗或充电排队时不走 CP-SAT（它的模型还没建这两项约束，
    # 硬用会给出违反时间窗的方案 —— 宁可只用支持它们的贪心+局部搜索）
    if solver == 'cpsat' and not windows and not charge:
        from .agv_optimization import optimize_assignment
        alt = optimize_assignment(
            agvs=agvs, tasks=ordered, dist=dist,
            handling_seconds=handling_seconds,
            battery_reserve=battery_reserve, full_range_mm=full_range_mm,
            time_limit=time_limit,
        )
        if alt is not None:
            old_key = (result['makespan_s'], result['total_empty_mm'])
            new_key = (alt['makespan_s'], alt['total_empty_mm'])
            if new_key < old_key:
                alt['greedy_reference'] = {
                    'makespan_s': result['makespan_s'],
                    'total_empty_mm': result['total_empty_mm'],
                    'algorithm': result['algorithm'],
                }
                return alt
    return result


def _resolve_charge_queue(plans):
    """单个充电桩排队：按到达时间先后占用；后到者等待，等待计入该车工期。

    为什么单独处理：充电桩是**共享资源**，一条路线的代价没法知道自己会不会被堵。
    先各自按「桩空着」算好到达时刻，再统一排一遍队 —— 顺序确定、结果可复现。
    """
    events = []
    for plan in plans:
        for ev in plan.get('charge_events', []):
            events.append((ev['arrive_s'], plan, ev))
    events.sort(key=lambda x: (x[0], x[1]['agv_code']))
    free_at = 0.0
    total_wait = 0.0
    for arrive, plan, ev in events:
        start = max(arrive, free_at)
        wait = start - arrive
        ev['queue_wait_s'] = round(wait, 1)
        ev['start_s'] = round(start, 1)
        ev['end_s'] = round(start + ev['seconds'], 1)
        free_at = start + ev['seconds']
        if wait > 0:
            plan['elapsed_s'] = round(plan['elapsed_s'] + wait, 1)
            plan['queue_wait_s'] = round(plan.get('queue_wait_s', 0.0) + wait, 1)
            total_wait += wait
    return round(total_wait, 1)


def _ratio(before, after):
    """(旧 - 新) / 旧，保留三位。旧值为 0 时返回 0，避免除零。"""
    if not before:
        return 0.0
    return round((before - after) / before, 3)


def _baseline_nearest(*, agvs, tasks, dist, handling_seconds):
    """基线：**就近派车**（W3 的 assign_agv 规则，也是大多数教材的第一版）。

    每条任务派给「当前空驶距离最近」的车，不看这台车手上已经有多少活。
    用它当基线是为了证明任务 2 的算法真的有用 -- 没有基线，
    "makespan 短了 20%" 这个结论就没有参照物。
    """
    routes = {agv['code']: [] for agv in agvs}
    by_code = {agv['code']: agv for agv in agvs}
    position = {agv['code']: agv['node'] for agv in agvs}

    for task in tasks:
        best = None
        for agv in agvs:
            code = agv['code']
            empty = _d(dist, position[code], task['from'])
            if empty == inf:
                continue
            key = (empty, code)
            if best is None or key < best[0]:
                best = (key, code)
        if best is None:
            continue
        _, code = best
        routes[code].append(task)
        position[code] = task['to']

    rows, total_empty, total_loaded, makespan = [], 0, 0, 0.0
    for agv in agvs:
        m = _route_metrics(routes[agv['code']], agv['node'], dist,
                           agv['speed'], handling_seconds)
        if m is None:
            continue
        rows.append({'agv_code': agv['code'], 'seq': [t['code'] for t in routes[agv['code']]],
                     'elapsed_s': m['elapsed_s'], 'empty_mm': m['empty_mm']})
        total_empty += m['empty_mm']
        total_loaded += m['loaded_mm']
        makespan = max(makespan, m['elapsed_s'])

    total = total_empty + total_loaded
    return {
        'plans': rows,
        'makespan_s': round(makespan, 1),
        'total_empty_mm': total_empty,
        'total_loaded_mm': total_loaded,
        'empty_ratio': round(total_empty / total, 3) if total else 0.0,
        'algorithm': 'nearest_agv',
    }
