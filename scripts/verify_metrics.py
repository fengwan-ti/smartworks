# -*- coding: utf-8 -*-
"""一条命令跑出全部对外指标（M2「数字可信」的执行工具）。

为什么需要它：
  我们有 5 份文档 + PPT 在引用数字，改一次代码就可能让某个数字过时。
  以前靠人记，结果文档里同时存在 281/244/165 三个测试数、−62.8% 与约 −62%、
  「六分类」与「二分类」两套说法。这个脚本把「权威数字」变成可执行的，
  文档里的数必须和它一致。

用法：
    cd backend
    ..\\.venv\\Scripts\\python.exe ..\\scripts\\verify_metrics.py
    ..\\.venv\\Scripts\\python.exe ..\\scripts\\verify_metrics.py --json > metrics.json
"""
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BE = os.path.join(ROOT, 'backend')
FE = os.path.join(ROOT, 'frontend', 'src')
sys.path.insert(0, BE)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django                                                      # noqa: E402
django.setup()

from django.apps import apps                                        # noqa: E402
from django.db import connection                                    # noqa: E402
from django.urls import URLResolver, get_resolver                    # noqa: E402

M = {}


def section(title):
    print()
    print('=' * 72)
    print('  ' + title)
    print('=' * 72)


# ---------------------------------------------------------------- 规模
section('一、规模（代码现场统计）')
IGNORE = {'admin', 'auth', 'authtoken', 'contenttypes', 'sessions',
          'messages', 'staticfiles', 'rest_framework', 'corsheaders',
          'django_filters', 'drf_spectacular', 'import_export'}
models = [m for app in apps.get_app_configs() if app.label not in IGNORE
          for m in app.get_models() if not m.__name__.startswith('Historical')]
M['models'] = len(models)

with connection.cursor() as cur:
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'")
    tables = [r[0] for r in cur.fetchall()]
M['tables'] = len(tables)
M['tables_historical'] = len([t for t in tables if '_historical' in t])


def walk(patterns, prefix=''):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from walk(p.url_patterns, prefix + str(p.pattern))
        else:
            yield prefix + str(p.pattern)


paths = sorted({p for p in walk(get_resolver().url_patterns)
                if p.startswith('api/v1/')})
M['api_paths'] = len(paths)
ACTION = ('release', 'complete', 'cancel', 'assign', 'run', 'apply', 'confirm',
          'start', 'charge', 'scan', 'ack', 'close', 'dispatch', 'from-',
          'import', 'simulate', 'options', 'check-', 'revoke', 'activate',
          'preview', 'build', 'forward', 'reverse', 'health', 'matrix',
          'shortest-path', 'workload', 'board', 'by-type', 'due', 'record',
          'compute', 'tool-life')
M['api_actions'] = len([p for p in paths if any(h in p for h in ACTION)])

# 页面与路由
routes = set()
for fname in ('index.js', 'routes-c.js'):
    p = os.path.join(FE, 'router', fname)
    if os.path.exists(p):
        txt = io.open(p, encoding='utf-8').read()
        routes |= {m.group(1) for m in re.finditer(r"path:\s*'([^']+)'", txt)
                   if not m.group(1).startswith(':')}
M['routes'] = len(routes)

vm = os.path.join(FE, 'views')
M['vue_files'] = sum(1 for r, d, fs in os.walk(vm) for f in fs if f.endswith('.vue'))

py_loc = py_files = 0
for r, d, fs in os.walk(BE):
    d[:] = [x for x in d if x != '__pycache__']
    for f in fs:
        if f.endswith('.py'):
            py_files += 1
            py_loc += sum(1 for _ in io.open(os.path.join(r, f), encoding='utf-8',
                                             errors='replace'))
fe_loc = fe_files = 0
for r, d, fs in os.walk(FE):
    d[:] = [x for x in d if x not in ('node_modules', 'dist')]
    for f in fs:
        if f.endswith(('.vue', '.js')):
            fe_files += 1
            fe_loc += sum(1 for _ in io.open(os.path.join(r, f), encoding='utf-8',
                                             errors='replace'))
M['backend_loc'] = py_loc
M['backend_files'] = py_files
M['frontend_loc'] = fe_loc
M['frontend_files'] = fe_files

print('  数据模型 / 表      : %d / %d（含历史表 %d）'
      % (M['models'], M['tables'], M['tables_historical']))
print('  业务接口 / 动作接口 : %d / %d' % (M['api_paths'], M['api_actions']))
print('  路由 / vue 文件     : %d / %d' % (M['routes'], M['vue_files']))
print('  后端代码            : %d 行 / %d 文件' % (M['backend_loc'], M['backend_files']))
print('  前端代码            : %d 行 / %d 文件' % (M['frontend_loc'], M['frontend_files']))

# ---------------------------------------------------------------- 测试
section('二、测试（pytest 为准）')
test_files = 0
test_cases = 0
for r, d, fs in os.walk(BE):
    d[:] = [x for x in d if x != '__pycache__']
    for f in fs:
        if f.startswith('test_') and f.endswith('.py'):
            test_files += 1
            txt = io.open(os.path.join(r, f), encoding='utf-8',
                          errors='replace').read()
            test_cases += len(re.findall(r'^\s+def test_\w+', txt, re.M))
M['test_files'] = test_files
M['test_cases_source'] = test_cases
print('  测试文件 %d 个，源码里 def test_ 共 %d 个' % (test_files, test_cases))
print('  **实跑数以 pytest 输出为准**，本脚本不跑测试（跑一次约 2 分钟）：')
print('      ..\\.venv\\Scripts\\python.exe -m pytest -o addopts="" -q')
M['test_run_hint'] = 'pytest -o addopts="" -q'

