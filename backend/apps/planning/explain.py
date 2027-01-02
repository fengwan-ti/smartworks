# -*- coding: utf-8 -*-
"""逐道工序选择说明（排产结果的「为什么排在这台设备上」）。

为什么单独一个模块：
  CP-SAT 只给「解」，不给「理由」。做完排产后老师说「解释一下为什么把这道工序
  排到这台设备」，光有一个甘特图答不了。这里在**不改动求解器**的前提下，
  从最终方案反推每道工序的可解释证据：
    · 用了哪台设备、它属于哪道工序的候选集
    · 候选集里其他设备是谁、当前负载多少、已排几道
    · 换型花了多少分钟、从哪个产品换过来
    · 计划时段
  不是「解释 CP-SAT 的证明」，而是「这次选择的可核对依据」——写进文档也要这么说。
"""
from __future__ import annotations


def _equipment_capabilities(step_type):
    """该工序能力的候选设备（按产能从高到低，去重）。"""
    from apps.equipment.models import EquipmentCapability, EquipmentStatus

    caps = (EquipmentCapability.objects
            .select_related('equipment')
            .filter(step_type=step_type, is_active=True,
                    equipment__is_active=True,
                    equipment__status__in=[EquipmentStatus.NORMAL, EquipmentStatus.WEARING])
            .order_by('-capacity_per_hour'))
    out, seen = [], set()
    for c in caps:
        if not c.equipment or c.equipment_id in seen:
            continue
        seen.add(c.equipment_id)
        out.append({
            'equipment_id': c.equipment_id,
            'code': c.equipment.code,
            'name': c.equipment.name,
            'capacity_per_hour': float(c.capacity_per_hour or 0),
        })
    return out


def explain_plan(plan):
    """返回排产方案每道工序的选择说明。[{...}, ...]，按计划开始时间排序。"""
    from . import services

    details = list(
        plan.details.select_related(
            'operation__work_order__product', 'operation__work_order',
            'operation__template', 'equipment',
        ).order_by('plan_start', 'id')
    )
    if not details:
        return []

    kpi = plan.kpi or {}
    solver = kpi.get('solver') or ('cpsat' if getattr(plan, 'strategy', '') == 'cpsat' else 'rule')
    solver_label = {'cpsat': 'CP-SAT 优化', 'rule-fallback': '规则版（CP-SAT 回退）',
                    'rule': '规则版排产'}.get(solver, solver)

    # 每台设备在本方案里的已排工序数与负载
    per_eq = {}
    for d in details:
        if d.equipment_id:
            per_eq.setdefault(d.equipment_id, []).append(d)
    makespan_min = 1.0
    if plan.start_at:
        makespan_min = max(
            (d.plan_end - plan.start_at).total_seconds() / 60.0 for d in details) or 1.0
    eq_load = {}
    for eq_id, rows in per_eq.items():
        mins = sum(
            (d.plan_end - d.plan_start).total_seconds() / 60.0
            + int(d.changeover_minutes or 0) for d in rows)
        eq_load[eq_id] = {
            'count': len(rows),
            'load_pct': round(mins / makespan_min * 100, 1),
        }

    # 同设备上按时间的前一道工序（换型的来源）
    prev_of = {}
    for eq_id, rows in per_eq.items():
        rows.sort(key=lambda x: x.plan_start)
        for prev, cur in zip(rows, rows[1:]):
            prev_of[cur.id] = prev

    out = []
    for d in details:
        op = d.operation
        free = bool(getattr(op, 'is_equipment_free', False))
        chosen_id = d.equipment_id
        chosen = d.equipment
        candidates = [] if free else _equipment_capabilities(op.step_type)
        for c in candidates:
            load = eq_load.get(c['equipment_id'], {})
            c['scheduled_count'] = load.get('count', 0)
            c['load_pct'] = load.get('load_pct', 0.0)
            c['chosen'] = c['equipment_id'] == chosen_id

        prev = prev_of.get(d.id)
        prev_code = prev.operation.work_order.code if prev else ''
        prev_product = prev.operation.work_order.product.name if prev else ''
        prev_step = (prev.operation.template.name if prev.operation.template
                     else prev.operation.step_type) if prev else ''

        notes = []
        alt = [c for c in candidates if not c['chosen']]
        if free:
            reason = '该工序不占用设备（人工/外协），不参与设备选择'
        elif not candidates:
            reason = f'未找到符合「{op.step_type}」工序能力的可用设备'
            notes.append('能力矩阵为空或不含该工序类型')
        elif len(candidates) == 1:
            reason = f'唯一具备「{op.step_type}」工序能力的可用设备'
        else:
            reason = (f'{solver_label} 在 {len(candidates)} 台候选设备中选择了 '
                      f'{chosen.code if chosen else "（空）"}')
            alt_txt = '、'.join(
                f"{c['code']}（已排 {c['scheduled_count']} 道，负载 {c['load_pct']}%）"
                for c in alt[:4])
            if alt_txt:
                notes.append('其他候选：' + alt_txt)
            if len(alt) > 4:
                notes.append(f'另有 {len(alt) - 4} 台候选未列出')
            if chosen and any(c['equipment_id'] == chosen_id and
                               c['capacity_per_hour'] >= max(
                                   (x['capacity_per_hour'] for x in candidates),
                                   default=0) for c in candidates):
                notes.append('所选设备是该工序产能最高的候选设备')

        if d.changeover_minutes:
            notes.append(
                f"换型 {int(d.changeover_minutes)} 分钟（前一道：{prev_code} "
                f"{prev_step}，产品 {prev_product or '—'}）")
        elif prev:
            notes.append(f'同设备前一道：{prev_code} {prev_step}（无需换型）')

        out.append({
            'detail_id': d.id,
            'work_order': op.work_order.code,
            'product': op.work_order.product.code,
            'product_name': op.work_order.product.name,
            'seq': op.seq,
            'step_type': op.step_type,
            'step_label': op.template.name if op.template else op.step_type,
            'is_equipment_free': free,
            'equipment_id': chosen_id,
            'equipment_code': chosen.code if chosen else '',
            'equipment_name': chosen.name if chosen else '',
            'candidates': candidates,
            'candidate_count': len(candidates),
            'changeover_minutes': int(d.changeover_minutes or 0),
            'prev_work_order': prev_code,
            'prev_product': prev_product,
            'prev_step': prev_step,
            'start': d.plan_start.isoformat() if d.plan_start else '',
            'end': d.plan_end.isoformat() if d.plan_end else '',
            'load_pct': eq_load.get(chosen_id, {}).get('load_pct', 0.0) if chosen_id else 0.0,
            'scheduled_count': eq_load.get(chosen_id, {}).get('count', 0) if chosen_id else 0,
            'reason': reason,
            'notes': notes,
        })
    return out
