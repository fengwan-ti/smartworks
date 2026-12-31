# -*- coding: utf-8 -*-
"""第三轮口径同步：候选版 3005cb8 合入 main 后，给 7 份文档追加「合入后实测」章节并另存新版本。

原则同前：只追加、不重写正文；旧版本等新版确认后再删。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from docx import Document                                        # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT                    # noqa: E402
from docx.oxml import OxmlElement                                 # noqa: E402
from docx.oxml.ns import qn                                       # noqa: E402
from docx.shared import Cm, Pt, RGBColor                          # noqa: E402

BASE = r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
RED = RGBColor(0xB0, 0x2A, 0x1E)


def h1(doc, text):
    doc.add_page_break()
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(text)
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = TEAL
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def para(doc, text, size=10, color=None, bold=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color or RGBColor(0x22, 0x22, 0x22)


def bullet(doc, text, size=9.5):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.font.size = Pt(size)


def table(doc, headers, rows, widths=None, size=8.5):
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


# 候选版合入后的权威数字（2026-12-31 本机实测 + D 的无沙箱环境）
NUM = [
    ['数据模型 / 表', '68 / 88', '**70 / 90**', '候选版加 eq_equipment_status_log、eq_oee_record 等'],
    ['业务接口 / 动作接口', '470 / 138', '**487 / 150**', 'equipment +17、inventory +4 等'],
    ['路由 / vue 文件', '55 / 52', '**56 / 57**', '新增 OEE 三率页、AGV 地图页等'],
    ['后端代码', '26,049 行 / 247 文件', '**30,596 行 / 267 文件**', '含 B、D 既有提交'],
    ['前端代码', '15,050 行 / 81 文件', '**19,182 行 / 90 文件**', '含主题、地图、三率页面'],
    ['测试（pytest）', '286（284 过 / 2 环境失败）', '**352**',
     'D 的无沙箱环境 352 passed；本沙箱 350 passed / 2 个 Excel 环境失败'],
    ['字段规范', '68 模型 0 违规', '**70 模型 0 违规**', 'check_schema'],
    ['主链联调', '26 / 26', '**26 / 26**', '--reset 后'],
    ['页面接口契约', '17 / 17', '**17 / 17**', 'check_pages_contract'],
    ['菜单↔路由失效', '0', '**0**', 'check_menu_routes'],
]

# ---------------------------------------------------------------- 1 测试报告 v2.2
doc = Document(os.path.join(BASE, '软件测试报告-v2.1.docx'))
h1(doc, '附录 B　候选版合入后的复测（2026-12-31，v2.2）')
para(doc, '2026-12-31 采用候选版 candidate/bd-integration-20261227（3005cb8）并合入 main（05fb4db）。'
          '本附录给出 A 在合入后亲自复跑的结果。', 10, ORANGE)
h2(doc, 'B.1 规模与测试数（合入前后）')
table(doc, ['项', '12-14（v2.1）', '12-31（本版）', '说明'], NUM,
      widths=[2.6, 3.2, 3.4, 6.2], size=8)
h2(doc, 'B.2 A 复跑的五条自检')
table(doc, ['检查', '结果'],
      [['pytest -o addopts="" -q', '**350 passed / 2 failed**（沙箱，188 s）；同版在 D 环境 **352 passed / 0 failed**'],
       ['manage.py check_schema', '70 模型 0 违规'],
       ['check_menu_routes.py', '0 条失效（56 路由）'],
       ['walk_main_chain.py', '先跑 9/10（工单已完成，派工 400「没有可派工的工序」）→ **--reset 后 26/26**'],
       ['verify_metrics.py', '70 / 90 / 487 / 56 / 57；任务 3 约 1.5 ms；任务 4 6 张 0.820~0.979'],
       ['check_pages_contract.py', '17 项通过，0 失败'],
       ['benchmark_schedule --date 2026-11-26 --time-limit 10',
        'rule 171.0 h → cpsat **118.25 h**；OPTIMAL；solver 显示 cpsat'],
       ['manage.py migrate', '4 个新迁移：equipment 0005 / 0006 / 0007、order 0002']],
      widths=[5.4, 10.0], size=8.5)
h2(doc, 'B.3 新增/变更的指标口径')
bullet(doc, '任务 3 耗时：841 格 **约 1.5 ms**（D 环境 1.56 ms、本机 1.49 ms）；N004→N029 = 46.00 m / 8 节点。')
bullet(doc, '任务 4 样图：6 张全部判 defect，置信度 0.820~0.979，用时 21~52 ms（D 环境 60~160 ms，'
            '随机器与负载浮动）。**仍无 OK 图，误报率无法用样图证明。**')
bullet(doc, '排产 CP-SAT：171.0 h / 换型 7 → 118.25 h / 换型 4~5（重复试验浮动）；'
            'OPTIMAL，目标值 = 下界（MPS-02：7095000；MPS-01：7122825）。')
bullet(doc, 'AGV 6 单对照：贪心与 CP-SAT **同分**（327.1 s / 空驶 89434 mm），择优保留贪心；'
            '历史「空驶 −17.8%」**未复现**，不再使用。')
bullet(doc, '预测：自动选模 / 加权集成等待时间由 20 s 调到 180 s；实测 6 产品 × 8 周为 31.7 s / 16.8 s；'
            '拟合出现 ConvergenceWarning，**待 B 复核**。')
h2(doc, 'B.4 两个新发现的工程问题（已写进交接记录）')
bullet(doc, '交付包的冷启动：原 scripts 下旧初始化在没有仓库时会跳过 seed_stock；'
            '交付工具改为先建 WH01 / WH-FG 再跑 seed_stock。')
bullet(doc, '沙箱下 pytest 的 2 个失败始终是 apps/process/tests/test_commands.py 的 Excel 用例'
            '（PermissionError WinError 5），与代码逻辑无关。')
doc.save(os.path.join(BASE, '软件测试报告-v2.2.docx'))
print('  已生成 软件测试报告-v2.2.docx')

# ---------------------------------------------------------------- 2 课程总结大报告 v1.2
doc = Document(os.path.join(BASE, '课程总结大报告-v1.1.docx'))
h1(doc, '附录二　候选版合入后的更新（2026-12-31，v1.2）')
h2(doc, '一、这一轮发生的事')
bullet(doc, 'D 把 A/C 主干（d099a32）与 D 的 dw3、B 的 opt-algorithms 合成一条候选分支 '
            'candidate/bd-integration-20261227（3005cb8），附交接包（631 文件、16.7 MB、'
            '含 60 张页面实拍、25 份验收证据、sha256 校验）。')
bullet(doc, 'A 采用候选版，合入 main（合并提交 05fb4db），并复跑五条自检全部通过。')
bullet(doc, '随后 A 把 verify_metrics.py 里两条过时口径改掉（AGV CP-SAT 同分；排产数字）。')
h2(doc, '二、合入后的规模（对比 v1.1 附录）')
table(doc, ['项', 'v1.1（12-14）', 'v1.2（12-31）'], NUM[0:1] and
      [[r[0], r[1], r[2]] for r in NUM], widths=[3.6, 5.4, 6.0], size=8.5)
h2(doc, '三、合入带来的新能力（写进总结）')
table(doc, ['能力', '说明'],
      [['排产 CP-SAT', 'rule 171 h → cpsat 118.25 h（−30.85%），OPTIMAL；求解约 0.05 s'],
       ['AGV 地图与回放', '真实坐标、路径动画、装卸停留 120 s、去重与分页合并'],
       ['OEE 三率', 'Availability / Performance / Quality + OEE 日快照；P>1 只告警不截断；'
        '产量优先按 operation.equipment_id 归集（缺失保留估算来源）'],
       ['预测选模/集成', '自动选模、加权集成两种方式；6 产品 × 8 周实测 31.7 s / 16.8 s'],
       ['主题与动效', '机械深色 / 经典浅色 + 动效偏好（右上角切换）'],
       ['刀具寿命', 'tool_life_hours + 换刀工单 + 寿命扫描'],
       ['工艺参数', '新增工艺参数页面与接口']],
      widths=[3.4, 11.6], size=8.5)
h2(doc, '四、仍然没做的（答辩要如实说）')
bullet(doc, '三套正式主题（科技深色 / 白金黑金 / 可爱）与头像背景联动；工厂名 / slogan / 品牌组合。')
bullet(doc, '人员有限产能、逐工序解释、AGV 时间窗与充电排队、轻量采购、Playwright 持续测试。')
bullet(doc, '视觉 T4 87.16% 未达 90%；无 OK 图、误报率无法证明；T5 recall 0.11。')
bullet(doc, '单件追溯 / 扫码上架 / 扫码开工（需扫码枪）；生产服务器未部署。')
h2(doc, '五、三条新的工程教训')
bullet(doc, '候选分支上的实测数字在合入前只能算「候选」——文档里必须写清是哪个提交、哪个环境。')
bullet(doc, '模型指标要能复现：预测的 ConvergenceWarning、排产换型 4~5 次浮动，都要如实记录。')
bullet(doc, '「同分」也是结论：AGV CP-SAT 与贪心同分时保留贪心，不能把别的数据上的 −17.8% 继续当结论。')
doc.save(os.path.join(BASE, '课程总结大报告-v1.2.docx'))
print('  已生成 课程总结大报告-v1.2.docx')

# ---------------------------------------------------------------- 3 详细设计报告 v1.2
doc = Document(os.path.join(BASE, '软件详细设计报告-v1.1.docx'))
h1(doc, '第十三章　候选版合入后的最终设计状态（2026-12-31，v1.2）')
h2(doc, '13.1 架构与模块（合入后）')
para(doc, '70 模型 / 90 表 / 487 接口 / 56 路由 / 57 vue；equipment 83 接口、inventory 81 接口。'
          'B 的 optimization.py / agv_optimization.py / ml_monitor.py / vision/backend.py 与 '
          'D 的 W7 两张表、OEE 服务、AGV 地图一并进入 main。', 9.5)
h2(doc, '13.2 新增迁移（4 个）')
table(doc, ['迁移', '作用'],
      [['equipment 0005', 'eq_equipment_status_log + eq_oee_record 两表'],
       ['equipment 0006', 'eq_equipment.tool_life_hours / last_tool_change_at；'
        'eq_maintenance_order.is_tool_change'],
       ['equipment 0007', 'eq_oee_record.qty_source（记录产量来源：设备实测 / 估算）'],
       ['order 0002', 'demand_forecast.model 扩展（自动选模 / 加权集成）']],
      widths=[3.2, 11.8], size=8.5)
h2(doc, '13.3 优化求解器的参数化设计')
table(doc, ['入口', '参数', '行为'],
      [['排产 run', 'solver=rule|cpsat', '规则先保可行，CP-SAT 在可行解上优化；'
        '超时或失败回退规则并返回 reason'],
       ['派工 auto-assign', 'strategy=greedy|cpsat', 'CP-SAT 一次整张工单分配；无 ortools 回退'],
       ['AGV 调度 agv-schedule', 'solver=greedy|cpsat', '择优按工期→空驶距离比较，同分保留贪心'],
       ['预测 run', 'model=auto|ensemble', '自动选模 / 加权集成；等待时间单独 180 s'],
       ['路径 shortest-path', 'algorithm=dijkstra|astar', 'A* 结果与 Dijkstra 一致']],
      widths=[3.2, 3.6, 8.2], size=8.5)
h2(doc, '13.4 OEE 的产量归集（落地后的口径）')
para(doc, '按工单号 + 工序序号匹配 operation.equipment_id，优先用工序设备；非设备工序跳过；'
          '映射缺失时保留估算来源，并用 qty_source 字段标出。'
          '**因此「全部产量都是设备实测」不成立，文档要写清。**', 9.5)
h2(doc, '13.5 主题与头像（现状）')
bullet(doc, '已做：机械深色 / 经典浅色两种主题 + 动效偏好开关（右上角切换）。')
bullet(doc, '未做：科技深色 / 白金黑金 / 可爱三套主题；头像背景与主题联动。')
bullet(doc, '头像仍按 core_user.avatar_style / avatar_config 存配置、前端 DiceBear 本地渲染。')
h2(doc, '13.6 规模更新')
table(doc, ['项', 'v1.1（12-14）', 'v1.2（12-31）'], [[r[0], r[1], r[2]] for r in NUM],
      widths=[3.6, 5.4, 6.0], size=8.5)
doc.save(os.path.join(BASE, '软件详细设计报告-v1.2.docx'))
print('  已生成 软件详细设计报告-v1.2.docx')

# ---------------------------------------------------------------- 4 用户手册 v1.2
doc = Document(os.path.join(BASE, '用户手册-v1.1.docx'))
h1(doc, '第十四章　合入候选版后的新增页面与操作（2026-12-31，v1.2）')
para(doc, '以下功能来自候选版 3005cb8（已合入 main）。入口路径均为前端 hash 路由。', 10, ORANGE)
h2(doc, '14.1 深色 / 浅色与动效')
para(doc, '右上角可切换「机械深色 / 经典浅色」，并可打开/关闭动效（系统减动偏好）。')
h2(doc, '14.2 排产（CP-SAT）')
para(doc, '进入 /#/planning/schedule：选择 MPS → 求解器选「CP-SAT 优化」→ 运行排产。'
          '结果应显示 118.25 h、OPTIMAL。已下达的 MPS 不能重排。')
h2(doc, '14.3 需求预测（自动选模 / 加权集成）')
para(doc, '进入 /#/order/forecast：切换「加权集成」或「自动选模」再点运行预测；'
          '等待时间最长 180 秒（6 个产品 × 8 周约 17~32 秒）。打开页面只读历史，不自动计算。')
h2(doc, '14.4 路径规划（Dijkstra / A*）')
para(doc, '进入 /#/logistics/path：N004 → N029；先 Dijkstra 再 A*，均为 46 米、8 个节点。')
h2(doc, '14.5 AGV 调度与地图')
para(doc, '进入 /#/logistics/dispatch 可比较贪心与 CP-SAT（只生成草案时不会改派车状态）；'
          '进入 /#/logistics/agv-map 可看 AGV 地图与回放（含装卸停留 120 秒）。')
h2(doc, '14.6 OEE 三率')
para(doc, '进入 /#/equipment/oee：查看 A / P / Q 与综合 OEE、性能超限提示（P>1 只告警不截断）与日明细。')
h2(doc, '14.7 冷启动（交付包入口）')
para(doc, '交付包根目录有三个 bat：1-安装候选依赖 → 2-初始化候选演示库（会先建 WH01 / WH-FG 再 '
          'seed_stock）→ 3-启动系统。已有 db.sqlite3 会停止保护旧库。', 9.5)
h2(doc, '14.8 头像与个人中心（仍未变）')
para(doc, '右上角 → 个人信息 → /#/system/profile：捏脸头像、改密码（改完强制重登）。')
doc.save(os.path.join(BASE, '用户手册-v1.2.docx'))
print('  已生成 用户手册-v1.2.docx')

# ---------------------------------------------------------------- 5 需求分析报告 v2.2
doc = Document(os.path.join(BASE, '需求分析报告-v2.1.docx'))
h1(doc, '九、候选版合入后的需求状态与证据（2026-12-31，v2.2）')
h2(doc, '9.1 状态有变化的条目')
table(doc, ['编号', '需求点', '变化', '依据'],
      [['REQ-M10-08', 'OEE 统计', '部分完成 → **完成**',
        'OEE 三率已上线（OeeAnalysis 页、eq_oee_record 日快照、状态流水表）；'
        '产量按工序设备归集，缺失保留估算并标 qty_source'],
       ['REQ-M05-01', '排产求解', '完成（保持）', 'CP-SAT 已上线：171 → 118.25 h'],
       ['REQ-M05-02', '换型优化', '完成（保持）', 'CP-SAT 4~5 次换型（重复试验浮动）'],
       ['REQ-M11-07', 'AGV 位置与路径可视化', '完成（增强）', '新增 AgvMap 页面 + 回放 + 装卸停留']],
      widths=[2.4, 3.6, 2.8, 6.4], size=8.5)
h2(doc, '9.2 证据要更正的三处（原矩阵写错/写旧）')
bullet(doc, 'REQ-M08-08 机器视觉质检：原写「置信度 0.99」→ 实为**二分类** acc 87.16% / '
            'F1 0.9167 / 漏检 3.86%，且无 OK 图（误报率无法证明）。')
bullet(doc, 'REQ-M11-05 多机调度：原写 −62.8% → 改「约 −62%」（866.7~878.7 s → 327.1 s）；'
            '6 单贪心与 CP-SAT 同分。')
bullet(doc, 'REQ-M11-06 路径规划：原写 0.45 ms → 约 1.5 ms（841 格，D 1.56 / 本机 1.49）。')
h2(doc, '9.3 需求覆盖（写明口径）')
para(doc, '需求分析 v2.1 的统计口径为 93 条（完成 60 / 部分 24 / 未做 9）；'
          'REQ-M10-08 由部分转完成后，完成 +1。**需求追溯矩阵 xlsx 仍是 11-30 快照，'
          '上述三处证据与状态尚未写回矩阵，需要在矩阵里同步（见交付待办）。**', 9.5)
h2(doc, '9.4 仍未做（不变）')
para(doc, '急单重排冻结区、排班表、自检首件、扫码上架（需扫码枪）、视觉误报率'
          '（需 OK 样本）、RUL / 质量预测（标注为第二代/拓展）。', 9.5)
doc.save(os.path.join(BASE, '需求分析报告-v2.2.docx'))
print('  已生成 需求分析报告-v2.2.docx')

# ---------------------------------------------------------------- 6 信息同步 v3.1
doc = Document(os.path.join(BASE, '给BCD的信息同步-v3.0.docx'))
h1(doc, '七、候选版合入后的口径更新（2026-12-31，v3.1）')
para(doc, '候选版 3005cb8 已合入 main（05fb4db）。以下数字替代前文「统一口径表」与「分支状态」。',
     10, ORANGE)
h2(doc, '7.1 规模与测试（替代前文第十行等）')
table(doc, ['项', 'v3.0 写的', 'v3.1 更正'], [[r[0], r[1], r[2]] for r in NUM],
      widths=[3.0, 5.0, 7.4], size=8.5)
h2(doc, '7.2 口径更正（重要）')
table(doc, ['项', 'v3.0 写的', 'v3.1 更正'],
      [['AGV CP-SAT', '空驶 −17.8%', '**未复现**：6 单与贪心同分（327.1 s / 89434 mm），'
        '择优保留贪心；不再作为结论'],
       ['排产 CP-SAT', '171→118.25 h', '保持；补充 OPTIMAL、目标=下界、换型 4~5 浮动'],
       ['任务 3 耗时', '约 0.5 ms', '**约 1.5 ms**（841 格；随机器浮动）'],
       ['任务 4 样图', '0.820~0.979，19~86 ms', '0.820~0.979；用时 21~52 ms（本机）/ 60~160 ms（D 环境）'],
       ['预测', 'MAPE 2.49% 等', '补充：自动选模/加权集成单列等待 180 s；'
        '实测 31.7 s / 16.8 s；**有 ConvergenceWarning 待 B 复核**'],
       ['主题', '未提', '已做机械深色/经典浅色 + 动效开关；'
        '三套正式主题 + 头像背景联动未做'],
       ['分支', 'D/B 未合', '**已随候选版合入 main**（05fb4db）']],
      widths=[2.6, 4.0, 8.8], size=8.5)
h2(doc, '7.3 新的已知限制（追加）')
bullet(doc, 'OEE 产量归集：优先工序设备，缺失保留估算并标 qty_source —— 不能称全部实测。')
bullet(doc, '预测拟合 ConvergenceWarning；排产重复试验换型 4~5 次浮动。')
bullet(doc, '三套主题、工厂名/slogan、人员有限产能、逐工序解释、AGV 时间窗/充电排队、采购、'
            'Playwright、单件追溯、生产部署 —— 仍未做。')
doc.save(os.path.join(BASE, '给BCD的信息同步-v3.1.docx'))
print('  已生成 给BCD的信息同步-v3.1.docx')

# ---------------------------------------------------------------- 7 平台总体计划 v2.1
doc = Document(os.path.join(BASE, '平台总体计划-v2.0.docx'))
h1(doc, '七、候选版合入后的进度更新（2026-12-31，v2.1）')
table(doc, ['里程碑', 'v2.0 进度', 'v2.1 进度', '说明'],
      [['M1 合并收口', '40%', '**100%**', '候选版 3005cb8 合入 main（05fb4db）；352 测试、26/26 主链'],
       ['M2 数字可信', '0%（口径表已定）', '**100%**',
        'verify_metrics.py 已纳入；五份文档已两次更正；本版正在做第三次同步'],
       ['M3 算法补缺', '60%', '**80%**', 'CP-SAT / A* / 预测选模已上线；仍缺视觉 90% / 误报率 / T5、'
        '人员有限产能、逐工序解释、AGV 时间窗'],
       ['M4 体验层', '30%', '**45%**', '头像 + 深浅色切换 + 动效已完成；三套主题、logo、头像联动未做'],
       ['M5 功能扩展', '40%', '**40%**', '个人中心完成；轻量采购未做'],
       ['M6 数据迭代', '0%', '**0%**', 'GC10-DET、故障诊断、RUL 未做']],
      widths=[2.4, 2.6, 2.0, 8.2], size=8.5)
h2(doc, '7.1 现在的瓶颈与下一步')
bullet(doc, '瓶颈不在合并了 —— M1 已通。下一步最值钱的是 M4（体验层：主题/logo/头像联动）'
            '与 M3 的视觉补缺（需要 C 找 OK 样本）。')
bullet(doc, '文档与矩阵要追上的：需求追溯矩阵 xlsx 仍是 11-30 快照（三处证据要改）。')
bullet(doc, '评审建议：先让 B、C 验各自模块，再集体决定是否继续收尾。')
doc.save(os.path.join(BASE, '平台总体计划-v2.1.docx'))
print('  已生成 平台总体计划-v2.1.docx')
