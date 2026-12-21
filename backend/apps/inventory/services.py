"""inventory 业务逻辑（负责人 C）。

跨域入口（别人只准调这些函数，不准碰我的表）：
  get_available_qty(batch)          批次当前可用量
  fifo_recommend(material_id)       FIFO 候选批次列表
  issue_stock(batch, qty, ...)      出库扣减并写流水（D 的发货也要走这里）
  confirm_inbound(order, user)      入库确认（写流水、生成批次）
  confirm_outbound(order, user)     出库确认（FIFO 分配、写流水）
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.core.exceptions import BizError
from apps.inventory.errors import E
from apps.inventory.models_warehouse import (
    Batch,
    InboundOrder,
    Location,
    OutboundItem,
    OutboundOrder,
    StockTaking,
    StockTakingItem,
    StockTransaction,
    Warehouse,
)

IN_TYPES = ('inbound', 'return', 'adjust')


def _gen_code(prefix, model):
    """生成业务单号：前缀 + 日期 + 当日序号。"""
    today = timezone.localdate().strftime('%Y%m%d')
    last_id = model.objects.filter(code__startswith=f'{prefix}{today}').count() + 1
    return f'{prefix}{today}{last_id:04d}'


def gen_inbound_code():
    """入库单号生成（serializers 创建时用）。"""
    return _gen_code('RK', InboundOrder)


def gen_taking_code():
    return _gen_code('PD', StockTaking)


def gen_outbound_code():
    return _gen_code('LL', OutboundOrder)


@transaction.atomic
def write_stock_transaction(batch, biz_type, qty, warehouse=None, location=None,
                            operator=None, ref_doc='', remark=''):
    """跨域写流水统一入口（D 的成品入库 / 发货必须调这个，不许自己 INSERT）。

    约定（与契约 4.15 一致）：
    - inbound / return：qty 传正数
    - issue / ship：qty 传正数（数量），内部写负数，并校验批次可用量
    - adjust：qty 可正可负（盘点专用，跨域一般不调）
    ref_doc 传对方单据号（如 PI-20261103-001 / SH-...），用于追溯。
    """
    valid_types = dict(StockTransaction._meta.get_field('biz_type').choices)
    if biz_type not in valid_types:
        raise BizError(E.QTY_INVALID, f'未知的流水类型 {biz_type}')
    qty = Decimal(str(qty))
    if biz_type in ('inbound', 'return'):
        if qty <= 0:
            raise BizError(E.QTY_INVALID, '入库/退料数量必须大于 0')
        signed = qty
    elif biz_type in ('issue', 'ship'):
        if qty <= 0:
            raise BizError(E.QTY_INVALID, '出库/发货数量必须大于 0')
        if get_available_qty(batch) < qty:
            raise BizError(E.BATCH_QTY_INSUFFICIENT,
                           f'批次 {batch.batch_no} 可用量不足，不能出库 {qty}')
        signed = -qty
    else:  # adjust
        if qty == 0:
            raise BizError(E.QTY_INVALID, '调整数量不能为 0')
        signed = qty
    return StockTransaction.objects.create(
        batch=batch, biz_type=biz_type, qty=signed,
        warehouse=warehouse, location=location,
        operator=operator, ref_doc=ref_doc, remark=remark,
    )


def get_available_qty(batch):
    """批次可用量 = 该批次全部流水代数和（正入负出）。"""
    agg = StockTransaction.objects.filter(batch=batch).aggregate(s=Sum('qty'))
    return agg['s'] or 0


def fifo_recommend(material_id, warehouse=None):
    """先进先出候选：有结余的批次按入库日期升序。

    返回 [{batch_no, qty(结余), in_date, warehouse_id}, ...]
    """
    txs = StockTransaction.objects.filter(batch__material_id=material_id)
    if warehouse:
        txs = txs.filter(warehouse=warehouse)
    rows = (txs.values('batch', 'batch__batch_no', 'batch__in_date',
                       'batch__expire_date', 'warehouse')
            .annotate(balance=Sum('qty')).filter(balance__gt=0)
            .order_by('batch__in_date', 'batch__id'))
    return [
        {
            'batch_id': r['batch'],
            'batch_no': r['batch__batch_no'],
            'qty': r['balance'],
            'in_date': r['batch__in_date'],
            'expire_date': r['batch__expire_date'],
            'warehouse_id': r['warehouse'],
        }
        for r in rows
    ]


def _write_tx(batch, biz_type, qty, order, location=None, operator=None, ref=''):
    StockTransaction.objects.create(
        batch=batch, biz_type=biz_type, qty=qty,
        warehouse=order.warehouse, location=location,
        operator=operator, ref_doc=ref or order.code,
    )


@transaction.atomic
def confirm_inbound(order, user=None):
    """入库确认：逐行生成/追加批次并写 inbound 流水。"""
    if order.status != 'draft':
        raise BizError(E.INBOUND_NOT_CONFIRMABLE, '只有草稿状态的入库单才能确认')
    items = list(order.items.select_related('material'))
    if not items:
        raise BizError(E.INBOUND_ITEM_EMPTY, '入库单没有明细，不能确认')
    for item in items:
        if item.qty <= 0:
            raise BizError(E.QTY_INVALID, f'明细 {item.batch_no} 数量必须大于 0')
        batch, created = Batch.objects.get_or_create(
            batch_no=item.batch_no,
            defaults={
                'material': item.material,
                'source_type': 'purchase',
                'supplier': order.supplier,
                'in_date': order.in_date or timezone.localdate(),
                'expire_date': item.expire_date,
                'qty': item.qty,
            },
        )
        if not created:
            # 已有批次：追加数量（同批分批到货）
            batch.qty = (batch.qty or 0) + item.qty
            batch.save(update_fields=['qty'])
        _write_tx(batch, 'inbound', item.qty, order,
                  location=item.location, operator=user)
    order.status = 'confirmed'
    order.confirmed_at = timezone.now()
    order.operator = user or order.operator
    order.save(update_fields=['status', 'confirmed_at', 'operator'])
    return order


@transaction.atomic
def confirm_outbound(order, user=None):
    """出库确认：逐行扣减（指定批次或 FIFO），写 issue 流水。"""
    if order.status != 'draft':
        raise BizError(E.OUTBOUND_NOT_CONFIRMABLE, '只有草稿状态的领料单才能确认')
    items = list(order.items.select_related('material'))
    if not items:
        raise BizError(E.INBOUND_ITEM_EMPTY, '领料单没有明细，不能确认')
    for item in items:
        if item.qty <= 0:
            raise BizError(E.QTY_INVALID, f'明细 {item.id} 数量必须大于 0')
        if item.batch:
            batch = item.batch
            if get_available_qty(batch) < item.qty:
                raise BizError(
                    E.BATCH_QTY_INSUFFICIENT,
                    f'批次 {batch.batch_no} 可用量不足，无法出库 {item.qty}')
        else:
            candidates = fifo_recommend(item.material_id, order.warehouse)
            if not candidates:
                raise BizError(
                    E.NO_AVAILABLE_BATCH,
                    f'物料 {item.material.name} 没有可用批次')
            batch_id = candidates[0]['batch_id']
            if candidates[0]['qty'] < item.qty:
                raise BizError(
                    E.BATCH_QTY_INSUFFICIENT,
                    f'最早批次可用量不足（{candidates[0]["qty"]} < {item.qty}），'
                    '需要拆批次出库，请先联系管理员处理')
            batch = Batch.objects.get(pk=batch_id)
        _write_tx(batch, 'issue', -item.qty, order,
                  location=item.location, operator=user)
    order.status = 'confirmed'
    order.confirmed_at = timezone.now()
    order.operator = user or order.operator
    order.save(update_fields=['status', 'confirmed_at', 'operator'])
    return order


def issue_stock(batch, qty, warehouse=None, operator=None, ref_doc='', remark=''):
    """跨域扣减入口：D 的成品发货、发货出库必须调这个函数写流水。"""
    if qty <= 0:
        raise BizError(E.QTY_INVALID, '出库数量必须大于 0')
    if get_available_qty(batch) < qty:
        raise BizError(E.BATCH_QTY_INSUFFICIENT,
                       f'批次 {batch.batch_no} 可用量不足')
    wh = warehouse
    if wh is None:
        loc = Location.objects.filter(
            warehouse__in=Warehouse.objects.all()).first()
        wh = loc.warehouse if loc else None
    StockTransaction.objects.create(
        batch=batch, biz_type='issue', qty=-qty,
        warehouse=wh, operator=operator, ref_doc=ref_doc, remark=remark,
    )


@transaction.atomic
def confirm_taking(taking, user=None):
    """盘点确认：有差异的行写 adjust 流水。"""
    if taking.status != 'draft':
        raise BizError(E.TAKING_NOT_CONFIRMABLE, '只有盘点中的盘点单才能确认')
    items = list(taking.items.select_related('material', 'batch'))
    if not items:
        raise BizError(E.TAKING_ITEM_EMPTY, '盘点单没有明细，不能确认')
    for item in items:
        if item.diff_qty == 0:
            continue
        if item.batch is None:
            raise BizError(E.BATCH_NOT_FOUND,
                           f'明细 {item.id} 差异行未指定批次，无法调整')
        _write_tx(item.batch, 'adjust', item.diff_qty, taking,
                  location=item.location, operator=user)
    taking.status = 'confirmed'
    taking.confirmed_at = timezone.now()
    taking.operator = user or taking.operator
    taking.save(update_fields=['status', 'confirmed_at', 'operator'])
    return taking


def material_available(params):
    """契约 I-09：按物料汇总可用量。

    params 支持 material_ids=1,2,3（逗号分隔，齐套检查批量查）、
    material=1（单个）、warehouse=1（可选限定仓库）。
    available_qty = 该物料全部批次流水代数和（正入负出）。
    """
    txs = StockTransaction.objects.all()
    ids = params.get('material_ids')
    material_id = params.get('material')
    if ids:
        id_list = [int(x) for x in ids.split(',') if x.strip()]
        txs = txs.filter(batch__material_id__in=id_list)
    elif material_id:
        txs = txs.filter(batch__material_id=material_id)
    warehouse_id = params.get('warehouse')
    if warehouse_id:
        txs = txs.filter(warehouse_id=warehouse_id)
    rows = (txs.values('batch__material_id', 'batch__material__code',
                       'batch__material__name')
            .annotate(available_qty=Sum('qty')))
    return [
        {
            'material_id': r['batch__material_id'],
            'material_code': r['batch__material__code'],
            'material_name': r['batch__material__name'],
            'available_qty': r['available_qty'],
        }
        for r in rows
    ]


def stock_ledger(params):
    """库存台账：按批次汇总全部流水。支持 material / warehouse / search。"""
    txs = StockTransaction.objects.select_related(
        'batch', 'batch__material', 'warehouse')
    material_id = params.get('material')
    warehouse_id = params.get('warehouse')
    search = params.get('search')
    if material_id:
        txs = txs.filter(batch__material_id=material_id)
    if warehouse_id:
        txs = txs.filter(warehouse_id=warehouse_id)
    if search:
        txs = txs.filter(
            batch__batch_no__icontains=search) | txs.filter(
            batch__material__name__icontains=search)
    rows = (txs.values('batch', 'batch__batch_no', 'batch__material__code',
                       'batch__material__name', 'batch__in_date',
                       'batch__expire_date', 'warehouse', 'warehouse__name')
            .annotate(balance=Sum('qty')).filter(balance__gt=0)
            .order_by('batch__batch_no'))
    return [
        {
            'batch_id': r['batch'],
            'batch_no': r['batch__batch_no'],
            'material_code': r['batch__material__code'],
            'material_name': r['batch__material__name'],
            'in_date': r['batch__in_date'],
            'expire_date': r['batch__expire_date'],
            'warehouse_id': r['warehouse'],
            'warehouse_name': r['warehouse__name'],
            'balance': r['balance'],
        }
        for r in rows
    ]


def turnover_rate(params):
    """库存周转率（A 的看板用，W4 承诺项）。GET /inventory/stock/turnover/?days=30[&warehouse=1]

    口径：turnover = 期间出库量 / 平均库存；平均库存 = (期初 + 期末) / 2，
    期初由期末余额反推（期末 - 期间净变动）。turnover 单位"次"，
    另给 turnover_days = days / turnover（平均周转天数）。
    平均库存 <= 0 或无出库时 turnover 置 None（无意义，前端显示 '-'）。
    """
    days = int(params.get('days') or 30)
    since = timezone.now() - timedelta(days=days)
    txs = StockTransaction.objects.filter(created_at__gte=since)
    warehouse_id = params.get('warehouse')
    if warehouse_id:
        txs = txs.filter(warehouse_id=warehouse_id)
    moves = (txs.values('batch__material_id', 'batch__material__code',
                        'batch__material__name')
             .annotate(in_qty=Sum('qty', filter=Q(qty__gt=0)),
                       out_qty=Sum('qty', filter=Q(qty__lt=0))))
    all_txs = StockTransaction.objects.all()
    if warehouse_id:
        all_txs = all_txs.filter(warehouse_id=warehouse_id)
    balance = {r['batch__material_id']: r['balance']
               for r in all_txs.values('batch__material_id')
               .annotate(balance=Sum('qty'))}
    zero = Decimal('0')
    results = []
    for r in moves:
        mid = r['batch__material_id']
        in_qty = r['in_qty'] or zero
        out_qty = -(r['out_qty'] or zero)
        end_qty = balance.get(mid) or zero
        begin_qty = end_qty - (in_qty - out_qty)
        avg_qty = (begin_qty + end_qty) / 2
        turnover = None
        turnover_days = None
        if avg_qty > 0 and out_qty > 0:
            turnover = out_qty / avg_qty
            turnover_days = Decimal(days) / turnover
        results.append({
            'material_id': mid,
            'material_code': r['batch__material__code'],
            'material_name': r['batch__material__name'],
            'in_qty': in_qty,
            'out_qty': out_qty,
            'begin_qty': begin_qty,
            'end_qty': end_qty,
            'avg_qty': avg_qty,
            'turnover': turnover,
            'turnover_days': turnover_days,
        })
    results.sort(key=lambda x: (x['turnover'] is None, -(x['turnover'] or 0)))
    return results


def shortage_alert(params):
    """缺料预警（A 的看板用，W4 承诺项）。GET /inventory/stock/shortage/?safety=100[&warehouse=1]

    safety 为全局安全库存线（默认 0：只报可用量为负的账面异常）。
    返回 data.results：[{material_id, material_code, material_name,
                         available_qty, safety_qty, shortage_qty}]
    shortage_qty = safety - available_qty（差额 <= 0 的不进列表）。
    复用 material_available 的聚合口径，支持 material_ids / material / warehouse。
    """
    try:
        safety = Decimal(str(params.get('safety', '0')))
    except Exception:
        safety = Decimal('0')
    rows = material_available(params)
    return [
        {
            'material_id': r['material_id'],
            'material_code': r['material_code'],
            'material_name': r['material_name'],
            'available_qty': r['available_qty'],
            'safety_qty': safety,
            'shortage_qty': safety - r['available_qty'],
        }
        for r in rows
        if r['available_qty'] < safety
    ]


def snapshot_system_qty(material_id, batch=None):
    """盘点用：算某物料（可限批次）的系统结余。"""
    txs = StockTransaction.objects.filter(batch__material_id=material_id)
    if batch:
        txs = txs.filter(batch=batch)
    agg = txs.aggregate(s=Sum('qty'))
    return agg['s'] or 0


@transaction.atomic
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

    return order


def taking_item_fill(item):
    """盘点明细落库时：填系统数快照与差异。"""
    item.system_qty = snapshot_system_qty(item.material_id, item.batch)
    item.diff_qty = (item.actual_qty or 0) - item.system_qty
    return item
