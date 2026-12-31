# -*- coding: utf-8 -*-
"""检查「数据库菜单路径」与「前端路由」是否一一对应。

为什么需要：
  菜单和路由是两个地方维护的字符串。任何一边改名，点进去就 404，
  而且不报错 —— 只是白屏。这类问题在合并分支时最容易出现（我们已经有 3 处疑似）。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

# 2026-12-14（D）：原来写死在 A 的桌面上，换台机器直接 import 失败（看起来像脚本坏了）。
# 改成按脚本位置推仓库根，谁跑都一样。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BE = os.path.join(ROOT, 'backend')
FE = os.path.join(ROOT, 'frontend', 'src', 'router')
sys.path.insert(0, BE)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django                                                      # noqa: E402
django.setup()

from apps.core.models import Menu                                   # noqa: E402

# ---------- 1. 从路由文件里收集 path ----------
router_paths = set()
for fname in ('index.js', 'routes-c.js'):
    p = os.path.join(FE, fname)
    if not os.path.exists(p):
        continue
    text = io.open(p, encoding='utf-8').read()
    for m in re.finditer(r"path:\s*'([^']+)'", text):
        raw = m.group(1)
        if not raw or raw.startswith(':') or raw == '/':
            continue
        router_paths.add('/' + raw.lstrip('/'))

# routes-c.js 里有 path: STATUS_TAKING 这种变量，单独把常量定义抓出来
p = os.path.join(FE, 'routes-c.js')
if os.path.exists(p):
    text = io.open(p, encoding='utf-8').read()
    for m in re.finditer(r"const\s+(\w+)\s*=\s*'([^']+)'", text):
        if m.group(1).isupper() or 'STATUS' in m.group(1):
            router_paths.add('/' + m.group(2).lstrip('/'))

# ---------- 2. 数据库菜单 ----------
menus = list(Menu.objects.exclude(path='').exclude(path__isnull=True)
             .values('code', 'name', 'path', 'menu_type', 'is_active'))

print('=' * 78)
print('  菜单 ↔ 路由 一致性检查')
print('=' * 78)
print('  菜单有路径的条目: %d' % len(menus))
print('  路由注册的路径  : %d' % len(router_paths))
print()

dead = []
for m in menus:
    path = m['path']
    # 目录型菜单（menu_type='dir'）点一下只是展开子菜单，不跳页面，不算失效
    if m.get('menu_type') == 'dir':
        continue
    if path in ('/dashboard',):
        continue
    if path not in router_paths:
        dead.append(m)

print('  ① 叶子菜单指向了没有路由的路径（点进去会 404）: %d 条' % len(dead))
for m in sorted(dead, key=lambda x: x['path']):
    print('     %-18s %-14s %-30s active=%s'
          % (m['code'], m['name'], m['path'], m['is_active']))

# 反向：有路由但没菜单（不进侧边栏是正常的，比如个人中心、移动报工）
menu_paths = {m['path'] for m in menus}
orphan = sorted(p for p in router_paths
                if p not in menu_paths and not p.startswith('/:'))
print()
print('  ② 有路由但没有菜单（正常情况：不进侧边栏）: %d 条' % len(orphan))
for p in orphan:
    print('     ' + p)

# ③ 同一功能两个路径（疑似重复页面）
print()
print('  ③ 疑似「同一功能两套路径」:')
pairs = [
    ('/production/trace', '/production/traceability', '批次追溯'),
    ('/inventory/stock-taking', '/inventory/stock-takings', '库存盘点'),
    ('/inventory/ledger', '/inventory/stock', '库存台账'),
    ('/production/mobile-report', '/mobile/report', '移动报工'),
]
for a, b, name in pairs:
    ia = a in menu_paths or a in router_paths
    ib = b in menu_paths or b in router_paths
    if ia and ib:
        print('     %-8s %-30s (菜单:%s 路由:%s)  /  %-30s (菜单:%s 路由:%s)'
              % (name, a, 'Y' if a in menu_paths else '-', 'Y' if a in router_paths else '-',
                 b, 'Y' if b in menu_paths else '-', 'Y' if b in router_paths else '-'))
