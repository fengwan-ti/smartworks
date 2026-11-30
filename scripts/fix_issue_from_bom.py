# -*- coding: utf-8 -*-
"""把「按工单领料」从骨架补成真实现：BOM 展开 + 批次分配 + 追溯。

背景：
  C 写这个函数时 B 的 process 应用还没交付，所以只做了骨架
  （docstring 原文：BOM 展开依赖 B 的 process 应用，尚未交付）。
  实测后果：领料单建出来但**零明细** → 库存没扣 → 后面全部断链
  （成品入库无来源、追溯无批次、库存台账不变）。

本补丁做三件事：
  1. 保留原有的「显式给 items」模式（向后兼容，不动别人调用）
  2. 没给 items 时按 BOM 自动展开：需求 = qty_per × 工单数量 × (1 + 损耗率)
  3. 在生成明细时就按 FIFO 分配到具体批次，并允许跨批次拆行
     —— 因为 confirm_outbound 只支持「指定批次」或「取最早一个批次」，
        最早批次不够时它会直接报「需要拆批次出库」。
"""
import io
import os

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'
P = os.path.join(ROOT, 'backend', 'apps', 'inventory', 'services.py')
s = io.open(P, encoding='utf-8').read()

OLD = '''def create_outbound_from_work_order(data, user=None):
    """契约 77：按工单 + BOM 生成领料单。

    BOM 展开依赖 B 的 process 应用（/process/boms/），尚未交付。
    当前只做骨架：校验 work_order_id 必填，把 items 原样落单，
    BOM 自动展开在 W3 接入（见 docs/role-c-w1w2-delivery.md 待办）。
    """
    work_order_id = data.get('work_order_id')
    if not work_order_id:
        raise BizError(E.WORK_ORDER_REQUIRED, '按工单领料必须指定 work_order_id')
    warehouse_id = data.get('warehouse')
    if not warehouse_id:
        raise BizError(E.WAREHOUSE_NOT_FOUND, '必须指定领料仓库')
    if not Warehouse.objects.filter(pk=warehouse_id).exists():
        raise BizError(E.WAREHOUSE_NOT_FOUND, '仓库不存在')
    order = OutboundOrder.objects.create(
        code=_gen_code('LL', OutboundOrder),
        name=f'工单{work_order_id}领料',
        warehouse_id=warehouse_id,
        work_order_id=work_order_id,
        operator=user,
        remark=data.get('remark', ''),
    )
    for row in data.get('items', []):
        qty = row.get('qty')
        if not qty or float(qty) <= 0:
            raise BizError(E.QTY_INVALID, '领料数量必须大于 0')
        OutboundItem.objects.create(
            order=order,
            material_id=row.get('material'),
            batch_id=row.get('batch'),
            qty=qty,
            location_id=row.get('location'),
            remark=row.get('remark', ''),
        )
    return order'''

