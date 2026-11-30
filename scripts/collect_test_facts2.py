# -*- coding: utf-8 -*-
"""补充统计：只算 /api/v1/ 的业务路由 + 用 Django 自己的发现器数测试数。

为什么要单独算：
  1. 路由总数 737 把 django.contrib.admin、auth、schema、docs 全算进去了，
     对外应报「业务接口」数量 —— 只数 /api/v1/ 下的叶子路径。
  2. 正则数 def test_ 会多算（基类里的辅助方法、重复定义的类），
     Django 实跑是 165 个，所以用 DiscoverRunner 亲自构建一次 suite 来数。
"""
import io
import json
import os
import sys
import unittest

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'
BE = os.path.join(ROOT, 'backend')
sys.path.insert(0, BE)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django                                                      # noqa: E402
django.setup()

from django.urls import URLPattern, URLResolver, get_resolver       # noqa: E402


def walk(patterns, prefix=''):
    """递归展开，返回 [(完整路径, 是否叶子)]。"""
    out = []
    for p in patterns:
        if isinstance(p, URLResolver):
            out.extend(walk(p.url_patterns, prefix + str(p.pattern)))
        else:
            out.append(prefix + str(p.pattern))
    return out


all_paths = walk(get_resolver().url_patterns)
api_v1 = sorted({p for p in all_paths if p.startswith('api/v1/')})
# 去掉 drf-spectacular 的文档路由，它们不是业务接口
doc_paths = [p for p in api_v1 if any(k in p for k in
                                      ('schema', 'docs/', 'swagger', 'redoc'))]
biz = [p for p in api_v1 if p not in doc_paths]

print('=' * 76)
print('  业务接口与测试数（口径修正后）')
print('=' * 76)
print('  resolver 展开的全部路径 : %d' % len(all_paths))
print('  /api/v1/ 下的路径       : %d' % len(api_v1))
print('  其中文档路由（剔除）     : %d  %s' % (len(doc_paths), doc_paths))
print('  **业务接口（报告用这个）** : %d' % len(biz))
print()

# 按应用分组的接口数
group = {}
for p in biz:
    seg = p.split('/')
    key = seg[2] if len(seg) > 2 else 'root'
    group[key] = group.get(key, 0) + 1
print('  按应用分布：')
for k in sorted(group):
    print('    %-12s %d' % (k, group[k]))
print()

# ---------- 用 Django 自己的发现器数测试 ----------
from django.test.utils import get_runner                           # noqa: E402
from django.conf import settings                                   # noqa: E402

runner_cls = get_runner(settings)
runner = runner_cls(verbosity=0, interactive=False)
suite = runner.build_suite(None)


def count_tests(s):
    n = 0
    for item in s:
        if isinstance(item, unittest.TestSuite):
            n += count_tests(item)
        else:
            n += 1
    return n


total = count_tests(suite)
print('  Django 实际发现的测试数：%d' % total)
print()

# 按测试类所属模块分组
from collections import defaultdict                                  # noqa: E402
by_mod = defaultdict(int)


def walk_cases(s):
    for item in s:
        if isinstance(item, unittest.TestSuite):
            walk_cases(item)
        else:
            mod = getattr(item, '__class__', None)
            name = item.__class__.__module__ if hasattr(item, '__class__') else '?'
            by_mod[name] += 1


walk_cases(suite)
print('  按模块分布（Django 口径）：')
for mod in sorted(by_mod):
    print('    %-62s %3d' % (mod, by_mod[mod]))

facts_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'test_report_facts.json')
data = {}
if os.path.exists(facts_path):
    data = json.load(io.open(facts_path, encoding='utf-8'))
data['biz_routes'] = len(biz)
data['biz_routes_by_app'] = group
data['api_v1_paths'] = len(api_v1)
data['tests_django_total'] = total
data['tests_by_module'] = dict(by_mod)
json.dump(data, io.open(facts_path, 'w', encoding='utf-8', newline='\n'),
          ensure_ascii=False, indent=1)
print()
print('  已更新 facts json')
