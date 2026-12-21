"""按 BOM 领料 + 成品入库自动建批次 + 按角色待办卡片（A 于 2026-11-30 补）。

这三块都是中期后联调时补的，共同点：不是新功能，而是「接口在但数据不通」——
所以测试要盯住「数据到底落没落下去」，而不是只看 HTTP 200。

运行： python manage.py test apps.inventory.tests.test_bom_issue_and_role_cards
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from apps.inventory.models_warehouse import (
    Batch,
    OutboundOrder,
    StockTransaction,
    Warehouse,
)
from apps.inventory.services import create_outbound_from_work_order, get_available_qty
from apps.masterdata.models import Material, Product
from apps.planning.models import WorkOrder
from apps.process.models import Bom, BomItem


def auth_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


class Base(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('a_test', password='x')
        self.client = auth_client(self.user)
        self.warehouse = Warehouse.objects.create(
            code='WH01', name='原料仓', type='raw')
        self.material = Material.objects.create(code='MT-45', name='45号钢')
        self.product = Product.objects.create(code='PF-001', name='法兰盘')
        self.bom = Bom.objects.create(code='BM-PF-001-V1', product=self.product,
                                      version=1, status='active')
        BomItem.objects.create(bom=self.bom, material=self.material,
                               qty_per=Decimal('2'), loss_rate=Decimal('10'))
        self.work_order = WorkOrder.objects.create(
            code='WO-TEST-001', product=self.product,
            qty=Decimal('10'), due_date='2026-12-31')

    def make_batch(self, batch_no, qty, in_date='2026-01-01'):
        """建一个批次并走统一入口写 inbound 流水（保证可用量算得出来）。"""
        batch = Batch.objects.create(
            batch_no=batch_no, material=self.material,
            source_type='purchase', in_date=in_date, qty=qty)
        StockTransaction.objects.create(
            batch=batch, biz_type='inbound', qty=Decimal(str(qty)),
            warehouse=self.warehouse, ref_doc='TEST')
        return batch


class IssueFromBomTests(Base):
    """按工单领料：BOM 展开 + 损耗 + 跨批次拆行。"""

    def test_expands_bom_with_loss_rate(self):
        """需求量 = qty_per × 工单数量 × (1 + 损耗率) = 2 × 10 × 1.1 = 22。"""
        self.make_batch('B-001', 100)
        order = create_outbound_from_work_order(
            {'work_order_id': self.work_order.id, 'warehouse': self.warehouse.id},
            user=self.user)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().qty, Decimal('22.000'))
        # 关键：明细上必须落在具体批次，否则 confirm 时无法扣减
        self.assertIsNotNone(order.items.first().batch_id)

    def test_splits_across_batches_when_fifo_not_enough(self):
        """FIFO 最早批次只有 10，需求 22 → 必须拆成两条明细（10 + 12）。"""
        self.make_batch('B-OLD', 10, in_date='2026-01-01')
        self.make_batch('B-NEW', 100, in_date='2026-06-01')
        order = create_outbound_from_work_order(
            {'work_order_id': self.work_order.id, 'warehouse': self.warehouse.id},
            user=self.user)
        items = list(order.items.order_by('id'))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].qty, Decimal('10'))
        self.assertEqual(items[1].qty, Decimal('12'))
        # 先用早入库的批次，符合先进先出
        self.assertEqual(items[0].batch.batch_no, 'B-OLD')

    def test_rejects_when_stock_insufficient(self):
        """库存只有 5 < 需要 22 → 报 13022，并且不能留下半张单。"""
        self.make_batch('B-TINY', 5)
        before = OutboundOrder.objects.count()
        with self.assertRaises(Exception) as ctx:
            create_outbound_from_work_order(
                {'work_order_id': self.work_order.id,
                 'warehouse': self.warehouse.id},
                user=self.user)
        # BizError 的业务码在 .code 上，不在 str() 里
        self.assertEqual(getattr(ctx.exception, 'code', None), 13022)
        # 事务回滚：不能留下一张空单或半张单
        self.assertEqual(OutboundOrder.objects.count(), before)

    def test_rejects_when_no_active_bom(self):
        """产品没有启用的 BOM → 报 13024（这是新增的错误码）。"""
        Bom.objects.filter(pk=self.bom.pk).update(status='obsolete')
        with self.assertRaises(Exception) as ctx:
            create_outbound_from_work_order(
                {'work_order_id': self.work_order.id,
                 'warehouse': self.warehouse.id},
                user=self.user)
        self.assertEqual(getattr(ctx.exception, 'code', None), 13024)

    def test_explicit_items_still_work(self):
        """显式传 items 时走原路径（向后兼容，不能把老调用改坏）。"""
        batch = self.make_batch('B-001', 100)
        order = create_outbound_from_work_order(
            {'work_order_id': self.work_order.id, 'warehouse': self.warehouse.id,
             'items': [{'material': self.material.id, 'batch': batch.id,
                        'qty': '3'}]},
            user=self.user)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().qty, Decimal('3'))

    def test_writes_traceability_record(self):
        """领料成功要写追溯节点（原料批次 → 工单），否则追溯页是空的。"""
        from apps.production.models import TraceRecord

        self.make_batch('B-001', 100)
        order = create_outbound_from_work_order(
            {'work_order_id': self.work_order.id, 'warehouse': self.warehouse.id},
            user=self.user)
        self.assertTrue(TraceRecord.objects.filter(ref_doc=order.code).exists())


class FinishedInboundBatchTests(Base):
    """成品入库：不传批次时自动生成 FG-<工单号>。"""

    def test_auto_creates_finished_batch(self):
        resp = self.client.post('/api/v1/inventory/finished-inbounds/', {
            'product': self.product.id, 'qty': '10',
            'warehouse': self.warehouse.id, 'work_order_code': 'WO-TEST-001',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        data = resp.json()['data']
        self.assertEqual(data['batch_no'], 'FG-WO-TEST-001')

    def test_reuses_batch_for_same_work_order(self):
        """同一工单第二次入库要复用同一批次，不能每次新建一堆。"""
        payload = {'product': self.product.id, 'qty': '5',
                   'warehouse': self.warehouse.id,
                   'work_order_code': 'WO-TEST-001'}
        r1 = self.client.post('/api/v1/inventory/finished-inbounds/', payload,
                              format='json')
        r2 = self.client.post('/api/v1/inventory/finished-inbounds/', payload,
                              format='json')
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r1.json()['data']['batch'], r2.json()['data']['batch'])

    def test_confirm_requires_batch_and_adds_stock(self):
        """确认入库后批次结余要增加（走统一流水入口）。"""
        resp = self.client.post('/api/v1/inventory/finished-inbounds/', {
            'product': self.product.id, 'qty': '7',
            'warehouse': self.warehouse.id, 'work_order_code': 'WO-TEST-002',
        }, format='json')
        inbound_id = resp.json()['data']['id']
        batch_id = resp.json()['data']['batch']
        ok = self.client.post(
            '/api/v1/inventory/finished-inbounds/%d/confirm/' % inbound_id)
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(get_available_qty(Batch.objects.get(pk=batch_id)),
                         Decimal('7.000'))


class RoleTodoCardTests(APITestCase):
    """按角色的待办卡片：不同岗位必须看到不同的卡片集合。"""

    def setUp(self):
        from apps.core.models import Role

        self.wh_role = Role.objects.create(code='WAREHOUSE', name='仓管员')
        self.qc_role = Role.objects.create(code='INSPECTOR', name='质检员')
        User = get_user_model()
        self.wh_user = User.objects.create_user('wh_t', password='x')
        self.wh_user.roles.add(self.wh_role)
        self.qc_user = User.objects.create_user('qc_t', password='x')
        self.qc_user.roles.add(self.qc_role)
        self.wh_client = auth_client(self.wh_user)
        self.qc_client = auth_client(self.qc_user)

    def _cards(self, client):
        resp = client.get('/api/v1/analytics/dashboard/')
        self.assertEqual(resp.status_code, 200)
        return resp.json()['data']['todo']

    def test_warehouse_sees_warehouse_cards_only(self):
        todo = self._cards(self.wh_client)
        keys = [c['key'] for c in todo['cards']]
        self.assertIn('inv_out_draft', keys)
        self.assertNotIn('qc_pending', keys)
        self.assertEqual(todo['role_codes'], ['WAREHOUSE'])

    def test_inspector_sees_quality_cards_only(self):
        todo = self._cards(self.qc_client)
        keys = [c['key'] for c in todo['cards']]
        self.assertIn('qc_pending', keys)
        self.assertNotIn('inv_out_draft', keys)

    def test_every_card_has_count_and_path(self):
        """每张卡都必须带数量与跳转路径，否则前端点了会跳空。"""
        todo = self._cards(self.wh_client)
        self.assertTrue(todo['cards'])
        for c in todo['cards']:
            self.assertIsInstance(c['count'], int)
            self.assertTrue(c['path'].startswith('/'))
            self.assertIn(c['level'], ('info', 'warning', 'danger'))

    def test_superuser_gets_capped_list(self):
        """超管合并 7 个角色，卡片必须被裁剪，不能糊满屏。"""
        boss = get_user_model().objects.create_superuser(
            'boss_t', password='x')
        todo = self._cards(auth_client(boss))
        self.assertLessEqual(todo['card_total'], 12)
        for c in todo['cards']:
            self.assertGreater(c['count'], 0)