NEW = '''@transaction.atomic
def create_outbound_from_work_order(data, user=None):
    """契约 77：按工单 + BOM 生成领料单。

    两种模式（显式明细优先）：

      模式一  data 带 items：按给定明细落单（向后兼容，原骨架行为）
      模式二  不带 items：  按产品 BOM 自动展开，并按 FIFO 分配到具体批次

    为什么在「建单」阶段就分配批次，而不是等确认时：
      confirm_outbound 只支持「明细已指定批次」或「取最早一个有结余的批次」。
      后者在最早批次数量不够时会直接报「需要拆批次出库」。
      而 BOM 展开出的需求量经常跨多个批次，所以拆行必须在这里做完，
      保证每条明细都落在具体批次上、且数量不超过该批次可用量。

    计算口径：
      需求量 = qty_per × 工单数量 × (1 + loss_rate / 100)
      loss_rate 是百分比（例：5.00 表示 5%），来自 BOM 明细。
    """
    work_order_id = data.get('work_order_id')
    if not work_order_id:
        raise BizError(E.WORK_ORDER_REQUIRED, '按工单领料必须指定 work_order_id')
    warehouse_id = data.get('warehouse')
    if not warehouse_id:
        raise BizError(E.WAREHOUSE_NOT_FOUND, '必须指定领料仓库')
    if not Warehouse.objects.filter(pk=warehouse_id).exists():
        raise BizError(E.WAREHOUSE_NOT_FOUND, '仓库不存在')

    order = OutboundOrder.objects.create(
        code=_gen_code('LL', OutboundOrder),
        name=f'工单{work_order_id}领料',
        warehouse_id=warehouse_id,
        work_order_id=work_order_id,
        operator=user,
        remark=data.get('remark', ''),
    )

    # ---------------- 模式一：显式明细 ----------------
    rows = data.get('items') or []
    if rows:
        for row in rows:
            qty = row.get('qty')
            if not qty or float(qty) <= 0:
                raise BizError(E.QTY_INVALID, '领料数量必须大于 0')
            OutboundItem.objects.create(
                order=order,
                material_id=row.get('material'),
                batch_id=row.get('batch'),
                qty=qty,
                location_id=row.get('location'),
                remark=row.get('remark', ''),
            )
        return order

    # ---------------- 模式二：BOM 自动展开 ----------------
    from apps.planning.models import WorkOrder          # 延迟导入，避免循环依赖
    from apps.process.models import Bom, BomItem

    wo = (WorkOrder.objects.filter(pk=work_order_id)
          .select_related('product').first())
    if wo is None:
        raise BizError(E.WORK_ORDER_REQUIRED, f'工单 {work_order_id} 不存在')
    if wo.product_id is None:
        raise BizError(E.MATERIAL_REQUIRED, '工单没有关联产品，无法按 BOM 展开')

    bom = (Bom.objects.filter(product_id=wo.product_id, status='active')
           .order_by('-version').first())
    if bom is None:
        raise BizError(E.BOM_NOT_FOUND,
                       f'产品 {wo.product.code} 没有启用的 BOM，无法自动领料')

    bom_items = list(BomItem.objects.filter(bom=bom).select_related('material'))
    if not bom_items:
        raise BizError(E.INBOUND_ITEM_EMPTY, f'BOM {bom.code} 没有明细')

    total_rows = 0
    for bi in bom_items:
        base = Decimal(bi.qty_per) * Decimal(wo.qty)
        loss = base * Decimal(bi.loss_rate or 0) / Decimal('100')
        need = base + loss
        if need <= 0:
            continue

        remain = need
        candidates = fifo_recommend(bi.material_id, order.warehouse_id)
        for c in candidates:
            if remain <= 0:
                break
            take = min(remain, Decimal(str(c['qty'])))
            if take <= 0:
                continue
            OutboundItem.objects.create(
                order=order,
                material=bi.material,
                batch_id=c['batch_id'],
                qty=take,
                remark=f'BOM {bom.code} 自动展开（跨批次拆行）',
            )
            remain -= take
            total_rows += 1
        if remain > 0:
            raise BizError(
                E.BATCH_QTY_INSUFFICIENT,
                f'物料 {bi.material.name}（{bi.material.code}）库存不足，'
                f'还缺 {remain}，请先入库或调整工单数量')

    # 写追溯：原料批次 → 工单（正向）
    try:
        from apps.production.services import write_traceability
        for item in order.items.select_related('batch'):
            if item.batch_id:
                write_traceability(
                    batch=item.batch, direction='forward',
                    ref_doc=order.code, work_order_id=work_order_id,
                    note=f'领料 {item.qty} → 工单 {wo.code}')
    except Exception:                                             # noqa: BLE001
        # 追溯写失败不能影响领料主流程
        pass

    return order'''

assert OLD in s, 'create_outbound_from_work_order 骨架未找到（可能已被改过）'
s = s.replace(OLD, NEW, 1)

# 补一个错误码
P_ERR = os.path.join(ROOT, 'backend', 'apps', 'inventory', 'errors.py')
se = io.open(P_ERR, encoding='utf-8').read()
if 'BOM_NOT_FOUND' not in se:
    old_e = "    WORK_ORDER_REQUIRED = 13023       # 按工单领料必须带 work_order_id"
    new_e = (old_e + "\n"
             "    BOM_NOT_FOUND = 13024             # 产品没有启用的 BOM，无法自动领料")
    assert old_e in se, '错误码锚点未找到'
    se = se.replace(old_e, new_e, 1)
    io.open(P_ERR, 'w', encoding='utf-8', newline='\n').write(se)
    compile(se, P_ERR, 'exec')
    print('  errors.py 已补 BOM_NOT_FOUND = 13024')

io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
compile(s, P, 'exec')
print('  inventory/services.py 已把领料补成 BOM 展开 + 批次分配 + 追溯')
