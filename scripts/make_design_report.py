# -*- coding: utf-8 -*-
"""生成《软件详细设计报告 v1.0》。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from docx import Document                                        # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT                    # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH                     # noqa: E402
from docx.oxml import OxmlElement                                 # noqa: E402
from docx.oxml.ns import qn                                       # noqa: E402
from docx.shared import Cm, Pt, RGBColor                          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = (r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
       r'\软件详细设计报告-v1.0.docx')
F = json.load(open(os.path.join(HERE, 'design_facts.json'), encoding='utf-8'))

NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
RED = RGBColor(0xB0, 0x2A, 0x1E)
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


def title(text, size=19, color=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color or NAVY
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def center(text, size=10, color=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.color.rgb = color or GREY


def h1(text):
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


def h2(text):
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


def para(text, size=10, color=None, bold=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color or BLACK
    return p


def bullet(text, size=9.5):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.font.size = Pt(size)


def code(lines, size=8.5):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run('\n'.join(lines))
    r.font.name = 'Consolas'
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)


def table(headers, rows, widths=None, size=8.5, fill='162E58'):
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
        shd.set(qn('w:fill'), fill)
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
    return t


# ============================================================ 封面
title('SmartWorks 智能车间感知分析与决策平台')
title('软件详细设计报告', 15)
center('版本 v1.0　｜　2026-11-30　｜　对应代码 HEAD：13 条提交，165+ 自动化测试')
para('')
center('本报告所有结构数据由 build/collect_design_facts.py 从代码现场采集（68 模型 / 88 表 / 466 接口）', 9.5)

# ============================================================ 1
h1('一、文档说明')

h2('1.1 目的与读者')
para('本文回答「系统是怎么造出来的」：架构怎么分层、表怎么设计、接口怎么定、'
     '状态怎么流转、算法怎么接进来、部署怎么落地。')
table(['读者', '建议看哪几章'],
      [['评阅老师', '第二、五、六、七章（架构 / 接口 / 状态机 / 算法）'],
       ['接手开发的人', '全部，重点是第三、四、八章（后端 / 数据 / 关键机制）'],
       ['部署运维的人', '第十章（部署结构）+ 用户手册第〇章'],
       ['写大报告的人', '第二、八、十一章（架构取舍与技术债）']],
      widths=[3.6, 11.4])

h2('1.2 与需求文档的关系')
para('需求分析报告说「要什么」，本文说「怎么实现的」。两者用同一套编号：'
     '需求里的 60 条用户故事对应本文的模块与接口，七项课程任务对应第七章。')

# ============================================================ 2
h1('二、总体架构设计')

h2('2.1 五层架构')
table(['层', '职责', '实现', '规模'],
      [['交互层', '页面、组件、路由、菜单渲染', 'Vue 3 + Vite + Element Plus', '51 条路由 / 57 个页面'],
       ['决策层', '七项课程任务的算法', 'apps/algorithms + 各应用的 services', '7 项全部实现'],
       ['业务层', '单据、状态机、规则校验', '6 个业务应用（process/order/planning/inventory/production/quality…）',
        '68 个模型'],
       ['数据层', '表结构、迁移、字段规范', 'Django ORM + SQLite（可切 PostgreSQL）', '88 张表'],
       ['感知层', '时序、路网、图像、订单接入', '模拟器 + 教师数据集 + CSV 导入', '3 类数据源']],
      widths=[2.2, 6.0, 5.6, 3.2])

h2('2.2 12 个应用的划分与理由')
para('划分依据只有一条：**一个应用必须能被一个人负责**。这不是审美问题 —— '
     'Django 的迁移文件按应用切，两人在同一个应用里改模型会生成两条竞争性的迁移，'
     '依赖图一断就只能重建数据库。我们踩过这个坑（planning 里出现过两个内容不同的 0001）。')
table(['应用', '模型数', '职责', '负责人'],
      [['core', '9', '用户/角色/菜单/字典/日志/通知/部门/岗位', 'A'],
       ['masterdata', '7', '产品族/产品/物料/客户/供应商/车间/工位', 'A'],
       ['process', '6', '工序模板/工艺路线/BOM/换型矩阵', 'B'],
       ['order', '6', '销售订单/MPS/需求预测/物料需求', 'B'],
       ['planning', '5', '排产方案/工单/工序/员工技能', 'A + B'],
       ['inventory', '13', '仓库/库位/批次/出入库/盘点/成品仓/发货', 'C + D'],
       ['production', '3', '在制品/报工/异常/追溯', 'C'],
       ['quality', '7', '检验单/缺陷/SPC/视觉任务/质量标准', 'C'],
       ['equipment', '7', '设备/能力/时序/告警/维修/点检', 'D'],
       ['logistics', '5', '路网/AGV/搬运任务/调度方案', 'D'],
       ['analytics', '0', '看板聚合（只读，不建表）', 'A'],
       ['integration', '0', '外部接入（预留空壳）', '—']],
      widths=[2.2, 1.6, 9.2, 2.0], size=8.5)

h2('2.3 应用依赖关系（从代码 import 现场采集）')
para('依赖是单向的，没有循环（物流依赖算法包，算法包不依赖任何应用）。')
rows = []
for app in ['masterdata', 'equipment', 'process', 'quality', 'order',
            'production', 'inventory', 'planning', 'logistics', 'analytics']:
    deps = F['deps'].get(app, [])
    rows.append([app, ', '.join(deps) if deps else '—'])
table(['应用', '依赖（它引用了谁）'], rows, widths=[3.0, 12.0], size=8.5)

para('')
para('⚠ 一处已知的技术债（如实记录）：', 9.5, RED, True)
para('planning 与 production 互相引用（排产要报工数据、生产要工单信息）。'
     '目前靠「函数内延迟 import」规避循环导入，能跑但不够干净。'
     '正确做法是抽一个共享层，或让 production 只通过接口拿工单。列入中期后技术债。', 9.5)

h2('2.4 一次请求的完整链路')
code(['① 浏览器点击按钮',
      '② request.js 加 Token、包 JSON，发 POST /api/v1/planning/work-orders/13/release/',
      '③ Vite 开发服务器把 /api 代理到 8000',
      '④ Django URLconf 按前缀分发到 apps/planning/urls.py → WorkOrderViewSet.release',
      '⑤ DRF 依次执行：认证（Token）→ 权限（ModulePermission）→ 取对象 → 反序列化校验',
      '⑥ 视图调 services：ensure_fresh（乐观锁）→ 状态机校验 → 改库（事务内）',
      '⑦ unified_exception_handler 兜异常，成功则由 Serializer 序列化',
      '⑧ 响应统一包成 {code:0, message:"ok", data:{...}}',
      '⑨ 前端响应拦截器拆包：code!==0 抛错并提示，否则返回 data',
      '⑩ 页面刷新表格 + 绿色提示'])

h2('2.5 为什么是模块化单体，不是微服务')
table(['维度', '模块化单体（本项目）', '微服务'],
      [['部署', '一套进程 + 一个库', '每服务一套进程 + 独立库'],
       ['事务', '本地事务一条命令搞定', '要分布式事务或最终一致'],
       ['跨模块查询', 'ORM 直接 join', '要 RPC 聚合'],
       ['团队规模', '4 人 8 周，合适', '需要 DevOps 与运维支撑'],
       ['拆分成本', '12 个应用边界清晰，将来可按边界拆', '一开始就要定好服务边界']],
      widths=[2.6, 7.0, 5.4])
para('')
para('结论：第一代选模块化单体。理由是「事务简单 + 四人团队 + 八周工期」。'
     '但应用边界按未来可拆的方式划分，不是一坨。', 9.5)

# ============================================================ 3
h1('三、后端设计')

h2('3.1 每个应用的标准结构')
code(['apps/<app>/',
      '  models.py            数据模型（表）',
      '  serializers.py       序列化与字段校验',
      '  views.py             ViewSet / APIView（路由处理）',
      '  services.py          业务逻辑（跨域入口写在这里）',
      '  filters.py           查询过滤',
      '  urls.py              DefaultRouter 注册',
      '  constants.py         枚举与常量（单一来源）',
      '  errors.py            本应用的错误码常量',
      '  management/commands/ 一次性/批量脚本',
      '  migrations/          迁移文件（按应用独立，避免多人冲突）',
      '  tests/ 或 tests.py   测试'])

h2('3.2 视图：ViewSet + 基类 + @action')
para('增删改查由 ViewSet 自动生成 6 条路由；动作类接口用 @action 声明。')
para('主数据统一继承 BaseMasterDataViewSet，自动获得分页/搜索/排序/options 下拉/权限。')
code(['class WorkOrderViewSet(viewsets.ModelViewSet):',
      '    required_perm = "planning:work_order"      # 接口级权限码',
      '',
      '    @action(detail=True, methods=["post"], url_path="release")',
      '    def release(self, request, pk=None):',
      '        obj = self.get_object()',
      '        ensure_fresh(obj, request)             # 乐观锁：版本不一致 409',
      '        services.release_work_order(obj, request.user)',
      '        return Response(WorkOrderSerializer(obj).data)'])

h2('3.3 序列化器：不只转格式，还当门卫')
bullet('字段校验：必填、类型、范围（如数量必须 > 0）。')
bullet('中文名随对象返回：step_type_label / status_label / product_name，前端不用自己维护映射表。')
bullet('写入时兜默认值：成品入库的 batch 不传就按工单自动生成（见 8.5）。')
bullet('关联一致性校验：成品入库的批次必须属于该单据上的产品，否则报 14104。')

h2('3.4 异常与统一响应体')
table(['形态', '结构', '示例'],
      [['成功', '{code:0, message:"ok", data:...}', '{"code":0,"message":"ok","data":{...}}'],
       ['分页', '{code:0, data:{count,page,page_size,results}}', 'count=26, results=[...]'],
       ['业务错', '{code:非0, message:"中文原因", data:null}', 'code=13022 库存不足']],
      widths=[2.4, 7.6, 6.0])
para('')
para('错误码按号段分工，便于一眼定位是哪块出的问题：')
table(['号段', '归属', '示例'],
      [['10001~10409', '通用（校验/认证/权限/不存在/冲突）', '10409 乐观锁冲突'],
       ['11001~11002', '业务规则异常（BizError）', '工单数量必须大于 0'],
       ['12001~12004', '工艺（B）', '工序类型不在字典内'],
       ['13010~13024', '仓储（C）', '13024 产品没有启用的 BOM'],
       ['14001~14602', '设备与物流（D）', '14602 两点不连通'],
       ['19000 段', '算法', '预测数据文件缺失']],
      widths=[3.6, 6.4, 5.0])

h2('3.5 分页、过滤、搜索、排序')
para('四件事全部在基类配置，页面不写接口细节：')
code(['pagination   page / page_size → {count, page, page_size, results}',
      'filterset    ?status=draft&task_type=feed',
      'search       ?search=WO202611（多字段 OR，由 search_fields 声明）',
      'ordering     ?ordering=-created_at（由 ordering_fields 白名单控制）',
      'options      /options/ 返回 [{id,label}]，专供下拉，不返回全字段'])

h2('3.6 管理命令：所有初始化都可一键重来')
para('20 多个 manage.py 命令，全部幂等（重复执行不产生重复数据）：')
table(['命令', '作用', '幂等做法'],
      [['init_core', '菜单 58 条 / 10 个目录、字典、admin', '按 code 主键 get_or_create'],
       ['init_demo', '演示主数据、3 名操作工、42 条技能', '按 code 判存在'],
       ['seed_roles', '7 个角色 + 演示账号 + 统一重置密码', '按 code 判存在；密码固定表'],
       ['seed_process / seed_routes', '11 个工序模板 / 6 条工艺路线', '按 code 判存在'],
       ['seed_orders / import_road_network', '6 张订单 / 29 节点 48 边', '按 code 判存在'],
       ['seed_stock', '每个原材料 2000 单位期初库存', '按批次结余补差，不重复入库'],
       ['seed_agvs / import_sensor_csv', '3 台 AGV / 48384 条读数', '按 code / 按时间戳去重'],
       ['check_schema', '表结构规范检查', '只读，违规退出码非 0'],
       ['check_alarms', '扫阈值生成告警', '同类告警 60 分钟内不重复']],
      widths=[4.2, 6.4, 5.4], size=8.5)

# ============================================================ 4
h1('四、数据库设计')

h2('4.1 规模与分组')
table(['层次', '表数', '代表表'],
      [['系统基础', '14', 'core_user / core_role / core_menu / core_dict / core_operation_log / core_notification'],
       ['主数据', '7', 'md_product / md_material / md_workstation / md_workshop'],
       ['工艺', '6', 'pr_process_template / pr_route / pr_route_step / pr_bom / pr_bom_item / pr_changeover_matrix'],
       ['订单与计划', '6', 'or_sales_order / or_mps / or_mps_detail / or_demand_forecast'],
       ['排产与人员', '5', 'pl_schedule_plan / pl_work_order / pl_work_order_operation / pl_employee_skill'],
       ['仓储', '13', 'in_warehouse / in_location / in_batch / in_inbound_order / in_outbound_order / in_stock_transaction / in_finished_inbound / in_shipment'],
       ['生产执行', '3', 'mo_work_report / mo_anomaly / mo_trace_record'],
       ['质量', '7', 'qc_inspection / qc_defect / qc_spc / qc_vision_task / qc_standard'],
       ['设备', '7', 'eq_equipment / eq_capability / eq_sensor_reading / eq_alarm / eq_maintenance_order'],
       ['物流', '5', 'lg_road_node / lg_road_edge / lg_agv / lg_transport_task / lg_agv_schedule_plan'],
       ['合计', '88（含历史表 8 张）', '—']],
      widths=[2.6, 2.6, 10.8], size=8.5)

h2('4.2 字段规范 R1~R9')
table(['规则', '要求', '为什么'],
      [['R1', '表名前缀按应用（core_ / md_ / pr_ / or_ / pl_ / in_ / mo_ / qc_ / eq_ / lg_）',
        '看表名就知道归谁'],
       ['R2', '业务单据必须有 code（唯一）', '单号是人对单的索引'],
       ['R3', '主数据必须有 name', '界面与日志靠它显示'],
       ['R4', '有 is_active 做软删除', '历史单据不能被物理删除'],
       ['R5', '有 created_at', '排序与追溯'],
       ['R6', '金额 decimal(12,2)，禁止 FloatField 存钱', '浮点误差不能进财务'],
       ['R7', '数量 decimal(12,3)', '按 kg / mm 计量要三位小数'],
       ['R8', '主键统一叫 id', 'ORM 与前端约定一致'],
       ['R9', '定义 __str__', '后台与日志里不显示对象地址']],
      widths=[1.2, 8.8, 6.0])
para('')
para('规范做成了可执行检查（manage.py check_schema）：读 Django 的 _meta 查真实表结构，'
     '违规退出码非 0。当前 68 个模型 0 违规，其中 22 个模型按六类显式声明了 schema_exempt。')

h2('4.3 三张核心表的字段设计')

def field_table(model_label):
    """从采集到的 json 里生成某模型的字段表。"""
    app, name = model_label.split('.')
    for m in F['models'].get(app, []):
        if m['name'] == name:
            rows = []
            for f in m['fields']:
                note = []
                if f['null']:
                    note.append('可空')
                if f['rel']:
                    note.append(f['rel'].strip())
                if f['choices']:
                    note.append('枚举(%d)' % len(f['choices']))
                rows.append([f['name'], f['type'], '；'.join(note) or '—'])
            table(['字段', '类型', '说明'], rows,
                  widths=[4.2, 3.6, 8.2], size=8)
            para('表名：%s' % m['table'], 9, GREY)
            return


para('（1）工单 pl_work_order —— 整条链的主键', 10, NAVY, True)
field_table('planning.WorkOrder')

para('')
para('（2）搬运任务 lg_transport_task —— 排产与 AGV 之间的桥', 10, NAVY, True)
field_table('logistics.TransportTask')

para('')
para('（3）库存流水 in_stock_transaction —— 库存的唯一真相源', 10, NAVY, True)
field_table('inventory.StockTransaction')

h2('4.4 三条关键约束')
bullet('批次可用量不存字段，而是「流水代数和」。这样不会出现「批次表上的数量」与「流水加起来」对不上。')
bullet('工单→产品、物料→批次用 PROTECT：被引用过的数据不许删，只能停用。')
bullet('员工技能对 (user, step_type) 加唯一约束：一人一工序只有一条记录，改等级是改这条而不是叠加。')

h2('4.5 批次级追溯的建模')
para('以批次为最小追溯单位，通过 mo_trace_record 记录节点：')
code(['batch      哪一批料 / 哪一批成品',
      'direction  forward 正向（料 → 成品）/ reverse 反向（成品 → 料）',
      'ref_doc    来源单据号（领料单 LL... / 报工单 BG...）',
      'work_order_id 关联工单',
      'note       人类可读的一句话'])
para('')
para('局限：没做单件级追溯，因为产线没有打标扫码环节。这是取舍，写进了非目标清单。', 9.5, ORANGE)

# ============================================================ 5
h1('五、接口设计')

h2('5.1 规模')
table(['项', '数量', '口径'],
      [['/api/v1/ 下业务路径', '466 条', '一个资源带 6 类方法算 1 条路径'],
       ['动作类接口', '148 条', '路径里带动词的（release / assign / confirm / run …）'],
       ['按应用分布', 'inventory 77 / equipment 66 / logistics 49 / core 49 / planning 45 / masterdata 44 / quality 42 / process 35 / order 32 / production 26 / analytics 1', '—']],
      widths=[3.4, 8.0, 4.6], size=8.5)

h2('5.2 资源命名与动作接口')
para('增删改查走 REST（名词 + HTTP 方法）；无法用 CRUD 表达的业务动作，'
     '统一挂成 /资源/{id}/动作/ 的形式：')
table(['类别', '例子', '语义'],
      [['状态推进', '/planning/work-orders/13/release/', '工单下达'],
       ['状态推进', '/production/work-orders/13/operations/20/start/', '工序开工'],
       ['分配', '/logistics/transport-tasks/5/assign/', '给任务派车'],
       ['计算', '/planning/schedule-plans/run/', '跑一次排产'],
       ['批量生成', '/inventory/outbounds/from-work-order/', '按 BOM 生成领料单'],
       ['查询型动作', '/logistics/road-network/shortest-path/', '查两点最短路'],
       ['下拉专用', '/masterdata/products/options/', '只返回 id+label']],
      widths=[2.4, 8.0, 5.6], size=8.5)

h2('5.3 契约先行')
para('接口在写代码前先写进 docs/api-contract.md 并冻结，各方按契约开发。'
     '改接口前先改契约 —— 这是我们四人并行不返工的前提。')
para('')
para('代价也是真的：字段名不一致最贵。我们踩过一次 —— '
     '边序列化返回 from_code/to_code，前端按 from_node_code 取，'
     '结果路径图一条边都画不出来（HTTP 200、数据也有，就是取不到）。', 9.5, ORANGE)

# ============================================================ 6
h1('六、状态机设计')
para('业务单据的状态不是随便改的，每个状态机都写清了「谁能触发、允许往哪走、非法怎么办」。')

h2('6.1 工单 WorkOrder')
table(['状态', '中文', '可流转到', '谁触发'],
      [['draft', '草稿', 'planned', '排产生成'],
       ['planned', '已计划', 'released / cancelled', '计划员「下达」'],
       ['released', '已下达', 'in_production / cancelled', '操作工首次开工'],
       ['in_production', '生产中', 'completed', '全部工序完工'],
       ['completed', '已完工', 'closed', '计划员「关闭」'],
       ['closed', '已关闭', '—', '终态'],
       ['cancelled', '已取消', '—', '终态']],
      widths=[2.8, 2.4, 5.4, 5.4])
para('非法流转统一报 10102「当前状态不允许该操作」，不做「尽力而为」。', 9.5)

h2('6.2 工序 WorkOrderOperation')
table(['状态', '中文', '可流转到', '说明'],
      [['pending', '待开工', 'dispatched / in_production', '派工后变 dispatched'],
       ['dispatched', '已派工', 'in_production', '有人有设备了'],
       ['in_production', '进行中', 'completed', '报工后完工'],
       ['completed', '已完工', '—', '由完工时间驱动工单推进']],
      widths=[3.0, 2.4, 6.0, 4.6])

h2('6.3 搬运任务 TransportTask')
table(['状态', '中文', '可流转到', '触发'],
      [['pending', '待派车', 'assigned / cancelled', '排产派生时创建'],
       ['assigned', '已派车', 'running / cancelled', '调度员「派车」'],
       ['running', '执行中', 'done', '车到点「开始」'],
       ['done', '已完成', '—', '卸完货「完成」'],
       ['cancelled', '已取消', '—', '工单取消时联动']],
      widths=[2.8, 2.2, 5.8, 5.2])
para('非法流转报 14504，并明确不做静默纠正。', 9.5)

h2('6.4 其余四个状态机')
table(['对象', '状态取值', '关键约束'],
      [['告警 Alarm', 'open → acked → closed',
        'critical 自动开维修单；同类 60 分钟内不重复报'],
       ['维修单 MaintenanceOrder', 'created → assigned → repairing → done（或 cancelled）',
        '只能由维护员接单、开工、完工，每步记时间'],
       ['检验单 Inspection', 'pending → inspecting → passed / failed / concession',
        'passed 才能成品入库；入库数量不得超过合格数量（14102）'],
       ['出入库单 Inbound/Outbound', 'draft → confirmed（或 cancelled）',
        '草稿不影响库存；确认才写流水。重复确认报 13010/13020'],
       ['成品入库 FinishedInbound', 'draft → confirmed（或 cancelled）', '确认时校验检验单（14101/14102）'],
       ['发货 Shipment', 'draft → confirmed → shipped', '逐批次校验可用量，不足整单回滚']],
      widths=[3.6, 6.4, 6.0], size=8.5)

# ============================================================ 7
h1('七、算法设计')
para('七项课程任务的算法全部实现为「纯函数 + service 适配」：算法不认识数据库，'
     '输入数据、输出结果，可脱离 Web 框架单测。')

table(['任务', '输入', '算法', '复杂度', '结果与验证'],
      [['3 路径规划', '节点表 + 边表（沿路长度）',
        'Dijkstra（heapq）；多点用最近邻 + 2-opt',
        'O((V+E)logV)',
        '29 节点 841 格 0.45 ms；与暴力枚举 5/5 一致；与队友矩阵零误差'],
       ['1 单 AGV 调度', '待派任务 + 1 台车', '贪心插入 + relocate 局部改进', '近似（NP-hard）',
        'makespan 878.7 → 327.1 s（−62.8%）'],
       ['2 多 AGV 调度', '待派任务 + 3 台车（载重/电量约束）',
        '贪心插入 + 局部改进，目标字典序（先 makespan 再空驶）', '近似',
        '6/12/20/30 单分别缩短 41.0/35.3/38.0/34.5%'],
       ['4 表面质量检测', '工件图像', 'OpenCV：滤波 → 阈值 → 形态学 → 轮廓分析', 'O(像素数)',
        '真实缺陷图 result=defect，置信度 0.99，输出缺陷框'],
       ['5 物体识别', '图像', '同上 + 连通域定位与尺寸估计', 'O(像素数)',
        '输出部件坐标与尺寸，用于判定是哪个部位'],
       ['6 设备状态监测', '4 通道时序（振动/温度/电流/转速）',
        '两级阈值 + 60 分钟去重 + critical 自动开维修单', 'O(样本数)',
        '8 台 → 7 条告警，3 条 critical 开 3 张维修单'],
       ['7 订单预测', '6 零件 × 261 周历史 + 交期',
        'SARIMA（季节差分 + 自回归滑动平均），末 8 周 holdout', 'O(n·p·q)',
        'MAPE 2.49%（朴素法 6.10% / MA4 13.74% / 同周去年 5.04%）']],
      widths=[2.2, 3.6, 4.6, 2.4, 3.6], size=8)

para('')
para('三条设计原则：', 9.5, TEAL, True)
bullet('不可达返回 None，绝不填 999999 —— 否则调度会把「到不了」当成「绕得远但能干」。')
bullet('目标函数写清优先级（字典序），小规模时短视优化会让空驶略升，这是取舍不是 bug。')
bullet('算法异常单独占 19000 号段，便于区分「算法算不出来」与「数据不合规」。')

# ============================================================ 8
h1('八、关键机制设计')

h2('8.1 权限三层：认证 → 权限码 → 数据范围')
code(['① 认证：登录发 Token，之后每个请求带 Authorization: Token xxx',
      '② 权限码：user → roles → 角色勾选的菜单 → 菜单上的 permission_code',
      '   超管直接 bypass（返回 {"*"}，不查库）',
      '   视图声明 required_perm，ModulePermission 判断是否在集合里',
      '③ 数据范围：DataScope 按 department / workshop 过滤行',
      '   模型没有该字段 → 不过滤；用户没有归属值 → 返回全部'])
para('')
para('权限码挂在菜单上而不是角色上，好处是「一处配置两处生效」：'
     '能看见菜单就一定能调用接口，不会出现「菜单看得见但 403」。')
para('粒度是刻意做粗的（一资源一码）：30 多个细粒度码漏配就会莫名 403，'
     '排查成本高于收益。要细分只需把 required_perm 改成 dict 按方法取值。', 9.5)

h2('8.2 菜单树与「父目录缺失」的坑')
para('build_menu_tree 只按已分配菜单建树。如果给角色只勾了叶子（如「产品」）'
     '而没勾父目录（「主数据」），建出来的树没有任何根节点 → 侧边栏全空。')
para('修法：建树前自动补齐每个节点的祖先目录。代价一行代码，'
     '收益是配置角色的人不用记得勾父目录。这条影响了所有人。', 9.5, ORANGE)

h2('8.3 乐观锁')
code(['前端提交时带 expected_updated_at（它看到的那一版）',
      '服务端与库里 updated_at 比对，容差 1 秒',
      '不一致 → HTTP 409 + 业务码 10409「记录已被他人修改，请刷新」'])
para('')
para('两个必须注意的实现细节（都踩过）：')
bullet('status_code 必须通过父类构造参数传，只在子类写类属性会被覆盖回 400。')
bullet('容差必须是 1 秒：接口时间只精确到秒，库里到微秒，按毫秒比会永远不等、天天误报。')
para('')
para('为什么用乐观锁不用悲观锁：车间业务冲突概率低，加锁反而会让人排队等；'
     '乐观锁零成本，冲突时提示刷新即可。已接入工单的下达/完工/取消。', 9.5)

h2('8.4 幂等初始化')
para('换机器、重跑、给队友部署都靠一键初始化。要求是「跑一次和跑十次结果一样」：')
bullet('按业务 code get_or_create，不用自增 id 判存在。')
bullet('期初库存按批次结余补差，不做「再加 2000」。')
bullet('业务数据（MPS/排产/预测/AGV 方案）先查存在再生成。')
para('')
para('踩过的坑：早期业务数据不幂等，跑 4 次得到 4 条同名 MPS、16 张工单。'
     '加了存在性判断后清理回 1 MPS / 1 方案 / 4 工单。', 9.5, ORANGE)

h2('8.5 按 BOM 领料与批次分配（本轮新增）')
code(['需求量 = qty_per × 工单数量 × (1 + loss_rate%)',
      '按 FIFO（批次入库日期升序）分配，允许跨批次拆行',
      '每条明细都落在具体批次上，且数量不超过该批次可用量',
      '库存不足 → 13022 并整单回滚；无启用 BOM → 13024'])
para('')
para('为什么在建单阶段就分配批次，而不是等确认时：')
para('confirm_outbound 只支持「明细已指定批次」或「取最早一个有结余的批次」，'
     '后者在最早批次量不够时会直接报「需要拆批次出库」。'
     '而 BOM 展开出的需求量经常跨多个批次，所以拆行必须在这里做完。', 9.5)

h2('8.6 成品批次的自动生成')
para('成品入库的批次在模型上是必填，但真实业务顺序是反的：完工才产生成品批次，入库引用它。')
para('设计：序列化器把 batch 改为可选，不传时按「FG-<工单号>」get_or_create。'
     '同一工单重复入库复用同一批次，不会每次新建一堆。向后兼容（传了就按传的）。', 9.5)

# ============================================================ 9
h1('九、前端设计')

h2('9.1 路由与菜单驱动')
para('侧边栏不是写死在前端路由表，而是登录后从后端拉一棵菜单树动态渲染。'
     '加一个页面只是加一条菜单数据，不用改前端代码。')
table(['项', '做法', '为什么'],
      [['路由模式', 'createWebHashHistory（地址带 #）', '部署时不用配服务端回退，省事'],
       ['菜单来源', 'GET /core/me/ 返回树 + 权限码', '一处配置两处生效'],
       ['占位页', '本轮已清零（8 个占位全部换成真实页面）', '避免点开显示「功能建设中」'],
       ['页面数', '51 条路由 / 57 个页面（含目录）', '—']],
      widths=[2.6, 7.4, 5.0])

h2('9.2 标准页结构（全项目一致）')
code(['<template>',
      '  <SearchForm :fields="searchFields" @search @reset>  查询区 + 新增按钮',
      '  <BaseTable :columns :rows :total @change>            分页表格 + 具名插槽',
      '  <el-dialog> 表单                                     新增/编辑弹窗',
      '</template>'])
para('')
para('页面的三条约定：不写接口地址（全走 @/api）、表格分页交给组件、删除一律二次确认。')

h2('9.3 通用组件与组合式函数')
table(['名称', '作用', '为什么抽出来'],
      [['SearchForm', '查询区（输入/下拉/字典/日期/区间）', '每个列表页顶部都一样'],
       ['BaseTable', '分页表格 + 具名插槽自定义单元格', '避免每页重写分页与空值处理'],
       ['DictSelect', '字典下拉', '字典是后端下发的，前端不用维护选项'],
       ['NodePicker', '路网节点选择器（与图联动）', 'el-select 拿不到稳定的 hover 事件'],
       ['usePolling', '定时刷新（跳过隐藏页、失败只告警、卸载清理）', '三个页面都要轮询']],
      widths=[3.0, 7.0, 5.0])

h2('9.4 本轮新增的 8 个页面')
table(['页面', '路径', '设计要点'],
      [['物料管理', '/masterdata/materials', '类别用枚举下拉；安全库存三位小数'],
       ['车间工位', '/masterdata/workshops', '突出「AGV 装卸点」字段，配说明条'],
       ['设备台账', '/equipment/list', '状态标签 + 可做工序标签 + 跳转监测/告警'],
       ['OEE 分析', '/equipment/oee', '只给可用率×质量率，性能率明确标「未采集」'],
       ['AGV 台账', '/logistics/agvs', '电量进度条 + 送充电按钮（按状态禁用）'],
       ['搬运任务', '/logistics/tasks', '6 张 KPI + 状态机按钮（派车/开始/完成/取消）'],
       ['成品入库', '/inventory/finished-in', '建单不选批次；确认入账按钮'],
       ['库龄分析', '/inventory/aging', '五分桶卡片 + 超 90 天提醒 + 批次明细']],
      widths=[2.6, 5.0, 7.4], size=8.5)

h2('9.5 工作台的按角色卡片')
para('后端返回 todo.cards 数组，每张卡 = 标题 + 实时 count + 跳转路径 + 级别。')
para('三个设计取舍：逐卡片 try/except（坏一张只少一张）；算不出来不显示 0（0 与未知是两件事）；'
     '超管只留前 12 张（23 张糊满屏没有重点）。')

# ============================================================ 10
h1('十、部署结构')

h2('10.1 当前形态：开发模式（单机）')
code(['SmartWorks/',
      '  backend/         Django 工程（12 应用 + algorithms）',
      '    config/        settings / urls / wsgi',
      '    db.sqlite3     数据库文件（单文件）',
      '    requirements.txt',
      '  frontend/        Vue 工程（src/views、src/api、src/components）',
      '  scripts/         0~8 号双击脚本 + 24 个 py 脚本',
      '  data/            路网 JSON、教师 CSV、6 张缺陷样图',
      '  docs/            契约、规范、错误码、非目标',
      '  .venv/           Python 虚拟环境（不可拷贝，需重建）'])
para('')
table(['服务', '端口', '启动方式', '说明'],
      [['后端 Django runserver', '8000', 'scripts\\3-启动系统.bat', '开发服务器，单进程'],
       ['前端 Vite dev server', '5173', '同上', '热更新；只监听 localhost'],
       ['数据库', '—', '同后端', 'SQLite 单文件，随工程走']],
      widths=[4.0, 2.0, 5.4, 4.6])

h2('10.2 给公司用的形态：生产模式（中期后）')
table(['项', '开发模式', '生产模式', '要改什么'],
      [['前端', 'Vite dev server（实时编译）', 'npm run build 出 dist/，nginx 托管静态文件',
        '改 nginx 配置，前端代码几乎不动（接口用相对路径 /api/v1）'],
       ['后端', 'runserver（单进程、自动重载）', 'waitress / gunicorn 多进程',
        '换启动命令；runserver 不能用于生产'],
       ['数据库', 'SQLite（单文件）', 'PostgreSQL',
        '只改 .env 的 DB_ENGINE / DB_NAME / DB_USER / DB_PASSWORD'],
       ['调试', 'DEBUG=True（报错页带堆栈）', 'DEBUG=False（对外不露堆栈）',
        '改 .env；同时必须设 ALLOWED_HOSTS'],
       ['开机自启', '双击 bat', '注册 Windows 服务 / systemd',
        '用 nssm 或 sc 注册；或用计划任务'],
       ['备份', '手动拷 db.sqlite3', 'pg_dump 定时备份',
        '写脚本 + 计划任务；数据库文件不进 git']],
      widths=[2.0, 4.6, 4.6, 5.8], size=8.5)

para('')
para('为什么前端代码几乎不用改：接口全部用相对路径 /api/v1，由 nginx 反代到后端。'
     '换环境只改 nginx 的 proxy_pass，不动业务代码。', 9.5)

h2('10.3 客户端形态的取舍')
table(['形态', '本代是否做', '理由'],
      [['电脑网页', '做（唯一形态）', '车间办公室、计划、仓储都用电脑'],
       ['手机网页 H5', '推荐下一步做', '车间最该补的是「扫码 + 报工」，免安装、更新即生效'],
       ['微信小程序', '不做', '需要审核与主体资质，收益不如 H5'],
       ['原生 App', '不做', '要上架、要签名、每台手机装一遍、更新麻烦，维护成本最高']],
      widths=[3.0, 3.4, 8.6], size=8.5)

# ============================================================ 11
h1('十一、设计取舍与遗留问题')
table(['#', '事项', '当前做法', '为什么这样', '打算'],
      [['1', '模块化单体 vs 微服务', '单体（12 应用边界清晰）',
        '四人八周，本地事务简单', '应用边界按可拆方式划，将来可按边界拆'],
       ['2', 'planning ↔ production 双向依赖', '函数内延迟 import 规避',
        '先跑通，不返工', '抽共享层，或 production 只通过接口拿工单'],
       ['3', '权限码粗粒度', '一资源一码',
        '细粒度 30+ 码漏配就莫名 403', '把 required_perm 改成 dict 按方法取值'],
       ['4', 'OEE 只到两率', '明确标「性能率未采集」',
        '缺理论节拍，不编数字', '补标准节拍与按设备统计产出'],
       ['5', '批次级追溯（非单件）', '以批次为最小单位',
        '产线没有打标扫码环节', '上扫码枪后可做单件级'],
       ['6', '前端无自动化测试', '接口契约自检 + 手工走查',
        '人力优先给算法与权限', '补 Playwright 冒烟 6 条主流程'],
       ['7', '轮询而非 WebSocket', '30 秒轮询',
        'WebSocket 要 Channels + ASGI 约两天，30 秒延迟够用', '需要真实时再上'],
       ['8', 'hash 路由', '地址带 #',
        '部署不用配服务端回退', '有了 nginx 后可切 history'],
       ['9', 'SQLite', '单文件数据库',
        '演示零配置', '上线切 PostgreSQL（只改 .env）']],
      widths=[0.9, 3.4, 3.4, 4.4, 4.9], size=8)

para('')
para('这些不是「没想到」，而是「想到了但这一代不做」。'
     '第一代的判断标准是：主干能走通、数字可复现、局限写清楚。', 9.5)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print('已生成：%s' % OUT)
print('  大小：%.1f KB' % (os.path.getsize(OUT) / 1024))
