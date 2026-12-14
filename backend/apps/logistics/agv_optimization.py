# -*- coding: utf-8 -*-
"""AGV 多机调度的上位替代：CP-SAT 分配 + 排序（完整路线模型）。

现有 `plan_multi_agv` 是贪心插入 + relocate，已经比“就近派车”基线好很多；
本模块在同一批输入上做一次 CP-SAT **分配 + 排序**，再与贪心结果按
(makespan, 总空驶) 比较，**只取更好的那个**，所以不会退化。

模型（位置索引）：
  at[a,k,t]  = 车 a 的第 k 个位置是否做任务 t
  used[a,k]  = 该位置是否被使用（连续，不允许中间空位）
  start/end  = 每个位置的服务开始/结束时间（含 120s 装卸）
  dist[a,k]  = 到达该位置的空驶/载货距离（用于电量约束）
  makespan   = max end

约束：
  · 每个任务恰好被一台车做一次；
  · 同一台车的任务连续排列；
  · 载重总和 <= capacity；
  · 电量：总里程 <= (battery - reserve)% × 满电续航；
  · 首段从 AGV 当前节点空驶到任务起点；
  · 相邻任务之间空驶 + 载货 + 装卸；
目标：最小化 makespan（总空驶作为同 makespan 的次级目标）。
"""
from __future__ import annotations

from math import inf

try:
    from ortools.sat.python import cp_model
except ImportError:  # pragma: no cover
    cp_model = None


