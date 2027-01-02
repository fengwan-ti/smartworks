# -*- coding: utf-8 -*-
"""需求追溯矩阵 v1.0 → v1.1：按候选版合入后的实测更新 4 处证据 + 2 条状态 + 按模块统计。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from openpyxl import load_workbook                                # noqa: E402

BASE = r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
SRC = os.path.join(BASE, '需求追溯矩阵-v1.0.xlsx')
DST = os.path.join(BASE, '需求追溯矩阵-v1.1.xlsx')

wb = load_workbook(SRC, data_only=False)
ws = wb['需求追溯矩阵']

# 按「编号」定位行，不写死行号（以后插行不会错）
rows = {}
for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
    if row[0].value:
        rows[str(row[0].value).strip()] = row[0].row

updates = {
    'REQ-M04-03': {'I': '预测与 MAPE 已完成；置信区间未输出；自动选模/加权集成已上线'
                        '（6 产品×8 周实测 31.7 s / 16.8 s，等待超时 180 s）'},
    'REQ-M04-04': {'I': 'MAPE 2.49%（单产品最优）；六产品均值 3.66%→3.22%；'
                        '自动选模/加权集成已上线；拟合 ConvergenceWarning 待 B 复核'},
    'REQ-M05-01': {'I': 'CP-SAT 已上线：规则 171.0 h → CP-SAT 118.25 h（−30.85%），'
                        'OPTIMAL（目标=下界）'},
    'REQ-M05-02': {'I': '换型矩阵参与排序；CP-SAT 换型 4~5 次（重复试验浮动，规则版 7 次）'},
    'REQ-M06-07': {'F': '完成',
                   'I': '缺料预警接口 /inventory/stock/shortage/ 已交付（含库存周转接口）；'
                        '定时预警任务与提醒入口列为后续项'},
    'REQ-M08-08': {'I': '二分类（有缺陷/无缺陷）：acc 87.16% / F1 0.9167 / 漏检 3.86%'
                        '（1800 张 NEU-DET，历史实验值）；6 张样图全判 defect；'
                        '无 OK 图→误报率无法证明'},
    'REQ-M10-08': {'F': '完成',
                   'H': '/equipment/oee/summary/、/equipment/oee-records/、/equipment/status-logs/',
                   'I': '三率齐全（A/P/Q），整体 OEE 67.4%（A 93.6 / P 74.9 / Q 96.0）；'
                        'P>1 只告警不截断；产量按工序设备归集，缺失保留估算并标 qty_source'},
    'REQ-M11-05': {'I': '约 −62%（866.7~878.7 s → 327.1 s）；6 单贪心与 CP-SAT 同分'
                        '（327.1 s / 89434 mm），择优保留贪心'},
    'REQ-M11-06': {'I': '841 格约 1.5 ms（D 1.56 / 本机 1.49）；与暴力枚举 5/5 一致；'
                        'Dijkstra 与 A* 结果一致；N004→N029 46.00 m / 8 节点'},
    'REQ-M11-07': {'G': '/logistics/path、/logistics/agv-map',
                   'H': 'SVG 可视化 + AgvMap 页面',
                   'I': '真实坐标 + 悬停放大 + 双向联动；新增 AGV 地图与回放（装卸停留 120 s）'},
}

changed = 0
for rid, fields in updates.items():
    r = rows.get(rid)
    if not r:
        print('  ** 找不到', rid)
        continue
    for col, val in fields.items():
        cell = ws['%s%d' % (col, r)]
        old = cell.value
        if old != val:
            cell.value = val
            changed += 1
            print('  %s %s%d: %r → %r' % (rid, col, r, str(old)[:28], str(val)[:40]))

# 按模块统计（静态数值，没有公式）
ws2 = wb['按模块统计']
for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row):
    mod = row[0].value
    if mod == 'M06':
        row[3].value = 5   # 完成
        row[4].value = 2   # 部分完成
        row[6].value = round(5 / 8 * 100, 1)
        print('  M06 统计: 完成 5 / 部分 2 / 完成率 %.1f' % row[6].value)
    elif mod == 'M10':
        row[3].value = 7
        row[4].value = 1
        row[6].value = 70.0
        print('  M10 统计: 完成 7 / 部分 1 / 完成率 70.0')
    elif mod == '合计':
        row[2].value = 93
        row[3].value = 61
        row[4].value = 23
        row[5].value = 9
        row[6].value = round(61 / 93 * 100, 1)
        print('  合计: 93 条 / 完成 61 / 部分 23 / 未做 9 / 完成率 %.1f' % row[6].value)

wb.save(DST)
print('  已保存', DST, '（%.1f KB）' % (os.path.getsize(DST) / 1024))
print('  共改单元格:', changed)
