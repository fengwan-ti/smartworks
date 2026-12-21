# -*- coding: utf-8 -*-
"""给原料建期初库存：让「按 BOM 领料」能真的跑通。

为什么需要：
  领料补成真实现（BOM 展开 + 批次分配）之后，第一张工单就报
  「物料 40Cr 合金钢（MT-40CR）库存不足，还缺 164.16」。
  不是算法错，是演示库只有 3 个批次、数量根本不够支撑一张 40 件的工单。
  演示时如果领料失败，后面整条链（报工→入库→发货→追溯）全断。

做法：
  每个原材料建一个期初批次（2000 单位），走统一入口 write_stock_transaction
  写一条 inbound 流水 —— 不直接 INSERT 流水，保证库存台账能对上。

幂等：已有足量结余就跳过。
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.inventory.models_warehouse import Batch, Warehouse
from apps.inventory.services import get_available_qty, write_stock_transaction
from apps.masterdata.models import Material

SEED_QTY = Decimal('2000')
RAW_CODES = ('WH01',)


class Command(BaseCommand):
    help = '给全部原材料建期初库存（2000 单位/物料），让按 BOM 领料可跑通'

    def add_arguments(self, parser):
        parser.add_argument('--qty', type=str, default=str(SEED_QTY),
                            help='每个物料的期初数量，默认 2000')

    def handle(self, *args, **options):
        qty = Decimal(options['qty'])
        raw = Warehouse.objects.filter(code__in=RAW_CODES).first() \
            or Warehouse.objects.first()
        if raw is None:
            self.stdout.write(self.style.ERROR('  [失败] 没有任何仓库，先跑 init_demo'))
            return

        self.stdout.write('  原料仓：%s（%s）' % (raw.code, raw.name))
        self.stdout.write('  目标期初数量：每物料 %s' % qty)
        self.stdout.write('')

        created = 0
        topped = 0
        for m in Material.objects.filter(is_active=True).order_by('code'):
            batch_no = 'B-SEED-%s' % m.code.replace('-', '')
            batch = Batch.objects.filter(batch_no=batch_no).first()
            if batch is None:
                batch = Batch.objects.create(
                    batch_no=batch_no,
                    material=m,
                    source_type='purchase',
                    in_date=timezone.localdate().replace(month=1, day=1),
                    qty=qty,
                    remark='演示期初库存（seed_stock）',
                )
                created += 1

            have = get_available_qty(batch)
            gap = qty - Decimal(str(have))
            if gap > 0:
                write_stock_transaction(
                    batch, 'inbound', gap, warehouse=raw,
                    ref_doc='SEED-STOCK', remark='演示期初入库')
                topped += 1
                self.stdout.write('  %-10s %-14s 补入 %8s  现有 %8s'
                                  % (m.code, m.name, gap, get_available_qty(batch)))
            else:
                self.stdout.write('  %-10s %-14s 已有 %8s，跳过'
                                  % (m.code, m.name, have))

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            '  完成：新建批次 %d 个，补流水 %d 条' % (created, topped)))
        self.stdout.write('  下一步：双击 3-启动系统.bat，然后跑一张工单的领料')
