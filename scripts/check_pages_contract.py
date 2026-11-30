# -*- coding: utf-8 -*-
"""8 个新页面的接口契约自检。

为什么要有这一步：
  页面写完不能只在编辑器里看语法。真正会翻车的是「页面调的接口和实际返回形状不一致」，
  例如 options 接口返回 {"count","results"} 而页面当成数组用，表格就会空。
  这里把每个页面要用到的接口全部打一遍，校验状态码与关键字段。

检查项：
  1. 列表接口 200，且 data 里有 results / count
  2. 下拉接口 200，且能拿到数组（数组本身或 results 都算）
  3. 动作接口存在（用错方法打，返回 405 而不是 404 就说明路由存在）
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

cli = Client(SERVER_NAME='127.0.0.1')
tok, _ = Token.objects.get_or_create(
    user=User.objects.filter(username='admin').first())
A = {'HTTP_AUTHORIZATION': 'Token ' + tok.key}

FAILED = []
OK = []


def get(name, url):
    r = cli.get(url, **A)
    body = r.content.decode('utf-8', errors='replace')
    try:
        d = json.loads(body)
    except Exception:                                              # noqa: BLE001
        FAILED.append((name, url, r.status_code, '返回不是 JSON'))
        return None
    if r.status_code != 200 or d.get('code') != 0:
        FAILED.append((name, url, r.status_code, (d.get('message') or '')[:60]))
        return None
    return d.get('data')


def expect_list(name, url, key=None):
    """列表接口：要有 results + count；给了 key 还要检查每行的字段。"""
    data = get(name, url)
    if data is None:
        return
    if not isinstance(data, dict) or 'results' not in data:
        FAILED.append((name, url, '形状', '不是分页结构'))
        return
    rows = data['results']
    if not rows:
        FAILED.append((name, url, '-', '没有演示数据，页面会是空表'))
        return
    if key and key not in rows[0]:
        FAILED.append((name, url, '字段', '缺少 %s' % key))
        return
    OK.append('%s（%d 条）' % (name, data.get('count')))


def expect_array(name, url):
    """下拉接口：数组本身或 {results} 都要能取到数组。"""
    data = get(name, url)
    if data is None:
        return
    arr = data if isinstance(data, list) else data.get('results')
    if not isinstance(arr, list):
        FAILED.append((name, url, '形状', '取不到数组'))
        return
    if not arr:
        FAILED.append((name, url, '-', '下拉为空'))
        return
    OK.append('%s（%d 项）' % (name, len(arr)))


def expect_action(name, url, method='get'):
    """动作接口：用错方法打，405 说明存在，404 说明路径写错。"""
    r = cli.get(url, **A) if method == 'get' else cli.post(url, data='{}',
                                                          content_type='application/json', **A)
    if r.status_code == 404:
        FAILED.append((name, url, 404, '路由不存在（前端 api 路径写错了？）'))
    else:
        OK.append('%s（存在，错方法返回 %s）' % (name, r.status_code))


print('=' * 80)
print('  8 个新页面的接口契约自检')
print('=' * 80)

# 1 物料管理
expect_list('物料·列表', '/api/v1/masterdata/materials/?page_size=5', 'code')
# 2 车间工位
expect_list('工位·列表', '/api/v1/masterdata/workstations/?page_size=5', 'agv_load_point')
expect_list('车间·下拉用列表', '/api/v1/masterdata/workshops/?page_size=50', 'name')
# 3 设备台账
expect_list('设备·列表', '/api/v1/equipment/equipments/?page_size=5', 'capabilities')
d = get('工序类型·下拉', '/api/v1/equipment/step-types/')
if d is not None:
    arr = d if isinstance(d, list) else d.get('step_types')
    if not isinstance(arr, list) or not arr:
        FAILED.append(('工序类型·下拉', 'step-types', '形状', '取不到 step_types 数组'))
    else:
        # 这个接口不是数组而是 {step_types: [...]}，页面必须按这个形状取
        OK.append('工序类型·下拉（%d 项，形状是 {step_types:[...]}）' % len(arr))
# 4 OEE
d = get('OEE·设备概览', '/api/v1/equipment/monitor/overview/')
if d is not None:
    if 'equipments' not in d or 'summary' not in d:
        FAILED.append(('OEE·设备概览', 'overview', '字段', '缺 equipments/summary'))
    else:
        OK.append('OEE·设备概览（%d 台设备）' % len(d['equipments']))
expect_list('OEE·报工列表', '/api/v1/production/reports/?page_size=5', 'good_qty')
# 5 AGV 台账
expect_list('AGV·列表', '/api/v1/logistics/agvs/?page_size=5', 'battery')
expect_action('AGV·充电动作', '/api/v1/logistics/agvs/1/charge/')
# 6 搬运任务
expect_list('搬运任务·列表', '/api/v1/logistics/transport-tasks/?page_size=5', 'from_node_code')
expect_action('搬运任务·派车动作', '/api/v1/logistics/transport-tasks/1/assign/')
expect_action('搬运任务·状态动作', '/api/v1/logistics/transport-tasks/1/status/')
# 7 成品入库
expect_list('成品入库·列表', '/api/v1/inventory/finished-inbounds/?page_size=5', 'batch_no')
expect_array('成品仓·下拉', '/api/v1/inventory/warehouses/options/')
expect_array('产品·下拉', '/api/v1/masterdata/products/options/')
expect_action('成品入库·确认动作', '/api/v1/inventory/finished-inbounds/1/confirm/')
# 8 库龄分析
d = get('库龄·统计', '/api/v1/inventory/stock-aging/')
if d is not None:
    if 'buckets' not in d or 'items' not in d:
        FAILED.append(('库龄·统计', 'stock-aging', '字段', '缺 buckets/items'))
    else:
        OK.append('库龄·统计（%d 个桶 / %d 个批次）'
                  % (len(d['buckets']), len(d.get('items') or [])))

print()
for line in OK:
    print('  OK   ' + line)
if FAILED:
    print()
    for name, url, code, msg in FAILED:
        print('  FAIL %-18s %-4s %s' % (name, code, msg))
        print('       %s' % url)
print()
print('=' * 80)
print('  通过 %d 项，失败 %d 项' % (len(OK), len(FAILED)))
print('=' * 80)