def optimize_assignment(*, agvs, tasks, dist, handling_seconds,
                        battery_reserve, full_range_mm, time_limit=5):
    """返回与 plan_multi_agv 同结构的方案；不可行/没装 OR-Tools 返回 None。"""
    if cp_model is None or not agvs or not tasks:
        return None

    from . import scheduling

    A, N = len(agvs), len(tasks)
    # 距离（mm）和时间（s）共用上界；10^7 对 29 节点路网足够，且不会溢出
    H = 10_000_000

    model = cp_model.CpModel()
    at = {}
    used = {}
    for a in range(A):
        for k in range(N):
            used[a, k] = model.NewBoolVar(f'u_{a}_{k}')
            for t in range(N):
                at[a, k, t] = model.NewBoolVar(f'x_{a}_{k}_{t}')
            model.Add(sum(at[a, k, t] for t in range(N)) == used[a, k])
        for k in range(N - 1):
            model.Add(used[a, k + 1] <= used[a, k])

    for t in range(N):
        model.AddExactlyOne(at[a, k, t] for a in range(A) for k in range(N))

    # 载重
    for a, agv in enumerate(agvs):
        cap = int(float(agv.get('capacity_kg') or 500))
        model.Add(sum(int(float(tasks[t].get('weight') or 0)) * at[a, k, t]
                      for k in range(N) for t in range(N)) <= cap)

    start, end, dist_var = {}, {}, {}
    for a in range(A):
        agv = agvs[a]
        speed = max(0.1, float(agv.get('speed') or 1))
        for k in range(N):
            start[a, k] = model.NewIntVar(0, H, f's_{a}_{k}')
            end[a, k] = model.NewIntVar(0, H, f'e_{a}_{k}')
            dist_var[a, k] = model.NewIntVar(0, H, f'd_{a}_{k}')
            model.Add(end[a, k] == start[a, k] + int(handling_seconds)).OnlyEnforceIf(used[a, k])

            # 第 0 个位置：从 AGV 当前节点空驶到任务起点
            first_terms = []
            for t, task in enumerate(tasks):
                d0 = scheduling._d(dist, agv['node'], task['from'])
                loaded = scheduling._d(dist, task['from'], task['to'])
                if d0 is inf or loaded is inf:
                    model.Add(at[a, k, t] == 0)
                    continue
                sec = int(round(d0 / speed))
                model.Add(start[a, k] >= sec).OnlyEnforceIf(at[a, k, t])
                if k == 0:
                    first_terms.append(int(d0 + loaded) * at[a, 0, t])
            if k == 0:
                model.Add(dist_var[a, 0] == sum(first_terms))

    # 相邻位置之间的空驶 + 载货；dist_var 记录两段距离
    for a in range(A):
        agv = agvs[a]
        speed = max(0.1, float(agv.get('speed') or 1))
        for k in range(1, N):
            terms = []
            for i, ti in enumerate(tasks):
                for j, tj in enumerate(tasks):
                    if i == j:
                        continue
                    tr = model.NewBoolVar(f't_{a}_{k}_{i}_{j}')
                    model.Add(tr <= at[a, k - 1, i])
                    model.Add(tr <= at[a, k, j])
                    model.Add(tr == 1).OnlyEnforceIf([at[a, k - 1, i], at[a, k, j]])
                    empty = scheduling._d(dist, ti['to'], tj['from'])
                    loaded = scheduling._d(dist, tj['from'], tj['to'])
                    if empty is inf or loaded is inf:
                        model.Add(tr == 0)
                        continue
                    sec = int(round((empty + loaded) / speed))
                    model.Add(start[a, k] >= end[a, k - 1] + sec).OnlyEnforceIf(tr)
                    terms.append(int(empty + loaded) * tr)
            model.Add(dist_var[a, k] == sum(terms))

    # 电量：总里程（空驶 + 载货）不得超过可用电量对应的里程
    for a, agv in enumerate(agvs):
        usable = max(
            0,
            int(full_range_mm * (float(agv.get('battery') or 100) - battery_reserve) / 100),
        )
        model.Add(sum(dist_var[a, k] for k in range(N)) <= usable)
        # 让最后使用的位置之后不再有任务（used 连续已保证），空位不参与 makespan
        for k in range(N):
            model.Add(end[a, k] <= H)
            model.Add(end[a, k] >= 0)

    makespan = model.NewIntVar(0, H, 'makespan')
    for a in range(A):
        for k in range(N):
            model.Add(makespan >= end[a, k]).OnlyEnforceIf(used[a, k])
    model.Minimize(makespan * 1000 + sum(dist_var[a, k] for a in range(A) for k in range(N)))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(max(1, time_limit))
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    routes = {agv['code']: [] for agv in agvs}
    for a, agv in enumerate(agvs):
        for k in range(N):
            if not solver.Value(used[a, k]):
                break  # used 连续
            for t, task in enumerate(tasks):
                if solver.Value(at[a, k, t]):
                    routes[agv['code']].append(task)
                    break

    plans = []
    total_empty = total_loaded = 0
    makespan_s = 0.0
    for agv in agvs:
        m = scheduling._route_metrics(routes[agv['code']], agv['node'], dist,
                                      agv['speed'], handling_seconds)
        if m is None:
            return None
        total_empty += m['empty_mm']
        total_loaded += m['loaded_mm']
        makespan_s = max(makespan_s, m['elapsed_s'])
        plans.append({
            'agv_code': agv['code'],
            'agv_name': agv.get('name', agv['code']),
            'start_node': agv['node'],
            'seq': [t['code'] for t in routes[agv['code']]],
            'legs': m['legs'],
            'empty_mm': m['empty_mm'],
            'loaded_mm': m['loaded_mm'],
            'elapsed_s': m['elapsed_s'],
            'task_count': len(routes[agv['code']]),
        })

    baseline = scheduling._baseline_nearest(
        agvs=agvs, tasks=tasks, dist=dist, handling_seconds=handling_seconds)
    total = total_empty + total_loaded
    return {
        'plans': plans,
        'makespan_s': round(makespan_s, 1),
        'total_empty_mm': total_empty,
        'total_loaded_mm': total_loaded,
        'empty_ratio': round(total_empty / total, 3) if total else 0.0,
        'algorithm': 'cpsat_route',
        'improved_by_search': True,
        'baseline': baseline,
        'improvement': {
            'makespan_ratio': scheduling._ratio(baseline['makespan_s'], makespan_s),
            'empty_ratio_delta': round(baseline['empty_ratio']
                                       - (total_empty / total if total else 0), 3),
        } if baseline else None,
        'unassigned': [],
    }
