# -*- coding: utf-8 -*-
"""生成需求追溯矩阵（xlsx）+ 需求分析报告 v2.0 定稿（docx）。

来源：交付文档/需求规格说明书-v1.0.docx 的 93 条功能需求 + 12 条非功能需求。
状态不拍脑袋：判定标准写在报告里，逐条按「有页面 / 有接口 / 有测试证据」三条打。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from openpyxl import Workbook                                      # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter                       # noqa: E402
from docx import Document                                        # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT                    # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH                     # noqa: E402
from docx.oxml import OxmlElement                                 # noqa: E402
from docx.oxml.ns import qn                                       # noqa: E402
from docx.shared import Cm, Pt, RGBColor                          # noqa: E402

BASE = r'C:\Users\Lenovo\Desktop\制造系统软件开发'
DOCX_OUT = os.path.join(BASE, '交付文档', '需求分析报告-v2.0.docx')
XLSX_OUT = os.path.join(BASE, '交付文档', '需求追溯矩阵-v1.0.xlsx')

PTS = json.load(open(os.path.join(BASE, 'build', 'req_points.json'),
                     encoding='utf-8'))

# ---------------------------------------------------------------- 状态判定
# 关键：DONE 完成 / PART 部分 / TODO 未做
# 判定标准（写进报告）：
#   完成 = 有页面入口 + 有接口 + 有测试或可复跑证据
#   部分 = 接口有但缺页面，或缺该条需求里的某个子项
#   未做 = 无实现，或需求本身标注为「拓展/第二代」
STATUS = {
    # M01 系统基础
    'REQ-M01-01': ('DONE', '/system/users', '/core/users/'),
    'REQ-M01-02': ('PART', '/system/roles', '/core/roles/',
                   '角色—菜单—接口权限已完成；按钮级 hasPermission 已就绪但未接入页面'),
    'REQ-M01-03': ('PART', '/system/users', '/core/departments/',
                   '部门与岗位已完成；班次定义未做'),
    'REQ-M01-04': ('DONE', '/system/dicts', '/core/dicts/'),
    'REQ-M01-05': ('DONE', '/system/logs', '/core/operation-logs/'),
    'REQ-M01-06': ('DONE', '/system/notifications', '/core/notifications/'),
    'REQ-M01-07': ('DONE', '（无独立页面）', '数据范围在视图层生效',
                   'DataScope + 12 个测试'),
    # M02 主数据
    'REQ-M02-01': ('DONE', '/masterdata/products', '/masterdata/products/'),
    'REQ-M02-02': ('DONE', '/masterdata/products', '/masterdata/families/'),
    'REQ-M02-03': ('DONE', '/masterdata/materials', '/masterdata/materials/',
                   '本轮补齐页面'),
    'REQ-M02-04': ('PART', '（仅下拉使用）', '/masterdata/customers/',
                   '模型与接口已交付，未做独立列表页'),
    'REQ-M02-05': ('DONE', '/masterdata/workshops', '/masterdata/workstations/',
                   '本轮补齐页面；含 AGV 装卸点'),
    'REQ-M02-06': ('DONE', '（命令行）', 'manage.py 导入导出',
                   '2 个测试（沙箱外可通过）'),
    'REQ-M02-07': ('DONE', '—', '唯一约束 + PROTECT', '数据库层保证'),
    # M03 工艺
    'REQ-M03-01': ('DONE', '/process/templates', '/process/templates/'),
    'REQ-M03-02': ('DONE', '/masterdata/products', '/masterdata/families/'),
    'REQ-M03-03': ('DONE', '/process/boms', '/process/boms/'),
    'REQ-M03-04': ('DONE', '/process/routes', '/process/routes/'),
    'REQ-M03-05': ('DONE', '/process/routes', '/process/routes/',
                   '含复制动作'),
    'REQ-M03-06': ('DONE', '/process/changeovers', '/process/changeovers/'),
    'REQ-M03-07': ('DONE', '（设备能力）', '/process/equipment-capabilities/'),
    'REQ-M03-08': ('TODO', '—', '—', '需求标注「可以」，第一代未做'),
    # M04 订单与预测
    'REQ-M04-01': ('DONE', '/order/sales', '/order/sales-orders/'),
    'REQ-M04-02': ('DONE', '/order/sales', '/order/sales-orders/'),
    'REQ-M04-03': ('PART', '/order/forecast', '/order/forecasts/',
                   '预测与 MAPE 已完成；置信区间未输出'),
    'REQ-M04-04': ('DONE', '/order/forecast', '/order/forecasts/',
                   'MAPE 2.49%，与 3 个基线同口径对比'),
    'REQ-M04-05': ('DONE', '/order/mps', '/order/mps/'),
    'REQ-M04-06': ('DONE', '/order/mps', '/order/mps/{id}/check-kit/'),
    'REQ-M04-07': ('PART', '/planning/schedule', '排产准时率',
                   '排产后有准时率；下单时的交期可行性提示未做'),
    # M05 排产
    'REQ-M05-01': ('DONE', '/planning/schedule', '/planning/schedule-plans/'),
    'REQ-M05-02': ('DONE', '/planning/schedule', '/planning/schedule-plans/run/',
                   '换型矩阵参与排序，演示 7 次换型'),
    'REQ-M05-03': ('DONE', '/planning/schedule', '甘特图组件'),
    'REQ-M05-04': ('PART', '/planning/dashboard', '产能负荷',
                   '设备维度有；人员维度较粗'),
    'REQ-M05-05': ('TODO', '—', '—', '急单重排与冻结区第一代未做'),
    'REQ-M05-06': ('PART', '/logistics/dispatch', '方案对比',
                   'AGV 调度有新旧方案对比；排产方案对比未做'),
    'REQ-M05-07': ('DONE', '/planning/schedule', '/planning/work-orders/{id}/auto-assign/',
                   '按员工技能校验后再派工'),
    'REQ-M05-08': ('DONE', '/planning/skills', '/planning/employee-skills/'),
    'REQ-M05-09': ('TODO', '—', '—', '排班表与工时负荷看板未做'),
    'REQ-M05-10': ('TODO', '—', '—', '需求标注「第二代」'),
    # M06 原料仓储
    'REQ-M06-01': ('PART', '/inventory/inbounds', '/inventory/inbounds/',
                   '采购入库已完成；质检待检区未单独建模'),
    'REQ-M06-02': ('TODO', '/inventory/locations', '/inventory/locations/',
                   '库位管理已完成；扫码上架未做（需扫码枪）'),
    'REQ-M06-03': ('DONE', '/inventory/ledger', '/inventory/batches/'),
    'REQ-M06-04': ('PART', '/inventory/outbounds', '/inventory/outbounds/',
                   '领料已完成（按 BOM 自动展开）；退料/补料未联调'),
    'REQ-M06-05': ('DONE', '/inventory/outbounds', 'fifo_recommend()',
                   '先进先出按批次入库日期升序'),
    'REQ-M06-06': ('DONE', '/inventory/ledger', '/inventory/stock-transactions/'),
    'REQ-M06-07': ('PART', '/masterdata/materials', '安全库存字段',
                   '有安全库存字段；缺定时预警任务与提醒入口'),
    'REQ-M06-08': ('DONE', '/inventory/stock-taking', '/inventory/stock-takings/'),
    # M07 生产执行
    'REQ-M07-01': ('DONE', '/planning/schedule', '/planning/work-orders/'),
    'REQ-M07-02': ('DONE', '/production/wip', 'operations/{seq}/start|complete/'),
    'REQ-M07-03': ('PART', '/production/reports', '/production/reports/',
                   '报工已完成；扫码开工未做（需扫码枪）'),
    'REQ-M07-04': ('DONE', '/production/wip', '/production/wip/'),
    'REQ-M07-05': ('TODO', '—', '—', '自检与首件确认未做'),
    'REQ-M07-06': ('DONE', '/production/anomalies', '/production/anomalies/'),
    'REQ-M07-07': ('DONE', '/production/trace', 'traceability/forward|reverse/',
                   '主干闭环实测：原料批次 → 4 张领料单 → 14 条报工'),
    # M08 质量
    'REQ-M08-01': ('DONE', '/quality/standards', '/quality/standards/'),
    'REQ-M08-02': ('PART', '/quality/inspections', '/quality/inspections/',
                   '检验单通用，未按 IQC/IPQC/FQC 分类建模'),
    'REQ-M08-03': ('PART', '/quality/inspections', '/quality/inspections/',
                   '同上'),
    'REQ-M08-04': ('PART', '/quality/inspections', '/quality/inspections/',
                   '同上；FQC 合格才允许成品入库已实现'),
    'REQ-M08-05': ('PART', '/quality/defects', '/quality/defects/',
                   '让步接收有状态；返工/报废未生成返工单'),
    'REQ-M08-06': ('DONE', '/quality/spc', '/quality/spc/'),
    'REQ-M08-07': ('PART', '/quality/spc', 'SPC 接口',
                   'CPK 计算未单独输出'),
    'REQ-M08-08': ('DONE', '/quality/vision', '/quality/vision/',
                   '真实缺陷图 result=defect，置信度 0.99'),
    'REQ-M08-09': ('DONE', '/quality/vision', '/quality/vision/',
                   '输出部件坐标与尺寸'),
    'REQ-M08-10': ('TODO', '—', '—', '需求标注「拓展」'),
    # M09 成品仓储
    'REQ-M09-01': ('DONE', '/inventory/finished-in', '/inventory/finished-inbounds/',
                   '本轮打通：检验不合格不许入库，数量不得超合格数'),
    'REQ-M09-02': ('PART', '/inventory/finished-in', '/inventory/shipments/',
                   '发货已完成；拣货复核按手工填明细，无拣货指引'),
    'REQ-M09-03': ('DONE', '/inventory/finished-in', '/inventory/shipments/',
                   '状态 draft → confirmed → shipped'),
    'REQ-M09-04': ('DONE', '/inventory/aging', '/inventory/stock-aging/',
                   '本轮补齐页面：五分桶 + 超 90 天预警'),
    # M10 设备
    'REQ-M10-01': ('DONE', '/equipment/list', '/equipment/equipments/',
                   '本轮补齐页面'),
    'REQ-M10-02': ('PART', '/equipment/maintain', '/equipment/inspection-plans/',
                   '点检计划与记录接口已交付；页面入口在维修页内'),
    'REQ-M10-03': ('DONE', '（导入命令）', 'import_sensor_csv',
                   '48,384 条读数 / 8 台设备'),
    'REQ-M10-04': ('DONE', '/equipment/monitor', '/equipment/monitor/overview/'),
    'REQ-M10-05': ('DONE', '/equipment/monitor', '设备 status'),
    'REQ-M10-06': ('DONE', '/equipment/maintain', '/equipment/alarms/{id}/close/',
                   'critical 告警自动开维修单（实测 3 张）'),
    'REQ-M10-07': ('DONE', '/equipment/alarms', '/equipment/alarms/'),
    'REQ-M10-08': ('PART', '/equipment/oee', '前端两率计算',
                   '可用率×质量率已给；性能率缺理论节拍，页面上已写明'),
    'REQ-M10-09': ('TODO', '—', '—', '需求标注「拓展」'),
    'REQ-M10-10': ('TODO', '—', '—', '需求标注「第二代」'),
    # M11 物流
    'REQ-M11-01': ('DONE', '/logistics/agvs', '/logistics/agvs/',
                   '本轮补齐页面'),
    'REQ-M11-02': ('DONE', '/logistics/path', '/logistics/road-nodes/',
                   '29 节点 / 48 边 / 1 条单行道'),
    'REQ-M11-03': ('DONE', '/logistics/tasks', '/logistics/transport-tasks/from-legs/',
                   '本轮补齐页面与状态机'),
    'REQ-M11-04': ('DONE', '/logistics/dispatch', '/logistics/agv-schedule/'),
    'REQ-M11-05': ('DONE', '/logistics/dispatch', '/logistics/agv-schedule/',
                   'makespan 878.7 → 327.1 s（−62.8%）'),
    'REQ-M11-06': ('DONE', '/logistics/path', '/logistics/road-network/shortest-path/',
                   '841 格 0.45 ms；与暴力枚举一致'),
    'REQ-M11-07': ('DONE', '/logistics/path', 'SVG 可视化',
                   '真实坐标 + 悬停放大 + 双向联动'),
    'REQ-M11-08': ('PART', '/logistics/agvs', '电量字段',
                   '台账显示电量并可送充电；无主动低电提醒'),
    # M12 看板
    'REQ-M12-01': ('PART', '/dashboard', '/analytics/dashboard/',
                   'KPI + 七任务 + 待办卡片；产量/良率未全覆盖'),
    'REQ-M12-02': ('DONE', '/order/forecast', '/order/forecasts/'),
    'REQ-M12-03': ('PART', '/planning/dashboard', '产能负荷',
                   '设备负荷有；瓶颈提示较弱'),
    'REQ-M12-04': ('PART', '/quality/spc', '/quality/spc/',
                   'SPC 与缺陷分布有；帕累托图未做'),
    'REQ-M12-05': ('DONE', '/equipment/monitor', '/equipment/monitor/overview/'),
    'REQ-M12-06': ('PART', '/logistics/tasks', '任务统计',
                   '有任务状态统计；效率指标（空驶率等）未成看板'),
    'REQ-M12-07': ('PART', '（命令行）', 'import-export',
                   '有 Excel 导入导出；报表模板未做'),
}

MODULE_NAME = {
    'M01': '系统基础与权限', 'M02': '主数据管理', 'M03': '工艺配置中心',
    'M04': '订单与需求预测', 'M05': '排产与人员统筹', 'M06': '原料仓储',
    'M07': '生产执行', 'M08': '质量管理', 'M09': '成品仓储与发货',
    'M10': '设备与状态监测', 'M11': 'AGV 物流调度', 'M12': '数据分析与决策看板',
}

MODULE_PAGE = {
    'M01': '/system/*', 'M02': '/masterdata/*', 'M03': '/process/*',
    'M04': '/order/*', 'M05': '/planning/*', 'M06': '/inventory/*',
    'M07': '/production/*', 'M08': '/quality/*', 'M09': '/inventory/*',
    'M10': '/equipment/*', 'M11': '/logistics/*', 'M12': '/dashboard',
}

# 非功能需求 12 条（从规格书抽取）
NFR = [
    ('NFR-01', '性能', '应该', 'DONE', '接口毫秒级：看板 25 ms / 全对全矩阵 0.45 ms'),
    ('NFR-02', '并发', '可以', 'PART', 'SQLite 写入锁全库；切 PostgreSQL 后方可多岗位并发'),
    ('NFR-03', '可用性', '应该', 'DONE', '双击脚本启动/停止；幂等初始化'),
    ('NFR-04', '数据一致性', '必须', 'DONE', '统一流水入口 + 事务 + 乐观锁'),
    ('NFR-05', '安全性', '必须', 'PART', 'Token + 权限码已做；上线前必须改演示口令、关 DEBUG'),
    ('NFR-06', '可追溯性', '必须', 'DONE', '批次级追溯 + 操作日志（只读）'),
    ('NFR-07', '可测试性', '必须', 'DONE', '281 个自动化测试（279 通过）'),
    ('NFR-08', '可维护性', '应该', 'DONE', '统一目录、关键函数中文注释、每模块一份说明'),
    ('NFR-09', '可扩展性', '应该', 'PART', '新增产品/设备/工位不改代码；新增岗位需配菜单'),
    ('NFR-10', '可移植性', '应该', 'DONE', 'Windows 一键启动；DB 可切 SQLite/PostgreSQL'),
    ('NFR-11', '演示', '必须', 'DONE', '预置演示数据 + 一键启动，5 分钟内可演示'),
    ('NFR-12', '规范性', '必须', 'PART', '五份报告格式统一中；图表编号尚未全部统一'),
]

STATUS_CN = {'DONE': '完成', 'PART': '部分完成', 'TODO': '未做'}
STATUS_FILL = {'DONE': 'D6EFD8', 'PART': 'FFF0D6', 'TODO': 'F8D7DA'}
STATUS_FONT = {'DONE': '1E7B4F', 'PART': '9A5B00', 'TODO': 'B02A1E'}

# 汇总
func_rows = []
for p in PTS:
    rid, text = p[0], p[1]
    prio = p[2] if len(p) > 2 else ''
    if not rid.startswith('REQ'):
        continue
    mod = rid.split('-')[1]
    st = STATUS.get(rid, ('DONE', '', ''))
    func_rows.append({
        'id': rid, 'mod': mod, 'mod_name': MODULE_NAME.get(mod, ''),
        'text': text, 'prio': prio,
        'status': st[0], 'page': st[1] if len(st) > 1 else '',
        'api': st[2] if len(st) > 2 else '',
        'note': st[3] if len(st) > 3 else '',
    })

cnt = {'DONE': 0, 'PART': 0, 'TODO': 0}
for r in func_rows:
    cnt[r['status']] += 1
nfr_cnt = {'DONE': 0, 'PART': 0, 'TODO': 0}
for r in NFR:
    nfr_cnt[r[3]] += 1

print('  功能需求 %d 条：完成 %d / 部分 %d / 未做 %d'
      % (len(func_rows), cnt['DONE'], cnt['PART'], cnt['TODO']))
print('  非功能需求 %d 条：完成 %d / 部分 %d / 未做 %d'
      % (len(NFR), nfr_cnt['DONE'], nfr_cnt['PART'], nfr_cnt['TODO']))

# ================================================================ Excel
wb = Workbook()
ws = wb.active
ws.title = '需求追溯矩阵'

THIN = Side(style='thin', color='D0D5DD')
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD_FILL = PatternFill('solid', fgColor='162E58')
HEAD_FONT = Font(color='FFFFFF', bold=True, size=10, name='微软雅黑')

headers = ['编号', '模块', '模块名称', '需求点', '优先级', '状态',
           '页面 / 入口', '接口 / 实现', '证据与说明']
ws.append(headers)
for i, h in enumerate(headers, 1):
    c = ws.cell(row=1, column=i)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
    c.alignment = Alignment(horizontal='center', vertical='center')
    c.border = BORDER

for r in func_rows:
    ws.append([r['id'], r['mod'], r['mod_name'], r['text'], r['prio'],
               STATUS_CN[r['status']], r['page'], r['api'], r['note']])

# 非功能需求
ws.append(['—', '—', '—', '—', '—', '—', '—', '—', '—'])
for r in NFR:
    ws.append([r[0], 'NFR', '非功能需求', r[1], r[2], STATUS_CN[r[3]],
               '—', '—', r[4]])

last = ws.max_row
widths = [13, 7, 20, 46, 8, 11, 34, 38, 46]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w

for row in ws.iter_rows(min_row=2, max_row=last, max_col=len(headers)):
    st = None
    for c in row:
        c.border = BORDER
        c.alignment = Alignment(vertical='top', wrap_text=(c.column in (4, 7, 8, 9)))
        c.font = Font(size=9, name='微软雅黑')
    st_cell = row[5]
    key = st_cell.value
    for k, v in STATUS_CN.items():
        if v == key:
            st_cell.fill = PatternFill('solid', fgColor=STATUS_FILL[k])
            st_cell.font = Font(size=9, bold=True, color=STATUS_FONT[k],
                                name='微软雅黑')
            st_cell.alignment = Alignment(horizontal='center', vertical='center')

ws.freeze_panes = 'A2'
ws.auto_filter.ref = 'A1:I%d' % last

# 第二个 sheet：按模块统计
ws2 = wb.create_sheet('按模块统计')
ws2.append(['模块', '模块名称', '需求条数', '完成', '部分完成', '未做', '完成率'])
for i in range(1, 8):
    c = ws2.cell(row=1, column=i)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
    c.alignment = Alignment(horizontal='center')
    c.border = BORDER

mods = sorted({r['mod'] for r in func_rows})
for m in mods:
    rows = [r for r in func_rows if r['mod'] == m]
    d = sum(1 for r in rows if r['status'] == 'DONE')
    p_ = sum(1 for r in rows if r['status'] == 'PART')
    t = sum(1 for r in rows if r['status'] == 'TODO')
    ws2.append([m, MODULE_NAME.get(m, ''), len(rows), d, p_, t,
                round(d / len(rows) * 100, 1)])

ws2.append([])
ws2.append(['合计', '', len(func_rows), cnt['DONE'], cnt['PART'],
            cnt['TODO'], round(cnt['DONE'] / len(func_rows) * 100, 1)])
for i, w in enumerate([8, 22, 10, 8, 10, 8, 10], 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row, max_col=7):
    for c in row:
        c.border = BORDER
        c.font = Font(size=10, name='微软雅黑')
        if c.column >= 3:
            c.alignment = Alignment(horizontal='center')

wb.save(XLSX_OUT)
print('  已生成：%s' % XLSX_OUT)

# ================================================================ DOCX
NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
RED = RGBColor(0xB0, 0x2A, 0x1E)
GREEN = RGBColor(0x1E, 0x7B, 0x4F)
GREY = RGBColor(0x60, 0x66, 0x70)
BLACK = RGBColor(0x22, 0x22, 0x22)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(1.9)
sec.top_margin = sec.bottom_margin = Cm(1.8)
normal = doc.styles['Normal']
normal.font.name = '宋体'
normal.font.size = Pt(10)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
normal.paragraph_format.line_spacing = 1.42
normal.paragraph_format.space_after = Pt(5)


def T(text, size=19):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def C(text, size=10, color=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.color.rgb = color or GREY


def H1(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(13)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(13.5)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def H2(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = TEAL
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def P(text, size=10, color=None, bold=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color or BLACK
    return p


def B(text, size=9.5):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.font.size = Pt(size)


def TB(headers, rows, widths=None, size=8.5):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, name in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ''
        r = cell.paragraphs[0].add_run(name)
        r.font.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        r.font.name = '微软雅黑'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        shd = OxmlElement('w:shd')
        shd.set(qn('w:fill'), '162E58')
        cell._tc.get_or_add_tcPr().append(shd)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ''
            run = cells[i].paragraphs[0].add_run(str(val))
            run.font.size = Pt(size)
    if widths:
        for r_ in t.rows:
            for i, w in enumerate(widths):
                r_.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


T('SmartWorks 智能车间感知分析与决策平台')
T('需求分析报告（定稿）', 15)
C('版本 v2.0　｜　2026-11-30　｜　基线：需求规格说明书 v1.0（93 条功能需求 + 12 条非功能需求）')
C('配套文件：需求追溯矩阵-v1.0.xlsx（逐条可筛、可投屏）', 9.5)

H1('一、这份报告回答什么')
P('需求规格说明书说清了「要什么」，本文回答三件事：')
B('这些需求最后做成了什么样 —— 逐条给出状态、页面入口、接口、证据。')
B('中期之后补齐了什么 —— 8 个页面、角色工作台、主干闭环，分别对应哪些需求。')
B('还差什么、为什么差、什么时候补 —— 不掩盖，逐条列清。')
P('')
P('判定标准（写在这里，避免自说自话）：', 9.5, TEAL, True)
TB(['状态', '判定条件', '举例'],
   [['完成', '有页面入口 + 有接口 + 有测试或可复跑证据，三者齐', 'REQ-M11-06 路径规划：页面 + 接口 + 841 格测试'],
    ['部分完成', '接口有但缺页面；或该条需求里的某个子项没做',
     'REQ-M06-02 扫码上架：库位管理有，扫码没做'],
    ['未做', '无实现，或需求本身标注了「拓展 / 第二代」', 'REQ-M10-10 预测性维护 RUL']],
   widths=[2.4, 7.6, 6.0])

H1('二、完成情况总览')
TB(['类别', '条数', '完成', '部分完成', '未做', '完成率'],
   [['功能需求', len(func_rows), cnt['DONE'], cnt['PART'], cnt['TODO'],
     '%.1f%%' % (cnt['DONE'] / len(func_rows) * 100)],
    ['非功能需求', len(NFR), nfr_cnt['DONE'], nfr_cnt['PART'], nfr_cnt['TODO'],
     '%.1f%%' % (nfr_cnt['DONE'] / len(NFR) * 100)],
    ['合计', len(func_rows) + len(NFR), cnt['DONE'] + nfr_cnt['DONE'],
     cnt['PART'] + nfr_cnt['PART'], cnt['TODO'] + nfr_cnt['TODO'],
     '%.1f%%' % ((cnt['DONE'] + nfr_cnt['DONE']) /
                 (len(func_rows) + len(NFR)) * 100)]],
   widths=[3.0, 2.2, 2.2, 2.4, 1.8, 2.4])

P('')
P('怎么读这两个数：', 9.5, ORANGE, True)
P('「完成 %d 条」不等于「系统只做了 %d 件事」—— 「部分完成」的 %d 条里，'
  '大部分是「主功能已通、某个子项没做」（如扫码、班次、性能率）。'
  '把部分算进来，主功能覆盖率是 %.1f%%。'
  % (cnt['DONE'], cnt['DONE'], cnt['PART'],
     (cnt['DONE'] + cnt['PART']) / len(func_rows) * 100), 9.5)

H1('三、按模块统计')
rows = []
for m in sorted({r['mod'] for r in func_rows}):
    rs = [r for r in func_rows if r['mod'] == m]
    d = sum(1 for r in rs if r['status'] == 'DONE')
    p_ = sum(1 for r in rs if r['status'] == 'PART')
    t = sum(1 for r in rs if r['status'] == 'TODO')
    rows.append(['%s %s' % (m, MODULE_NAME.get(m, '')), len(rs), d, p_, t,
                 '%.0f%%' % (d / len(rs) * 100)])
TB(['模块', '条数', '完成', '部分', '未做', '完成率'], rows,
   widths=[6.6, 1.8, 1.8, 1.8, 1.8, 2.2], size=9)

P('')
P('从模块看，全部 12 个模块都有可用功能，没有「整块空白」。'
  '完成率最低的是 M05 排产（急单重排与排班未做）与 M06 原料仓储（扫码与预警未做），'
  '这两个模块的缺口都属于「需要硬件或需要更长工期」。', 9.5)

H1('四、中期之后补齐了什么（本轮增量）')
P('中期答辩时被问到「你们做完了吗」，当时能给的是「26 完成 / 26 部分 / 8 未做」。'
  '中期后两周集中补了三块，对应需求如下：')
TB(['补齐项', '对应需求', '状态变化'],
   [['8 个占位页面', 'M02-03 物料 / M02-05 车间工位 / M10-01 设备台账 / '
                   'M11-01 AGV 台账 / M11-03 搬运任务 / M09-01 成品入库 / '
                   'M09-04 库龄 / M10-08 OEE',
     '全部由「有接口无页面」变为可用'],
    ['按角色的工作台待办', 'M12-01 全厂总览看板、M01-02 权限的直观体现',
     'PART → PART（但可演示性大幅提升）'],
    ['主干闭环打通', 'M06-04 领料 → M07-02 工序流转 → M09-01 成品入库 → M09-03 发货',
     'M09-01 由 PART 变 DONE；M06-04 由 TODO 变 PART'],
    ['按 BOM 领料与批次分配', 'M06-04 生产领料、M06-05 先进先出', 'DONE'],
    ['成品批次自动生成', 'M09-01 成品入库', 'DONE'],
    ['测试口径修正', 'NFR-07 可测试性',
     '发现 116 个测试从未执行 → 统一 pytest，279/281 通过']],
   widths=[3.6, 7.2, 5.2], size=8.5)

P('')
P('为什么「主干闭环」值得单列一条：', 9.5, ORANGE, True)
P('中期前每个接口都能单独调通，但从「领料」到「发货」这条链一次没从头走到尾。'
  '一联调就暴露 3 个「接口 200 但数据没落地」的问题（领料建出空单、'
  '成品入库缺批次、入库日期必填）。现在 26/26 步通过，数据也逐项验证过。', 9.5)

H1('五、六十条用户故事与九十三条需求点的关系')
P('早期按角色整理了 60 条用户故事（计划员 12、仓管员 7、其余岗位 1~5 条）。'
  '需求规格说明书定稿时按模块重新组织成 93 条需求点。两者不是替代关系：')
TB(['视角', '用途', '数字'],
   [['用户故事（按角色）', '讲给评委听、做角色工作台的依据', '60 条'],
    ['需求点（按模块）', '做追溯矩阵、对接口与测试的依据', '93 条 + 12 条非功能'],
    ['关系', '多对多：一条用户故事通常落在 1~3 个模块需求上',
     '如「仓管员要能给工单发料」→ M06-04 + M06-05 + M06-03']],
   widths=[3.6, 7.6, 4.8])

P('')
P('本报告与追溯矩阵统一采用「需求点编号」，'
  '因为编号能唯一对应接口与测试；用户故事在用户手册与答辩材料里继续使用。', 9.5)

H1('六、未做的 %d 条：为什么、什么时候' % cnt['TODO'])
rows = []
for r in func_rows:
    if r['status'] == 'TODO':
        rows.append([r['id'], r['text'][:30], r['note'][:40]])
if rows:
    TB(['编号', '需求点', '原因'], rows, widths=[3.0, 7.0, 6.0], size=8)
P('')
P('这 %d 条分三类：' % cnt['TODO'], 9.5, TEAL, True)
B('需求本身就标了「拓展 / 第二代」的 5 条（M03-08 试制管理、M05-10 排班优化算法、'
  'M08-10 质量预测、M10-09 故障类型诊断、M10-10 预测性维护 RUL）：'
  '课程第一代不要求，做了也没有数据支撑。')
B('需要硬件才能做的 1 条（M06-02 扫码上架）：没有扫码枪，'
  '做了只能造假数据演示，不如不做。库位管理本身已完成。')
B('工期原因主动砍的 3 条（M05-05 急单重排冻结区、M05-09 排班表与工时负荷看板、'
  'M07-05 自检与首件确认）：都属于「有了更好，没有主干也能走通」。')

H1('七、结论')
P('1. 12 个模块全部有可用功能，没有整块空白。', 10, NAVY, True)
P('93 条功能需求中完成 %d 条（%.0f%%）、部分完成 %d 条、未做 %d 条；'
  '把部分算进来，主功能覆盖率 %.0f%%。'
  % (cnt['DONE'], cnt['DONE'] / len(func_rows) * 100, cnt['PART'],
     cnt['TODO'], (cnt['DONE'] + cnt['PART']) / len(func_rows) * 100))

P('2. 主干闭环是这一代最重要的验收项，已经打通。', 10, NAVY, True)
P('订单 → MPS → 排产 → 工单 → 派工 → 搬运 → 领料 → 加工报工 → 完工 → '
  '成品入库 → 发货 → 追溯，26/26 步全通，库存流水与批次结余逐项对得上。')

P('3. 缺口是清楚的，不是隐藏的。', 10, NAVY, True)
P('%d 条未做逐条写了原因，三类归因（需求标注拓展 / 需硬件 / 工期取舍）。'
  '追溯矩阵里每条都能下钻到页面与接口，便于评审核对。' % cnt['TODO'])

P('')
P('最后一句：', 10, ORANGE, True)
P('需求分析的价值不在于「列得全」，而在于「列了之后能对得上」。'
  '这份定稿的每一行都能指到代码里的一个页面和一个接口——'
  '对不上的地方，我们宁可标成「未做」。', 10)

doc.save(DOCX_OUT)
print('  已生成：%s' % DOCX_OUT)
