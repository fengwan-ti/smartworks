# -*- coding: utf-8 -*-
"""主干闭环联调（v2）：按真实业务动作走一张单，直到发货。

与 v1 的差别（v1 是"能调通就算过"，v2 是"按业务顺序走对"）：
  1. 领料建单后必须**确认**（confirm）才扣库存、写 issue 流水
  2. 每道工序是 start → **报工**（POST /production/reports/）→ complete
     v1 只在 complete 里塞了数量，但 complete 只改工序状态、不落报工记录
  3. 追溯用真实的原料批次号，不再写死 M-DEMO-001
  4. 补上"完工后建成品入库单 → 发货单"

用法：
  python scripts/walk_main_chain.py            # 走一张 planned 工单
  python scripts/walk_main_chain.py --reset    # 先把它重置回 planned
"""
import json
import os
import sys

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       'backend')
sys.path.insert(0, BACKEND)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django                                                     # noqa: E402
django.setup()
sys.stdout.reconfigure(encoding='utf-8')

from django.test import Client                                    # noqa: E402
from rest_framework.authtoken.models import Token                 # noqa: E402
from apps.core.models import User                                 # noqa: E402
from apps.planning.models import WorkOrder                        # noqa: E402
from apps.inventory.models import Warehouse                       # noqa: E402

RESET = '--reset' in sys.argv
cli = Client(SERVER_NAME='127.0.0.1')
tok, _ = Token.objects.get_or_create(
    user=User.objects.filter(username='admin').first())
A = {'HTTP_AUTHORIZATION': 'Token ' + tok.key}
STEPS = []


def call(no, name, method, url, payload=None):
    try:
        if method == 'POST':
            r = cli.post(url, data=json.dumps(payload or {}),
                         content_type='application/json', **A)
        else:
            r = cli.get(url, **A)
        body = r.content.decode('utf-8', errors='replace')
        ok = r.status_code in (200, 201)
        msg = ''
        try:
            d = json.loads(body)
            if d.get('code') == 0:
                data = d.get('data')
                msg = (','.join(list(data.keys())[:5]) if isinstance(data, dict)
                       else ('%d 项' % len(data) if isinstance(data, list) else ''))
            else:
                msg = d.get('message', '')[:70]
        except Exception:                                          # noqa: BLE001
            msg = body[:70]
        STEPS.append((no, name, r.status_code, ok, msg))
        print('  %-6s %-26s HTTP %-4s %s  %s'
              % (no, name, r.status_code, 'OK  ' if ok else 'FAIL', msg))
        return ok, r
    except Exception as e:                                         # noqa: BLE001
        STEPS.append((no, name, 'EXC', False, str(e)[:70]))
        print('  %-6s %-26s 异常 %s' % (no, name, str(e)[:70]))
        return False, None


def data_of(r):
    try:
        return json.loads(r.content).get('data') or {}
    except Exception:                                              # noqa: BLE001
        return {}


print('=' * 84)
print('  主干闭环联调 v2：下达 → 派工 → 搬运 → 领料确认 → 加工报工 → 完工 → 入库 → 发货')
print('=' * 84)

wo = WorkOrder.objects.filter(status__in=('planned', 'draft')).order_by('id').first()
if wo is None:
    wo = WorkOrder.objects.order_by('id').first()
    print('  [提示] 没有 planned 工单，用 %s（%s）' % (wo.code, wo.status))
if RESET:
    from apps.planning.models import WorkOrderOperation
    wo.status = 'planned'
    wo.save(update_fields=['status', 'updated_at'])
    n = WorkOrderOperation.objects.filter(work_order=wo).update(status='pending')
    print('  已重置 %s 为 planned，%d 道工序重置为 pending' % (wo.code, n))

RAW = Warehouse.objects.filter(code='WH01').first() or Warehouse.objects.first()
FG = Warehouse.objects.filter(code='WH-FG').first() or Warehouse.objects.last()
print('  工单 %s  产品 %s  数量 %s' % (wo.code, getattr(wo.product, 'code', '-'), wo.qty))
print('  原料仓 %s / 成品仓 %s' % (RAW.code, FG.code))
print()

# ---------- 1 下达 ----------
if wo.status in ('planned', 'draft'):
    call(1, '下达工单', 'POST', '/api/v1/planning/work-orders/%d/release/' % wo.id)
wo.refresh_from_db()

# ---------- 2 派工 ----------
call(2, '自动派工', 'POST',
     '/api/v1/planning/work-orders/%d/auto-assign/' % wo.id)

# ---------- 3 工序清单 ----------
ok, r = call(3, '查工序清单', 'GET',
             '/api/v1/planning/work-orders/%d/operations/' % wo.id)
d = data_of(r) if r is not None else {}
ops = d if isinstance(d, list) else (d.get('operations') or d.get('results') or [])
print('        工序 %d 道，序号 %s' % (len(ops), [o.get('seq') for o in ops]))

