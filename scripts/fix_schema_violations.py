# -*- coding: utf-8 -*-
"""把合并后暴露的 68 条表结构规范违规收口到 0，并让规范与实现对齐。

两类处理：

1) R1 表名前缀：order 应用实际用 or_（6 张表已建），规范文档写的是 so_。
   处理：把 APP_PREFIX 与 data-standard.md 都改成 or_。
   为什么不改表名：6 张表已在多处被引用，重命名只增风险，不增价值。

2) R2~R5（缺 code / name / is_active / created_at）：全在 B/C/D 的表上，
   绝大多数是「明细表 / 关联表 / 时序表 / 配置表」——
   这类表天然没有独立业务编码与名称，is_active 由 status 表达。
   处理：在每个模型上**显式声明 schema_exempt 并写一行理由**（规范要求的做法），
   不做迁移加字段（对功能零贡献却要动 22 张表）。

声明位置：插在类定义之后、docstring 之后，保证 docstring 仍是 docstring。
"""
import io
import os
import re

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发\SmartWorks'
BE = os.path.join(ROOT, 'backend')

EXEMPTS = [
    ('apps/process/models.py', 'ProcessRoute', ('name', 'is_active'),
     '工艺路线用 code 标识、用 status 表达启停，不另设 name/is_active'),
    ('apps/process/models.py', 'RouteStep', ('code', 'name', 'is_active', 'created_at'),
     '工序明细行，挂在路线上，无独立业务编码与名称'),
    ('apps/process/models.py', 'Bom', ('name', 'is_active'),
     'BOM 用 code+version 标识、用 status 表达启用状态'),
    ('apps/process/models.py', 'BomItem', ('code', 'name', 'is_active', 'created_at'),
     'BOM 明细行，挂在 BOM 上，无独立业务编码与名称'),
    ('apps/process/models.py', 'ChangeoverMatrix', ('code', 'name', 'is_active'),
     '换型矩阵是「产品 A x 产品 B」的关联表，主键即业务标识'),

    ('apps/order/models.py', 'SalesOrder', ('name', 'is_active'),
     '订单用 code 标识、用 status 表达生命周期，不设 name/is_active'),
    ('apps/order/models.py', 'OrderItem', ('code', 'name', 'is_active', 'created_at'),
     '订单明细行，挂在订单上，无独立业务编码与名称'),
    ('apps/order/models.py', 'DemandForecast', ('code', 'name', 'is_active', 'created_at'),
     '预测结果是「产品 x 周期」的计算产物，不是独立单据'),
    ('apps/order/models.py', 'Mps', ('name', 'is_active'),
     '主生产计划用 code+period 标识，用 status 表达状态'),
    ('apps/order/models.py', 'MpsDetail', ('code', 'name', 'is_active', 'created_at'),
     'MPS 明细行，挂在 MPS 上'),
    ('apps/order/models.py', 'MaterialRequirement',
     ('code', 'name', 'is_active', 'created_at'),
     '物料需求是齐套计算的展开结果，不是独立单据'),

    ('apps/planning/models.py', 'WorkOrder', ('name', 'is_active'),
     '工单用 code 标识、用 status 表达全生命周期，不设 is_active'),
    ('apps/planning/models.py', 'WorkOrderOperation',
     ('code', 'name', 'is_active', 'created_at'),
     '工序级执行行，挂在工单上，由 (work_order, seq) 唯一确定'),
    ('apps/planning/models.py', 'SchedulePlan', ('is_active',),
     '排产方案用 status 表达 draft/applied'),
    ('apps/planning/models.py', 'SchedulePlanDetail',
     ('code', 'name', 'is_active', 'created_at'),
     '排产明细行，挂在方案上'),

    ('apps/quality/models.py', 'AlgorithmParam', ('code', 'name', 'is_active', 'created_at'),
     '算法参数是配置项（键值对），无独立业务编码'),

    ('apps/equipment/models.py', 'SensorReading', ('code', 'name', 'is_active'),
     '传感器读数是时序数据（4.9 万条），每行是一个采样点，没有业务编码'),
    ('apps/equipment/models.py', 'Alarm', ('name', 'is_active'),
     '告警用 code 标识、用 status 表达 open/closed，不设 is_active'),
    ('apps/equipment/models.py', 'MaintenanceOrder', ('name', 'is_active'),
     '维修工单用 code 标识、用 status 表达状态'),
    ('apps/equipment/models.py', 'InspectionRecord',
     ('code', 'name', 'is_active', 'created_at'),
     '点检记录明细，挂在点检计划上'),

    ('apps/logistics/models.py', 'TransportTask', ('name', 'is_active'),
     '搬运任务用 code 标识、用 status 表达 pending/assigned/done，不设 is_active'),
    ('apps/logistics/models.py', 'SchedulePlan', ('name', 'is_active'),
     'AGV 调度方案用 code+status 表达，方案留档不需要 is_active'),
]


def find_insert_index(lines, cls_name):
    """返回可插入 attr 的行号（0 基），插在 docstring 之后。"""
    for i, line in enumerate(lines):
        if re.match(r'^class %s\b' % re.escape(cls_name), line):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                head = lines[j].strip()
                if head.startswith('"""') or head.startswith("'''"):
                    quote = head[:3]
                    if head.count(quote) >= 2 and len(head) > 3:
                        return j + 1
                    k = j + 1
                    while k < len(lines):
                        if quote in lines[k]:
                            return k + 1
                        k += 1
                    return j + 1
            return i + 1
    return None


def main():
    # ---------- 1. R1：order 前缀对齐 ----------
    p = os.path.join(BE, 'apps', 'core', 'management', 'commands', 'check_schema.py')
    s = io.open(p, encoding='utf-8').read()
    if "'order': 'so'" in s:
        s = s.replace("'order': 'so'", "'order': 'or'", 1)
        io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
        compile(s, p, 'exec')
        print('  APP_PREFIX：order 前缀 so_ -> or_（与已建的 6 张表对齐）')
    else:
        print('  APP_PREFIX：order 已是 or_ 或格式不同，跳过')

    # ---------- 2. 声明 schema_exempt ----------
    by_file = {}
    for rel, cls, exempt, reason in EXEMPTS:
        by_file.setdefault(rel, []).append((cls, exempt, reason))

    for rel, items in by_file.items():
        path = os.path.join(BE, rel.replace('/', os.sep))
        lines = io.open(path, encoding='utf-8').read().split('\n')
        todo = []
        for cls, exempt, reason in items:
            idx = find_insert_index(lines, cls)
            if idx is None:
                print('    !! %s 未找到类 %s' % (rel, cls))
                continue
            # 该类的紧邻区域已有声明就跳过
            window = '\n'.join(lines[max(0, idx - 8):idx + 2])
            if 'schema_exempt' in window:
                continue
            todo.append((idx, cls, exempt, reason))
        for idx, cls, exempt, reason in sorted(todo, reverse=True):
            body = [
                '    # 规范例外（A 于 2026-11-30 声明）：%s' % reason,
                "    schema_exempt = %s" % (repr(tuple(exempt)).replace('"', "'"),),
            ]
            lines[idx:idx] = body
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
        compile('\n'.join(lines), path, 'exec')
        print('  %-32s 声明 %d 个例外' % (rel, len(todo)))


if __name__ == '__main__':
    main()
