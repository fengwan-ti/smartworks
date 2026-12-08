# -*- coding: utf-8 -*-
"""排产上位替代：在规则版可行解之上，用 OR-Tools CP-SAT 做有限能力优化。

设计原则（答辩口径）：

1. **规则版仍然是基线**：先跑 `run_schedule(..., solver='rule')`，保证一定有一个
   可执行的方案；CP-SAT 只是在这个方案上做改进，求解失败/超时就回退规则版。
2. **只优化已经建好的工单/工序**：不重复造工单，避免工单号、搬运任务、报工
   关联被破坏；优化的是每道工序的 start/end 和 equipment。
3. **约束与规则版同口径**：工序前后顺序、设备能力、设备不重叠、顺序相关换型、
   下料/检验不占设备；目标是最小化 makespan，拖期作为次级惩罚。
4. **可解释**：输出每个工单/工序的时间、设备、换型分钟，以及求解状态/目标值/
   用时，便于和规则版逐项对比。

CP-SAT 建模要点：
- 每道非 free 工序在合格设备上有一个 0/1 分配变量；
- 同一设备上任意两道工序，用 0/1 顺序变量决定先后，并加换型时间；
- 同一工单相邻工序加 precedence；
- 用规则版结果做 AddHint（warm start），缩短求解时间；
- 时间单位统一为“从 plan.start_at 起算的分钟数”，避免 datetime 进入模型。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Optional

from django.utils import timezone

from apps.core.exceptions import BizError

try:  # OR-Tools 是可选依赖：没装时规则版仍然可用
    from ortools.sat.python import cp_model
except ImportError:  # pragma: no cover - 环境相关
    cp_model = None


@dataclass
class _Op:
    detail_id: int
    wo_id: int
    seq: int
    product_id: int
    duration: int
    is_free: bool
    eligible: list[int]
    old_start: int
    old_equipment: Optional[int]


def _minutes_between(start, end) -> int:
    return max(0, int(round((end - start).total_seconds() / 60)))


def _relative_due(plan, due_date) -> int:
    """把工单交期换算成“从 plan.start_at 起算的分钟”。"""
    due = datetime.combine(due_date, time(23, 59))
    if timezone.is_naive(plan.start_at):
        due = timezone.make_aware(due)
    else:
        due = timezone.make_aware(due, timezone.get_current_timezone())
    return _minutes_between(plan.start_at, due)


def _collect(plan):
    """从规则版方案里取出 CP-SAT 需要的输入。"""
    from . import services

    rows = list(
        plan.details.select_related(
            'operation', 'operation__work_order', 'operation__work_order__product',
            'equipment',
        ).order_by('operation__work_order_id', 'operation__seq')
    )
    if not rows:
        raise BizError(12018, '排产方案没有明细，无法优化')

    ops: list[_Op] = []
    for d in rows:
        op = d.operation
        free = bool(op.is_equipment_free)
        if free:
            eligible = []
        else:
            pool = services._equipment_pool(op.step_type)
            eligible = sorted({c.equipment_id for c in pool if c.equipment_id})
            if not eligible:
                raise BizError(12020, f'{op.work_order.code} 的 {op.step_type} 没有可用设备，无法做 CP-SAT')
        old_start = _minutes_between(plan.start_at, d.plan_start)
        ops.append(_Op(
            detail_id=d.id,
            wo_id=op.work_order_id,
            seq=op.seq,
            product_id=op.work_order.product_id,
            duration=max(1, int(op.duration_minutes or 1)),
            is_free=free,
            eligible=eligible,
            old_start=old_start,
            old_equipment=d.equipment_id,
        ))
    return rows, ops


def _setup_fn(services):
    """换型时间缓存；同一对产品只查一次矩阵。"""
    cache = {}

    def get(from_product_id, to_product_id):
        if not from_product_id or not to_product_id or from_product_id == to_product_id:
            return 0
        key = (from_product_id, to_product_id)
        if key not in cache:
            from apps.masterdata.models import Product

            a = Product.objects.get(pk=from_product_id)
            b = Product.objects.get(pk=to_product_id)
            cache[key] = int(services._changeover_minutes(a, b) or 0)
        return cache[key]

    return get


def solve_plan(plan, *, time_limit: int = 10, changeover_scale: float = 1.0):
    """对一张已经生成的规则版方案做 CP-SAT 优化。

    返回 (ok, info)。ok=False 表示回退规则版，info 里带原因。
    """
    if cp_model is None:
        return False, {'reason': 'ortools_not_installed', 'solver': 'rule-fallback'}

    from . import services

    rows, ops = _collect(plan)
    setup = _setup_fn(services)
    horizon = max(
        60,
        max((o.old_start + o.duration for o in ops), default=0) + 60,
        sum(o.duration for o in ops) + 60,
    )

    model = cp_model.CpModel()
    starts, ends, assigns = {}, {}, {}

    for o in ops:
        starts[o.detail_id] = model.NewIntVar(0, horizon, f's_{o.detail_id}')
        ends[o.detail_id] = model.NewIntVar(0, horizon, f'e_{o.detail_id}')
        model.Add(ends[o.detail_id] == starts[o.detail_id] + o.duration)
        if not o.is_free:
            assigns[o.detail_id] = {
                m: model.NewBoolVar(f'a_{o.detail_id}_{m}') for m in o.eligible
            }
            model.AddExactlyOne(assigns[o.detail_id].values())

    # 同一工单工序前后顺序
    by_wo = {}
    for o in ops:
        by_wo.setdefault(o.wo_id, []).append(o)
    for group in by_wo.values():
        group.sort(key=lambda x: x.seq)
        for prev, cur in zip(group, group[1:]):
            model.Add(ends[prev.detail_id] <= starts[cur.detail_id])

    # 同一设备上的析取约束 + 顺序相关换型
    # 对每一对可能在同一设备上的工序，order=True 表示 i 在 j 前。
    for m in sorted({m for o in ops for m in o.eligible}):
        on_m = [o for o in ops if m in o.eligible]
        for i in range(len(on_m)):
            for j in range(i + 1, len(on_m)):
                a, b = on_m[i], on_m[j]
                order = model.NewBoolVar(f'ord_{a.detail_id}_{b.detail_id}_{m}')
                both = [assigns[a.detail_id][m], assigns[b.detail_id][m]]
                setup_ab = int(round(setup(a.product_id, b.product_id) * changeover_scale))
                setup_ba = int(round(setup(b.product_id, a.product_id) * changeover_scale))
                model.Add(ends[a.detail_id] + setup_ab <= starts[b.detail_id]).OnlyEnforceIf(
                    both + [order])
                model.Add(ends[b.detail_id] + setup_ba <= starts[a.detail_id]).OnlyEnforceIf(
                    both + [order.Not()])

    # makespan + 拖期（分钟）
    makespan = model.NewIntVar(0, horizon, 'makespan')
    for o in ops:
        model.Add(makespan >= ends[o.detail_id])

    tardiness = []
    for wo_id, group in by_wo.items():
        last = max(group, key=lambda x: x.seq)
        due = _relative_due(plan, last_due_date(rows, wo_id))
        late = model.NewIntVar(0, horizon, f'late_{wo_id}')
        model.Add(late >= ends[last.detail_id] - due)
        tardiness.append(late)

    # makespan 优先，拖期作为次级目标，避免为了 1 分钟 makespan 把交期拖坏
    model.Minimize(makespan * 1000 + sum(tardiness))

    # warm start：规则版结果
    for o in ops:
        model.AddHint(starts[o.detail_id], min(o.old_start, horizon))
        if not o.is_free:
            for m, v in assigns[o.detail_id].items():
                model.AddHint(v, 1 if m == o.old_equipment else 0)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(max(1, time_limit))
    solver.parameters.num_search_workers = 8
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return False, {
            'reason': 'no_feasible_solution',
            'status': solver.StatusName(status),
            'solver': 'rule-fallback',
        }

    # 提取结果
    result = {}
    for o in ops:
        m = None
        if not o.is_free:
            for machine, var in assigns[o.detail_id].items():
                if solver.Value(var):
                    m = machine
                    break
        result[o.detail_id] = {
            'start': int(solver.Value(starts[o.detail_id])),
            'end': int(solver.Value(ends[o.detail_id])),
            'equipment_id': m,
        }

    # 按设备排序，计算每道工序实际换型分钟
    by_machine = {}
    for o in ops:
        r = result[o.detail_id]
        if r['equipment_id']:
            by_machine.setdefault(r['equipment_id'], []).append(o)
    changeover = {}
    for m, group in by_machine.items():
        group.sort(key=lambda x: result[x.detail_id]['start'])
        prev = None
        for o in group:
            co = 0 if prev is None else int(round(
                setup(prev.product_id, o.product_id) * changeover_scale))
            changeover[o.detail_id] = co
            prev = o

    info = {
        'solver': 'cpsat',
        'status': solver.StatusName(status),
        'objective': int(solver.ObjectiveValue()),
        'best_bound': int(solver.BestObjectiveBound()),
        'wall_time_s': round(solver.WallTime(), 3),
        'makespan_min': int(solver.Value(makespan)),
    }
    return True, {'result': result, 'changeover': changeover, 'info': info}


def last_due_date(rows, wo_id):
    """从明细里找这个工单的交期（同工单每行相同）。"""
    for d in rows:
        if d.operation.work_order_id == wo_id:
            return d.operation.work_order.due_date
    raise BizError(12018, '工单交期缺失')


def apply_plan(plan, result, changeover, info, *, fallback_reason=None):
    """把 CP-SAT 结果写回方案、工序，并重算 KPI。"""
    from .models import OperationStatus, SchedulePlanDetail, WorkOrder
    from . import services

    rows = list(plan.details.select_related('operation__work_order').all())
    detail_by_id = {d.id: d for d in rows}
    affected_wo = {}

    for detail_id, r in result.items():
        d = detail_by_id[detail_id]
        op = d.operation
        start = plan.start_at + timedelta(minutes=r['start'])
        end = plan.start_at + timedelta(minutes=r['end'])
        op.plan_start = start
        op.plan_end = end
        op.equipment_id = r['equipment_id']
        op.status = OperationStatus.PENDING
        op.remark = f'换型 {changeover.get(detail_id, 0)} 分钟' if changeover.get(detail_id) else ''
        op.save(update_fields=['plan_start', 'plan_end', 'equipment', 'status', 'remark'])
        d.plan_start = start
        d.plan_end = end
        d.equipment_id = r['equipment_id']
        d.changeover_minutes = int(changeover.get(detail_id, 0))
        d.save(update_fields=['plan_start', 'plan_end', 'equipment', 'changeover_minutes'])
        affected_wo.setdefault(op.work_order_id, []).append(op)

    for wo_id, ops in affected_wo.items():
        wo = WorkOrder.objects.get(pk=wo_id)
        wo.plan_start = min(o.plan_start for o in ops)
        wo.plan_end = max(o.plan_end for o in ops)
        wo.save(update_fields=['plan_start', 'plan_end', 'updated_at'])

    # KPI 与规则版同口径
    details = list(plan.details.select_related('operation__work_order', 'equipment').all())
    makespan = max((d.plan_end for d in details), default=plan.start_at) - plan.start_at
    wos = list(WorkOrder.objects.filter(mps=plan.mps))
    on_time = [wo for wo in wos if wo.plan_end and wo.plan_end.date() <= wo.due_date]
    equipment_usage = {}
    for d in details:
        if d.equipment_id:
            equipment_usage[d.equipment_id] = (
                equipment_usage.get(d.equipment_id, 0)
                + int((d.plan_end - d.plan_start).total_seconds() // 60)
                + int(d.changeover_minutes or 0)
            )
    plan.kpi = {
        'work_order_count': len(wos),
        'operation_count': len(details),
        'changeover_count': sum(1 for d in details if d.changeover_minutes),
        'makespan_hours': round(makespan.total_seconds() / 3600, 2),
        'on_time_rate': round(len(on_time) / len(wos) * 100, 1) if wos else 0.0,
        'equipment_used': len(equipment_usage),
        'equipment_load': {
            eq_id: round(mins / max(makespan.total_seconds() / 60, 1) * 100, 1)
            for eq_id, mins in equipment_usage.items()
        },
        'warnings': plan.kpi.get('warnings', []),
        'solver': 'cpsat',
        'solver_info': info,
    }
    if fallback_reason:
        plan.kpi['solver'] = 'rule-fallback'
        plan.kpi['fallback_reason'] = fallback_reason
    plan.strategy = 'cpsat'
    plan.remark = (plan.remark or '') + ' | CP-SAT 优化'
    plan.save(update_fields=['kpi', 'strategy', 'remark'])
    return plan


def validate_plan(plan):
    """检查优化结果是否满足工序顺序、设备不重叠、换型间隔。

    返回 [] 表示通过；否则返回可读的错误列表。答辩/测试用。
    """
    errors = []
    details = list(plan.details.select_related('operation__work_order').all())

    by_wo = {}
    by_eq = {}
    for d in details:
        by_wo.setdefault(d.operation.work_order_id, []).append(d)
        if d.equipment_id:
            by_eq.setdefault(d.equipment_id, []).append(d)

    for wo_id, rows in by_wo.items():
        rows.sort(key=lambda x: x.operation.seq)
        for prev, cur in zip(rows, rows[1:]):
            if prev.plan_end > cur.plan_start:
                errors.append(
                    f'WO {wo_id} seq {prev.operation.seq}->{cur.operation.seq} 工序重叠')

    for eq_id, rows in by_eq.items():
        rows.sort(key=lambda x: x.plan_start)
        for prev, cur in zip(rows, rows[1:]):
            # changeover_minutes 存在“后一道工序”上：表示 prev -> cur 的换型
            need = prev.plan_end + timedelta(minutes=int(cur.changeover_minutes or 0))
            if need > cur.plan_start:
                errors.append(
                    f'设备 {eq_id} 上 {prev.id}->{cur.id} 重叠/换型不足')
    return errors


def optimize_dispatch(work_order_id, *, time_limit: int = 5):
    """派工上位替代：用 CP-SAT 在合格人员之间做负载均衡。

    规则版 `auto_assign_operations` 是“逐工序选当前负载最小的人”，
    对工序顺序敏感、容易把后面的活压给同一个人；这里把整张工单的工序
    一起分配，目标是最小化“最大个人任务数”，同等负载下优先高技能。
    没有 OR-Tools 时返回 None，调用方回退贪心。
    """
    if cp_model is None:
        return None

    from . import services
    from .models import LEVEL_ORDER, OperationStatus, WorkOrder

    try:
        wo = WorkOrder.objects.get(pk=work_order_id)
    except WorkOrder.DoesNotExist as exc:
        raise BizError(12018, f'工单不存在：{work_order_id}') from exc
    ops = list(wo.operations.exclude(status=OperationStatus.COMPLETED).order_by('seq'))
    if not ops:
        raise BizError(12017, '工单没有可派工的工序')

    candidates = {}
    skipped = []
    for op in ops:
        users = list(services.qualified_users_for(op.step_type))
        if not users:
            skipped.append({'seq': op.seq, 'step_type': op.step_type,
                            'reason': '没有合格操作工'})
            continue
        candidates[op.seq] = users
    if not candidates:
        return {'work_order_id': wo.id, 'work_order_code': wo.code,
                'assigned': [], 'skipped': skipped, 'strategy': 'cpsat'}

    user_ids = sorted({u.user_id for users in candidates.values() for u in users})
    model = cp_model.CpModel()
    assign = {}
    for op in ops:
        if op.seq not in candidates:
            continue
        assign[op.seq] = {
            uid: model.NewBoolVar(f'a_{op.seq}_{uid}') for uid in user_ids
            if any(u.user_id == uid for u in candidates[op.seq])
        }
        model.AddExactlyOne(assign[op.seq].values())

    loads = []
    for uid in user_ids:
        load = model.NewIntVar(0, len(ops), f'load_{uid}')
        model.Add(load == sum(assign[seq][uid] for seq in assign if uid in assign[seq]))
        loads.append((uid, load))
    max_load = model.NewIntVar(0, len(ops), 'max_load')
    model.AddMaxEquality(max_load, [v for _, v in loads])

    # 同等最大负载下，优先高技能（等级分越高越好）
    skill_score = []
    for seq, vars_by_user in assign.items():
        for uid, var in vars_by_user.items():
            level = next(u.level for u in candidates[seq] if u.user_id == uid)
            skill_score.append(LEVEL_ORDER.get(level, 0) * var)
    model.Minimize(max_load * 100 - sum(skill_score))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(max(1, time_limit))
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    assigned = []
    for op in ops:
        if op.seq not in assign:
            continue
        uid = next(uid for uid, var in assign[op.seq].items() if solver.Value(var))
        user = next(u.user for u in candidates[op.seq] if u.user_id == uid)
        op.operator_user = user
        op.operator = user.display_name
        if op.status == OperationStatus.PENDING:
            op.status = OperationStatus.DISPATCHED
        op.save(update_fields=['operator_user', 'operator', 'status'])
        assigned.append({'seq': op.seq, 'step_type': op.step_type,
                         'operator_user_id': user.id, 'operator': user.display_name,
                         'level': next(u.level for u in candidates[op.seq]
                                       if u.user_id == uid)})
    return {'work_order_id': wo.id, 'work_order_code': wo.code,
            'assigned': assigned, 'skipped': skipped, 'strategy': 'cpsat'}


def optimize_plan(plan, *, time_limit: int = 10, changeover_scale: float = 1.0):
    """规则版方案 → CP-SAT 优化；失败时保留规则版并标记 fallback。"""
    ok, payload = solve_plan(plan, time_limit=time_limit, changeover_scale=changeover_scale)
    if not ok:
        plan.kpi = dict(plan.kpi or {})
        plan.kpi['solver'] = 'rule-fallback'
        plan.kpi['fallback_reason'] = payload.get('reason', 'unknown')
        plan.kpi['solver_info'] = payload
        plan.save(update_fields=['kpi'])
        return plan
    return apply_plan(
        plan, payload['result'], payload['changeover'], payload['info'],
    )
