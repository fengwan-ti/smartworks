# -*- coding: utf-8 -*-
"""让「成品入库」不必先手动建批次（修正版，锚点按真实文件内容）。"""
import io
import os

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'
P = os.path.join(ROOT, 'backend', 'apps', 'inventory', 'serializers_finished.py')
s = io.open(P, encoding='utf-8').read()

if '_ensure_finished_batch' in s:
    print('  已改过，跳过')
    raise SystemExit(0)

OLD_IMPORT = (
    "from rest_framework import serializers\n"
    "\n"
    "from apps.inventory.models_finished import FinishedInbound, Shipment, ShipmentItem\n"
    "from apps.inventory.services_finished import batch_available_qty"
)
NEW_IMPORT = (
    "from django.utils import timezone\n"
    "from rest_framework import serializers\n"
    "\n"
    "from apps.inventory.models_finished import FinishedInbound, Shipment, ShipmentItem\n"
    "from apps.inventory.models_warehouse import Batch\n"
    "from apps.inventory.services_finished import batch_available_qty\n"
    "\n"
    "\n"
    "def _ensure_finished_batch(product, work_order_code=''):\n"
    "    \"\"\"按工单取/建成品批次。\n"
    "\n"
    "    为什么放在序列化器而不是完工逻辑里：\n"
    "      完工在 planning/production（B、C 的代码），跨过去改会让依赖更绕。\n"
    "      入库单是成品批次的第一个真实使用者，在这里兜底最省事；\n"
    "      同一工单重复入库会复用同一批次，不会每次新建一堆。\n"
    "    \"\"\"\n"
    "    code = (work_order_code or '').strip()\n"
    "    batch_no = ('FG-%s' % code) if code else (\n"
    "        'FG-%s-%s' % (product.code,\n"
    "                      timezone.localdate().strftime('%Y%m%d')))\n"
    "    batch, _ = Batch.objects.get_or_create(\n"
    "        batch_no=batch_no,\n"
    "        defaults={\n"
    "            'product': product,\n"
    "            'source_type': 'production',\n"
    "            'in_date': timezone.localdate(),\n"
    "            'qty': 0,\n"
    "            'remark': '工单完工自动生成的成品批次',\n"
    "        },\n"
    "    )\n"
    "    return batch"
)
assert OLD_IMPORT in s, 'import 段锚点未找到'
s = s.replace(OLD_IMPORT, NEW_IMPORT, 1)

OLD_FIELD = (
    "    batch_no = serializers.CharField(source='batch.batch_no', read_only=True)\n"
    "    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)"
)
NEW_FIELD = (
    "    batch_no = serializers.CharField(source='batch.batch_no', read_only=True)\n"
    "    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)\n"
    "    # 可选：不传就按工单自动生成成品批次（见 _ensure_finished_batch）\n"
    "    batch = serializers.PrimaryKeyRelatedField(\n"
    "        queryset=Batch.objects.all(), required=False, allow_null=True)"
)
assert OLD_FIELD in s, 'batch 字段锚点未找到'
s = s.replace(OLD_FIELD, NEW_FIELD, 1)

OLD_VALIDATE = (
    "    def validate(self, attrs):\n"
    "        \"\"\"批次必须属于这张单上的产品，否则是填错了（报 14104）。\"\"\""
)
NEW_VALIDATE = (
    "    def create(self, validated_data):\n"
    "        \"\"\"建单：没给批次就按工单生成成品批次。\"\"\"\n"
    "        if not validated_data.get('batch'):\n"
    "            validated_data['batch'] = _ensure_finished_batch(\n"
    "                validated_data['product'],\n"
    "                validated_data.get('work_order_code', ''))\n"
    "        return super().create(validated_data)\n"
    "\n"
    "    def validate(self, attrs):\n"
    "        \"\"\"批次必须属于这张单上的产品，否则是填错了（报 14104）。\"\"\""
)
assert OLD_VALIDATE in s, 'validate 锚点未找到'
s = s.replace(OLD_VALIDATE, NEW_VALIDATE, 1)

io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
compile(s, P, 'exec')
print('  已改：batch 可选 + create() 自动生成成品批次')