# ---------------------------------------------------------------- 规范
section('三、字段规范（调用 check_schema）')
try:
    from django.core.management import call_command
    buf = io.StringIO()
    try:
        call_command('check_schema', stdout=buf)
        ok = True
    except SystemExit:
        ok = False
    text = buf.getvalue()
    n_models = re.search(r'检查模型数[：:]\s*(\d+)', text)
    M['schema_ok'] = ok and '没有发现违规' in text
    M['schema_models'] = int(n_models.group(1)) if n_models else None
    print('  检查模型 %s 个，%s' % (M['schema_models'],
                                '0 违规' if M['schema_ok'] else '**有违规**'))
except Exception as e:                                             # noqa: BLE001
    print('  调用失败:', e)
    M['schema_ok'] = None

# ---------------------------------------------------------------- 算法指标
section('四、七项任务指标（能实算的实算，其余标注出处）')

# 任务 3：路径规划（实算）
try:
    import time
    from apps.algorithms.scheduling.path import (build_adjacency,
                                                 build_distance_matrix,
                                                 find_shortest_path)
    from apps.logistics.models import RoadEdge, RoadNode

    nodes = [{'code': n.code, 'x': n.x, 'y': n.y, 'type': n.node_type}
             for n in RoadNode.objects.filter(is_active=True)]
    edges = [{'from': e.from_node.code, 'to': e.to_node.code,
              'distance': float(e.distance),
              'is_bidirectional': e.is_bidirectional}
             for e in RoadEdge.objects.filter(is_active=True).select_related(
                 'from_node', 'to_node')]
    if nodes:
        t0 = time.perf_counter()
        mat = build_distance_matrix(nodes, edges)
        ms = (time.perf_counter() - t0) * 1000
        cells = sum(len(r) for r in mat['matrix'])
        seg = find_shortest_path(nodes, edges, 'N004', 'N029')
        M['task3'] = {'nodes': len(nodes), 'edges': len(edges),
                      'cells': cells, 'matrix_ms': round(ms, 2),
                      'n004_n029_mm': seg['distance'],
                      'n004_n029_hops': seg['hops']}
        print('  任务 3 路网 %d 节点 / %d 边，全对全 %d 格 **%.2f ms**'
              % (len(nodes), len(edges), cells, ms))
        print('         N004→N029 = %d mm（%.2f m，%d 节点）'
              % (seg['distance'], seg['distance'] / 1000, seg['hops']))
    else:
        print('  任务 3：路网为空，跳过')
except Exception as e:                                             # noqa: BLE001
    print('  任务 3 计算失败:', str(e)[:80])

# 任务 4/5：视觉（跑一张真实样图）
try:
    import glob
    import numpy as np
    import cv2
    from algorithms.vision.defect import detect_defect

    samples = sorted(glob.glob(os.path.join(ROOT, 'data', 'samples', '*.jpg')))
    if samples:
        okn = 0
        confs = []
        times = []
        for p in samples:
            # 注意：cv2.imread 在含中文的路径上会静默返回 None，必须用 imdecode
            img = cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            t0 = time.perf_counter()
            r = detect_defect(img)
            times.append((time.perf_counter() - t0) * 1000)
            if r.get('result_label') == 'defect':
                okn += 1
            confs.append(float(r.get('confidence') or 0))
        M['task4'] = {'samples': len(samples), 'detected': okn,
                      'conf_min': round(min(confs), 3),
                      'conf_max': round(max(confs), 3),
                      'ms_min': round(min(times), 1), 'ms_max': round(max(times), 1)}
        print('  任务 4 样图 %d 张，判为缺陷 %d 张，置信度 %.3f~%.3f，用时 %.0f~%.0f ms'
              % (len(samples), okn, min(confs), max(confs), min(times), max(times)))
        print('         **注意：6 张全是缺陷图，没有 OK 图 → 误报率无法用样图证明**')
    else:
        print('  任务 4：data/samples 为空，跳过')
except Exception as e:                                             # noqa: BLE001
    print('  任务 4 计算失败:', str(e)[:80])

# 其余任务的指标来自各自实验文件/交付单，脚本只校验「文档是否一致」
M['metrics_from_docs'] = {
    'agv_makespan': '约 −62%（866.7~878.7 s → 327.1 s）',
    'schedule_cpsat': '171 h → 118.25 h（−30.8%）；候选版复测 OPTIMAL，目标=下界=7095000',
    'agv_cpsat': '候选版复测（6 单）：与贪心同分 327.1 s / 89434 mm（历史 −17.8% 未复现）',
    'forecast_mape': '单产品最优 2.49%；六产品均值 3.66%→3.22%',
    'vision_t4': '二分类 acc 87.16% / F1 0.9167 / 漏检 3.86%',
    'vision_t5': 'recall@IoU0.5 = 0.11',
    'oee': '整体 67.4%（A 93.6 / P 74.9 / Q 96.0）',
    'cnn_attempt': 'acc 88.92%，漏检 9.74%，不采用',
}
print()
print('  以下指标来自各人实验记录，脚本只做「口径登记」，不改数字：')
for k, v in M['metrics_from_docs'].items():
    print('    %-16s %s' % (k, v))

# ---------------------------------------------------------------- 输出
section('汇总')
print('  这份输出就是「权威数字」。文档、PPT、答辩口径与它不一致的，一律按它改。')
if '--json' in sys.argv:
    sys.stdout.write(json.dumps(M, ensure_ascii=False, indent=1) + '\n')
else:
    print()
    print('  加 --json 可输出机器可读版本，便于和文档做自动比对。')
