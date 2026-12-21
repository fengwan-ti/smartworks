# -*- coding: utf-8 -*-
"""统计《软件测试报告 v2.0》要用的全部真实数字。

原则：报告里的每个数字都必须能从这里复现，不凭记忆写。
"""
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'
BE = os.path.join(ROOT, 'backend')
sys.path.insert(0, BE)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django                                                      # noqa: E402
django.setup()

from django.apps import apps                                        # noqa: E402
from django.urls import get_resolver                               # noqa: E402
from django.db import connection                                   # noqa: E402

OUT = {'apps': [], 'models': 0, 'tables': 0, 'routes': 0,
       'tests': {}, 'files': {}, 'loc': {}}

# ---------- 1. 应用与模型 ----------
IGNORE = {'admin', 'auth', 'authtoken', 'contenttypes', 'sessions', 'messages',
          'staticfiles', 'simple_history'}
for app in apps.get_app_configs():
    if app.label in IGNORE:
        continue
    models = [m for m in app.get_models()
              if not m.__name__.startswith('Historical')]
    OUT['apps'].append((app.label, app.verbose_name if hasattr(app, 'verbose_name')
                        else app.label, len(models)))
    OUT['models'] += len(models)

# ---------- 2. 数据库表 ----------
with connection.cursor() as cur:
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'")
    tables = [r[0] for r in cur.fetchall()]
OUT['tables'] = len(tables)
OUT['historical'] = len([t for t in tables if '_historical' in t])

# ---------- 3. 路由 ----------
def count_routes(patterns, prefix=''):
    n = 0
    for p in patterns:
        if hasattr(p, 'url_patterns'):
            n += count_routes(p.url_patterns, prefix + str(p.pattern))
        else:
            n += 1
    return n

OUT['routes'] = count_routes(get_resolver().url_patterns)

# ---------- 4. 测试用例（按应用） ----------
total_tests = 0
for root, dirs, files in os.walk(BE):
    if '__pycache__' in root:
        continue
    for f in files:
        if not (f.startswith('test_') and f.endswith('.py')):
            continue
        p = os.path.join(root, f)
        text = io.open(p, encoding='utf-8', errors='replace').read()
        n = len(re.findall(r'^\s+def test_\w+', text, re.M))
        if n == 0:
            continue
        total_tests += n
        rel = os.path.relpath(p, BE).replace('\\', '/')
        app = rel.split('/')[1] if rel.startswith('apps/') else (
            'algorithms' if rel.startswith('algorithms/') else 'other')
        OUT['tests'].setdefault(app, []).append((rel, n))
OUT['test_total'] = total_tests

# ---------- 5. 代码量 ----------
def loc(path):
    try:
        return sum(1 for _ in io.open(path, encoding='utf-8', errors='replace'))
    except Exception:                                              # noqa: BLE001
        return 0

py = 0
n_py = 0
for root, dirs, files in os.walk(BE):
    dirs[:] = [d for d in dirs if d != '__pycache__']
    for f in files:
        if f.endswith('.py'):
            py += loc(os.path.join(root, f))
            n_py += 1
fe = 0
n_fe = 0
for root, dirs, files in os.walk(os.path.join(ROOT, 'frontend', 'src')):
    dirs[:] = [d for d in dirs if d not in ('node_modules', 'dist')]
    for f in files:
        if f.endswith(('.vue', '.js')):
            fe += loc(os.path.join(root, f))
            n_fe += 1
OUT['loc'] = {'py': py, 'py_files': n_py, 'fe': fe, 'fe_files': n_fe}

print('=' * 76)
print('  软件测试报告 v2.0 取材：全部真实数字')
print('=' * 76)
print('  应用 %d 个 / 模型 %d 个 / 数据库表 %d 张（含历史表 %d 张）'
      % (len(OUT['apps']), OUT['models'], OUT['tables'], OUT['historical']))
print('  API 路由 %d 条' % OUT['routes'])
print('  测试用例 %d 个' % OUT['test_total'])
print('  代码量：后端 %d 行 / %d 文件；前端 %d 行 / %d 文件'
      % (py, n_py, fe, n_fe))
print()
print('  应用清单：')
for label, name, n in OUT['apps']:
    print('    %-12s %-14s %d 个模型' % (label, name, n))
print()
print('  测试分布：')
for app in sorted(OUT['tests']):
    items = OUT['tests'][app]
    s = sum(x[1] for x in items)
    print('    %-12s %3d 个（%d 个文件）' % (app, s, len(items)))
    for rel, n in sorted(items):
        print('        %-58s %2d' % (rel, n))

with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'test_report_facts.json'), 'w',
             encoding='utf-8', newline='\n') as fh:
    json.dump(OUT, fh, ensure_ascii=False, indent=1)
print()
print('  已存 facts -> build/test_report_facts.json')
