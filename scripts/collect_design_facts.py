# -*- coding: utf-8 -*-
"""采集《软件详细设计报告》需要的结构数据。

输出 build/design_facts.json：
  models  每个应用的模型与字段（名/类型/可空/外键指向）
  states  关键状态字段的取值与中文
  actions 动作类接口（路径里带动词的，比如 /release/ /assign/）
  deps    应用之间的 import 依赖
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'
BE = os.path.join(ROOT, 'backend')
sys.path.insert(0, BE)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django                                                      # noqa: E402
django.setup()

from django.apps import apps                                        # noqa: E402
from django.urls import URLResolver, get_resolver                    # noqa: E402

IGNORE = {'admin', 'auth', 'authtoken', 'contenttypes', 'sessions',
          'messages', 'staticfiles'}
BIZ_APPS = ['core', 'masterdata', 'process', 'order', 'planning', 'inventory',
            'production', 'quality', 'equipment', 'logistics', 'analytics',
            'integration']

OUT = {'models': {}, 'states': {}, 'actions': [], 'deps': {}}

# ---------- 1. 模型与字段 ----------
for label in BIZ_APPS:
    try:
        cfg = apps.get_app_config(label)
    except LookupError:
        continue
    items = []
    for m in cfg.get_models():
        if m.__name__.startswith('Historical'):
            continue
        fields = []
        for f in m._meta.get_fields():
            if not hasattr(f, 'attname'):
                continue
            t = type(f).__name__
            extra = ''
            if f.is_relation and f.related_model is not None:
                extra = ' -> %s' % f.related_model._meta.label
            fields.append({
                'name': f.name, 'type': t, 'null': bool(getattr(f, 'null', False)),
                'rel': extra,
                'choices': [c[0] for c in getattr(f, 'choices', None) or []],
            })
        items.append({'name': m.__name__, 'table': m._meta.db_table,
                      'fields': fields,
                      'exempt': list(getattr(m, 'schema_exempt', ()) or ())})
    OUT['models'][label] = items

# ---------- 2. 状态字段 ----------
for label in BIZ_APPS:
    try:
        cfg = apps.get_app_config(label)
    except LookupError:
        continue
    for m in cfg.get_models():
        if m.__name__.startswith('Historical'):
            continue
        for f in m._meta.get_fields():
            ch = getattr(f, 'choices', None)
            if not ch:
                continue
            if f.name in ('status', 'state', 'level', 'result', 'task_type',
                          'biz_type', 'source_type', 'category', 'menu_type'):
                OUT['states'].setdefault(
                    '%s.%s' % (label, m.__name__), {})[f.name] = [
                    {'value': c[0], 'label': c[1]} for c in ch]

# ---------- 3. 动作类接口 ----------
ACTION_HINTS = ('release', 'complete', 'cancel', 'assign', 'run', 'apply',
                'confirm', 'start', 'charge', 'scan', 'ack', 'close',
                'dispatch', 'from-', 'import', 'simulate', 'fix', 'options',
                'check-', 'revoke', 'activate', 'preview', 'build', 'forward',
                'reverse', 'health', 'matrix', 'shortest-path', 'workload',
                'board', 'by-type', 'snapshot', 'trade', 'export', 'due',
                'record', 'rebuild', 'seed')


def walk(patterns, prefix=''):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from walk(p.url_patterns, prefix + str(p.pattern))
        else:
            yield prefix + str(p.pattern)


paths = sorted({p for p in walk(get_resolver().url_patterns)
                if p.startswith('api/v1/')})
for p in paths:
    if any(h in p for h in ACTION_HINTS):
        seg = p.split('/')
        OUT['actions'].append({'app': seg[2] if len(seg) > 2 else '',
                               'path': p})

# ---------- 4. 应用依赖 ----------
for label in BIZ_APPS:
    d = os.path.join(BE, 'apps', label)
    if not os.path.isdir(d):
        continue
    deps = set()
    for root, dirs, files in os.walk(d):
        if '__pycache__' in root:
            continue
        for f in files:
            if not f.endswith('.py'):
                continue
            text = io.open(os.path.join(root, f), encoding='utf-8',
                           errors='replace').read()
            for m in re.finditer(r'from apps\.(\w+)', text):
                if m.group(1) not in (label, 'core') or label != 'core':
                    if m.group(1) != label:
                        deps.add(m.group(1))
    OUT['deps'][label] = sorted(deps)

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'design_facts.json')
json.dump(OUT, io.open(out_path, 'w', encoding='utf-8', newline='\n'),
          ensure_ascii=False, indent=1)

print('  模型 %d 个' % sum(len(v) for v in OUT['models'].values()))
for label in BIZ_APPS:
    n = len(OUT['models'].get(label, []))
    if n:
        print('    %-12s %d 个模型' % (label, n))
print('  状态字段组 %d 组' % len(OUT['states']))
print('  动作类接口 %d 条' % len(OUT['actions']))
print('  依赖：')
for k, v in OUT['deps'].items():
    if v:
        print('    %-12s -> %s' % (k, ', '.join(v)))
print()
print('  已保存 -> build/design_facts.json')