# ---------- 4 派生搬运任务 ----------
from apps.planning.models import SchedulePlan                      # noqa: E402
sp = (SchedulePlan.objects.filter(mps_id=getattr(wo, 'mps_id', None))
      .order_by('-id').first()) or SchedulePlan.objects.order_by('-id').first()
if sp:
    call(4, '派生搬运任务 legs', 'GET',
         '/api/v1/planning/schedule-plans/%d/transport-tasks/' % sp.id)

# ---------- 5 领料建单 ----------
ok, r = call(5, '按 BOM 领料建单', 'POST',
             '/api/v1/inventory/outbounds/from-work-order/',
             {'work_order_id': wo.id, 'warehouse': RAW.id})
outbound = data_of(r) if ok else {}
oid = outbound.get('id')

# ---------- 6 领料确认（扣库存） ----------
mat_batch_id = None
mat_batch_no = None
if oid:
    ok6, r6 = call(6, '领料确认（扣库存）', 'POST',
                   '/api/v1/inventory/outbounds/%d/confirm/' % oid)
    # 取一条领料明细的批次，供报工追溯用
    from apps.inventory.models import OutboundOrder
    o = OutboundOrder.objects.filter(pk=oid).first()
    if o:
        it = o.items.select_related('batch').first()
        if it and it.batch_id:
            mat_batch_id, mat_batch_no = it.batch_id, it.batch.batch_no
    print('        领料批次：%s（id=%s）' % (mat_batch_no, mat_batch_id))

# ---------- 7 逐道工序：start → 报工 → complete ----------
print()
print('  --- 逐道工序：开工 → 报工 → 完工 ---')
for op in ops:
    seq = op.get('seq')
    if op.get('status') == 'completed':
        print('        seq=%-3s 已完工，跳过' % seq)
        continue
    ok1, _ = call('7.%s' % seq, '开工 seq=%s' % seq, 'POST',
                  '/api/v1/production/work-orders/%d/operations/%s/start/'
                  % (wo.id, seq))
    if not ok1:
        continue
    call('8.%s' % seq, '报工 seq=%s' % seq, 'POST',
         '/api/v1/production/reports/',
         {'work_order_id': wo.id, 'operation_seq': seq,
          'step_type': op.get('step_type', ''),
          'good_qty': 10, 'defect_qty': 0,
          'batch': mat_batch_id,
          'name': '%s 第 %s 序报工' % (wo.code, seq)})
    call('9.%s' % seq, '完工 seq=%s' % seq, 'POST',
         '/api/v1/production/work-orders/%d/operations/%s/complete/'
         % (wo.id, seq))

wo.refresh_from_db()
print()
print('  工单状态：%s' % wo.status)

# ---------- 10 工单完工 ----------
if wo.status not in ('completed', 'cancelled'):
    call(10, '工单完工', 'POST',
         '/api/v1/planning/work-orders/%d/complete/' % wo.id)
    wo.refresh_from_db()

# ---------- 11 成品入库建单 ----------
ok11, r11 = call(11, '成品入库建单', 'POST',
                 '/api/v1/inventory/finished-inbounds/',
                 {'warehouse': FG.id, 'product': wo.product_id,
                  'qty': str(wo.qty),
                  'work_order_code': wo.code,
                  'name': '%s 成品入库' % wo.code})
inb = data_of(r11) if ok11 else {}
iid = inb.get('id')
fin_batch_id = inb.get('batch')
print('        成品批次 id=%s' % fin_batch_id)
if iid:
    call(12, '成品入库确认', 'POST',
         '/api/v1/inventory/finished-inbounds/%d/confirm/' % iid)

# ---------- 13 发货建单 ----------
ok13, r13 = call(13, '发货单建单', 'POST',
                 '/api/v1/inventory/shipments/',
                 {'warehouse': FG.id,
                  'order_code': wo.code,
                  'remark': '%s 发货' % wo.code,
                  'items': [{'batch': fin_batch_id, 'qty': str(wo.qty)}]})
shp = data_of(r13) if ok13 else {}
sid = shp.get('id')
if sid:
    call(14, '发货确认', 'POST',
         '/api/v1/inventory/shipments/%d/confirm/' % sid)

# ---------- 15 追溯 ----------
if mat_batch_no:
    call(15, '按原料批次正查', 'GET',
         '/api/v1/production/traceability/forward/?material_batch_no=%s' % mat_batch_no)

print()
print('=' * 84)
okn = sum(1 for s in STEPS if s[3])
print('  成功 %d / 共 %d 步' % (okn, len(STEPS)))
bad = [s for s in STEPS if not s[3]]
if bad:
    print()
    print('  失败/待修：')
    for no, name, code, _, msg in bad:
        print('    %-6s %-26s HTTP %-4s %s' % (no, name, code, msg))
print('=' * 84)
