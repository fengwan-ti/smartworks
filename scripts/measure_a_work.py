# -*- coding: utf-8 -*-
"""统计 A（组长/平台与集成）负责部分的真实代码量。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'

A_BACKEND = [
    ('apps/core/models.py', 'core 数据模型'),
    ('apps/core/views.py', 'core 视图'),
    ('apps/core/serializers.py', 'core 序列化器'),
    ('apps/core/services.py', 'core 服务（菜单树/日志）'),
    ('apps/core/exceptions.py', '统一异常与错误码'),
    ('apps/core/pagination.py', '统一分页'),
    ('apps/core/permissions.py', '接口级权限'),
    ('apps/core/scopes.py', '数据范围'),
    ('apps/core/optimistic.py', '乐观锁'),
    ('apps/core/urls.py', 'core 路由'),
    ('apps/masterdata/models.py', '主数据模型'),
    ('apps/masterdata/views.py', '主数据视图'),
    ('apps/masterdata/serializers.py', '主数据序列化器'),
    ('apps/masterdata/constants.py', '工位常量（单一来源）'),
    ('apps/analytics/views.py', '看板聚合'),
    ('apps/planning/models.py', '员工技能模型'),
    ('apps/planning/views.py', '员工技能视图'),
    ('apps/planning/serializers.py', '员工技能序列化器'),
    ('algorithms/scheduling/path/graph.py', '路网与 Dijkstra'),
    ('algorithms/scheduling/path/planner.py', '多停靠点规划'),
    ('algorithms/scheduling/path/__init__.py', '算法包导出'),
]

A_COMMANDS = [
    'apps/core/management/commands/init_core.py',
    'apps/core/management/commands/init_demo.py',
    'apps/core/management/commands/seed_roles.py',
    'apps/core/management/commands/check_schema.py',
]

A_TESTS = [
    'apps/core/tests/test_unified_response.py',
    'apps/core/tests/test_permissions.py',
    'apps/core/tests/test_scopes.py',
    'apps/core/tests/test_interface_permission.py',
    'apps/core/tests/test_optimistic_lock.py',
    'apps/core/tests/test_new_endpoints.py',
    'algorithms/scheduling/path/tests/test_path_planning.py',
]

A_FRONTEND = [
    'views/dashboard/index.vue',
    'views/login/index.vue',
    'views/logistics/PathPlanner.vue',
    'views/planning/EmployeeSkill.vue',
    'views/system/UserList.vue',
    'views/system/RoleList.vue',
    'views/system/MenuList.vue',
    'views/system/DictList.vue',
    'views/system/LogList.vue',
    'views/system/NotificationList.vue',
    'components/BaseTable.vue',
    'components/SearchForm.vue',
    'components/DictSelect.vue',
    'components/NodePicker.vue',
    'composables/usePolling.js',
    'utils/request.js',
    'utils/dict.js',
    'utils/format.js',
    'api/core.js',
    'api/masterdata.js',
    'api/logistics.js',
    'api/planning.js',
    'router/index.js',
]

A_SCRIPTS = ['scripts/' + f for f in (
    '0-环境自检.bat', '1-安装依赖.bat', '2-初始化数据库.bat', '3-启动系统.bat',
    '4-提交并推送.bat', '5-停止系统.bat', '6-安装视觉与预测依赖.bat',
    '7-重载菜单与字典.bat')]

A_SCRIPTS_PY = ['scripts/' + f for f in (
    'env_check.py', 'install_all.py', 'db_init.py', 'start_system.py',
    'stop_system.py', 'git_sync.py', 'baseline_teacher.py',
    'task3_experiment.py', 'verify_seven_tasks.py', 'scan_missing_deps.py',
    'insert_screenshots.py')]


def loc(rel, base=ROOT):
    p = os.path.join(base, rel.replace('/', os.sep))
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8', errors='replace') as f:
        return sum(1 for _ in f)


def report(title, items, base=ROOT):
    total = 0
    rows = []
    for rel, label in items:
        n = loc(rel, base)
        if n is None:
            rows.append((label, rel, '  —'))
        else:
            total += n
            rows.append((label, rel, '%4d' % n))
    print('  ' + title)
    for label, rel, n in rows:
        print('    %-22s %-52s %s 行' % (label, rel, n))
    print('    %-22s %-52s %4d 行' % ('小计', '', total))
    print()
    return total


print('=' * 90)
print('  A（组长 / 平台与集成）负责部分的代码量')
print('=' * 90)
print()

BE = os.path.join(ROOT, 'backend')
t1 = report('一、后端 A 代码', A_BACKEND, base=BE)
t2 = report('二、管理命令', [(c, os.path.basename(c)) for c in A_COMMANDS], base=BE)
t3 = report('三、测试', [(t, os.path.basename(t)) for t in A_TESTS], base=BE)

FE = os.path.join(ROOT, 'frontend', 'src')
t4 = report('四、前端 A 代码', [(f, f) for f in A_FRONTEND], base=FE)
t5 = report('五、双击脚本（bat）', [(s, os.path.basename(s)) for s in A_SCRIPTS])
t6 = report('六、脚本（py）', [(s, os.path.basename(s)) for s in A_SCRIPTS_PY])

print('=' * 90)
print('  合计：%d 行（后端 %d / 命令 %d / 测试 %d / 前端 %d / bat %d / py %d）'
      % (t1 + t2 + t3 + t4 + t5 + t6, t1, t2, t3, t4, t5, t6))
print('=' * 90)

# 测试用例数
print()
print('  测试用例数（按文件统计 def test_）:')
total_cases = 0
for t in A_TESTS:
    p = os.path.join(ROOT, 'backend', t.replace('/', os.sep))
    if not os.path.exists(p):
        continue
    with open(p, encoding='utf-8') as f:
        n = sum(1 for line in f if line.strip().startswith('def test_'))
    total_cases += n
    print('    %-52s %2d 个' % (os.path.basename(t), n))
print('    %-52s %2d 个' % ('合计', total_cases))
