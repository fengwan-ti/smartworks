# -*- coding: utf-8 -*-
"""M2：给 5 份文档追加「口径更正与增补」，另存为新版本。

为什么用「追加」而不是重写：
  文档是已经交付过的，重写会丢掉原有内容与排版。追加一节更正，
  既保住原文，又把差异交代清楚 —— 比悄悄改数字更可信。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from docx import Document                                        # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT                    # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH                     # noqa: E402
from docx.oxml import OxmlElement                                 # noqa: E402
from docx.oxml.ns import qn                                       # noqa: E402
from docx.shared import Cm, Pt, RGBColor                          # noqa: E402

BASE = r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
RED = RGBColor(0xB0, 0x2A, 0x1E)
GREY = RGBColor(0x60, 0x66, 0x70)


def h1(doc, text, page_break=True):
    if page_break:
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


# 全文档共用的更正表（8 处口径 + 2 处规模）
COMMON = [
    ['接口数', '466 条（动作 148）', '**470 条**（动作 138，口径见注）',
     '合入 C 的库存周转/缺料预警后增加 4 条；动作接口口径统一为「路径含动词」'],
    ['测试数', '281（279 通过）', '**286 个：284 passed / 2 failed**',
     '合入 C 的 5 个用例；2 个失败是沙箱临时目录的 Excel 用例'],
    ['AGV makespan', '−62.8%（死数）', '**约 −62%**（866.7~878.7 s → 327.1 s）',
     '基线随 AGV-03 起始停放点浮动，写死数现场重跑会对不上'],
    ['视觉任务 4', '六分类 / 置信度 0.99', '**二分类**（有缺陷/无缺陷）：'
     'acc 87.16% / F1 0.9167 / 漏检 3.86%',
     '原写法是错的。C 的模型是二分类，六分类只是 W7 域内实验'],
    ['视觉样图实测', '未写', '**6 张全部判为缺陷**，置信度 0.820~0.979，19~86 ms',
     '6 张都是缺陷图，**没有 OK 图 → 误报率无法用样图证明**'],
    ['缺陷定位 recall', '「输出缺陷框」', '**recall@IoU0.5 = 0.11**', '传统方法上限，是已知短板'],
    ['OEE', '「性能率未采集」', '**三率齐全，整体 67.4%**（A 93.6 / P 74.9 / Q 96.0）',
     'D 的 W7 已实现三率，原说法过时（代码在 dw3，尚未合入 main）'],
    ['矩阵耗时', '0.45 ms', '**约 0.5 ms**（两次实测 0.45 / 0.52）', '计时随机器波动，写区间更稳'],
    ['N004→N029', '46.00 米 / 7 节点', '**46.00 米 / 8 节点**', '节点数按实际路径重算'],
    ['排产 CP-SAT', '未写', '**171 h → 118.25 h（−30.8%）**',
     'B 的 W8 成果，代码在 opt-algorithms，尚未合入 main（引用时要注明）'],
]

# ---------------------------------------------------------------- 1
p = os.path.join(BASE, '软件测试报告-v2.0.docx')
doc = Document(p)
h1(doc, '附录 A　口径更正与增补（2026-12-14，v2.1）')
para(doc, '本附录依据 scripts/verify_metrics.py 的现场实测，更正正文中已过时的数字。'
          '为什么保留原数字：文档已交付，改掉会让看过旧版的人以为「悄悄改数据」；'
          '列出来对照更可信。', 10, ORANGE)
h2(doc, 'A.1 十处口径更正')
table(doc, ['项', '正文原写法', '更正为', '原因'], COMMON,
      widths=[2.2, 3.8, 5.4, 4.0], size=8)
h2(doc, 'A.2 新增：测试口径说明')
para(doc, '`manage.py test` 只发现 165 个（它只收 Django TestCase 写法）；'
          '`pytest` 能同时收 unittest 与 pytest 两种写法，共 286 个。**以 pytest 为准。**')
para(doc, '两个失败项固定在 apps/process/tests/test_commands.py 的 Excel 用例，'
          '报 PermissionError WinError 5（受限环境写临时目录被拒），与代码逻辑无关，'
          '但**我们没在无沙箱环境验证过**，所以如实列为「环境相关失败」。', 9.5)
h2(doc, 'A.3 新增：本轮已验证过的两件事')
bullet(doc, '视觉 6 张样图实测：全部判为 defect，置信度 0.820~0.979，用时 19~86 ms。')
bullet(doc, '路网 29 节点 / 48 边全对全 841 格实测 0.52 ms；N004→N029 = 46.00 米（8 节点）。')
h2(doc, 'A.4 本轮新增的自动化工具')
table(doc, ['脚本', '作用'],
      [['scripts/verify_metrics.py', '一条命令跑出全部对外指标（规模/规范/算法实测），'
        '文档里的数必须与它一致'],
       ['scripts/check_menu_routes.py', '比对数据库菜单路径与前端路由，当前 0 条失效链接'],
       ['scripts/check_js_syntax.py', '用 node --check 解析 JS 与 .vue 的 script 段'],
       ['scripts/check_pages_contract.py', '打 17 个页面接口，验形状与动作路由'],
       ['scripts/walk_main_chain.py', '主干闭环 26 步逐步验证']],
      widths=[5.2, 9.8])
doc.save(os.path.join(BASE, '软件测试报告-v2.1.docx'))
print('  已生成 软件测试报告-v2.1.docx')

# ---------------------------------------------------------------- 2
p = os.path.join(BASE, '课程总结大报告-v1.0.docx')
doc = Document(p)
h1(doc, '附录　口径更正与项目状态更新（2026-12-14，v1.1）')
para(doc, '本附录用 scripts/verify_metrics.py 的现场实测更正正文数字，'
          '并补上中期后两个月里新完成的工作。', 10, ORANGE)
h2(doc, '一、十处口径更正')
table(doc, ['项', '正文原写法', '更正为', '原因'], COMMON,
      widths=[2.2, 3.8, 5.4, 4.0], size=8)
h2(doc, '二、中期之后新完成的工作（正文未包含）')
table(doc, ['时间', '谁', '内容'],
      [['11-17 ~ 11-30', 'A', '主干闭环 26/26 步打通；补齐 8 个占位页面；按角色待办卡片；五份文档 + 追溯矩阵'],
       ['11-23 ~ 12-14', 'D', '运行状态流水表 + OEE 日快照表 + 三率计算 + 换刀闭环 + OEE 真页面 + AGV 地图页'],
       ['12-08 ~ 12-14', 'B', 'CP-SAT 排产/派工/AGV 分配 + A* + 敏感性分析 + 设备 RandomForest + ONNX 适配器'],
       ['11-14 ~ 12-14', 'C', '视觉 T4 二分类模型（acc 87.16%）+ 库存周转与缺料预警 + 菜单种子'],
       ['12-14', 'A', '合入 C；补 ortools/sklearn/joblib 依赖；二维捏脸头像 + 个人中心；契约与菜单归一']],
      widths=[3.0, 1.6, 10.4], size=8.5)
h2(doc, '三、团队规模更新')
para(doc, '正文写「111 次提交 / 438 个文件 / 40 天」。截至 2026-12-14：'
          '提交数已明显增加（A 侧又加了 6 次合并与功能提交，C/D/B 各有新提交），'
          '后端代码 26,049 行 / 247 文件，前端 15,050 行 / 81 文件。'
          '**以 git log 与 verify_metrics.py 的输出为准**，正文的 111 次是 11-30 的快照。', 9.5)
h2(doc, '四、教训补充（第七章之外）')
bullet(doc, '「不报错但行为不对」又出现两次：DiceBear 枚举项传字符串被静默忽略；'
            'init_core 用 get_or_create 导致改 MENUS 的 path 不生效。')
bullet(doc, '「文档与代码不一致」是真风险：ER 图有 4 处状态机/字段与实现不符'
            '（详见 er-v1.md 更正表），评委拿文档对照代码就会问到。')
bullet(doc, '合并时要 diff 到底：我合 C 的分支时漏了她 4 个文件（含 seed_c_menus），'
            '事后用 git diff main...feature/c-apps 才发现。')
doc.save(os.path.join(BASE, '课程总结大报告-v1.1.docx'))
print('  已生成 课程总结大报告-v1.1.docx')

# ---------------------------------------------------------------- 3
p = os.path.join(BASE, '软件详细设计报告-v1.0.docx')
doc = Document(p)
h1(doc, '第十二章　增补：W7 设备域与 W8 优化算法（2026-12-14，v1.1）')
para(doc, '正文的第十一章止于 11-30 的取舍清单。本章补上此后两周四个人新做的设计，'
          '并说明哪些已进 main、哪些还在分支上。', 10, ORANGE)
h2(doc, '12.1 设备域新增两张表（D，未合入 main）')
para(doc, '完整字段见 docs/er-v1.md 第四节，这里只讲设计意图：', 9.5)
table(doc, ['表', '解决什么问题', '关键约束'],
      [['eq_equipment_status_log', 'OEE 需要「时间账本」：设备每分钟在跑还是在停、为什么停。'
        '原来只有台账 status（当前值），没有历史',
        '部分唯一索引 `uk_statuslog_open_per_eq`：一台设备同时只能有一段未结束'],
       ['eq_oee_record', '按日快照 A/P/Q/OEE，避免每次看板都重算',
        '`UNIQUE(equipment_id, stat_date)`：重算幂等']],
      widths=[4.2, 7.4, 3.4], size=8.5)
h2(doc, '12.2 OEE 计算口径（答辩必看）')
para(doc, 'A = run_minutes / planned_minutes（off 不计入 planned）')
para(doc, 'P = output_qty / (ideal_capacity_per_hour × run_minutes / 60)')
para(doc, 'Q = good_qty / output_qty　　　OEE = A × P × Q')
para(doc, '三条硬口径：off 不算计划时间；planned=0 返回 0 不返回 100%；'
          'P>1 只告警不截断。理由见 er-v1.md 4.4。', 9.5)
h2(doc, '12.3 优化算法上位替代（B，未合入 main）')
table(doc, ['模块', '做法', '与原来比'],
      [['排产 solve_plan', '规则版先保可行，CP-SAT 在可行解上优化 makespan 与换型，'
        '超时/失败回退规则版', '171 h → 118.25 h（−30.8%，演示数据）'],
       ['派工 optimize_dispatch', 'CP-SAT 整张工单一起分配，先压最大个人负载再优先高技能',
        '只均衡任务数（人员仍是无限产能）'],
       ['AGV optimize_assignment', 'CP-SAT 分配 + 排序（完整路线模型），只在与贪心比较更优时采用',
        '12 单：makespan −1.2%，空驶 −17.8%'],
       ['路径 astar', 'A* + 坐标欧氏距离启发', '结果与 Dijkstra 完全一致，29 节点收益有限'],
       ['设备 ml_monitor', 'RandomForest 三态分类，无模型时回退阈值',
        '需部署机训练一次（模型文件不入库）'],
       ['视觉 backend', 'ONNX 推理适配器，无权重时回退传统 CV',
        '**不能声称 CNN 已上线**']],
      widths=[3.6, 7.0, 4.4], size=8.5)
h2(doc, '12.4 头像与个人中心（A，已合入 main）')
para(doc, '设计要点：**只存配置不存图片**。`core_user` 加 `avatar_style`(varchar 24) 与 '
          '`avatar_config`(JSON)；渲染在前端用 DiceBear 本地包完成，无网络请求、离线可用。')
para(doc, '为什么不在 `/users/{id}/` 上做：改自己的头像/密码不该要 `system:user` 权限码，'
          '操作工也要能改；放 `/core/me/` 的 POST 天然只能改自己。', 9.5)
para(doc, '素材授权已按 node_modules 里的 LICENSE 原文核实并登记在 '
          'THIRD-PARTY-NOTICES.md（avataaars「个人与商用免费」、open-peeps CC0、'
          'personas CC BY 4.0）。', 9.5)
h2(doc, '12.5 规模更新')
table(doc, ['项', '正文（11-30）', '现在（12-14）'],
      [['数据模型 / 表', '68 / 88', '68 / 88'],
       ['业务接口', '466', '**470**'],
       ['路由 / vue 文件', '51 / —', '55 / 52'],
       ['后端代码', '25,104 行 / 239 文件', '26,049 行 / 247 文件'],
       ['前端代码', '14,255 行 / 77 文件', '15,050 行 / 81 文件'],
       ['测试', '281（279 通过）', '**286（284 通过 / 2 环境失败）**']],
      widths=[3.6, 5.4, 6.0], size=8.5)
doc.save(os.path.join(BASE, '软件详细设计报告-v1.1.docx'))
print('  已生成 软件详细设计报告-v1.1.docx')

# ---------------------------------------------------------------- 4
p = os.path.join(BASE, '用户手册-v1.0.docx')
doc = Document(p)
h1(doc, '第十三章　增补：个人中心与二维头像（2026-12-14，v1.1）')
para(doc, '本章对应本轮新增的功能。入口不在侧边栏，而是**右上角账号下拉 → 个人信息**。', 10, ORANGE)
h2(doc, '13.1 换一个头像（捏脸）')
para(doc, '1. 点右上角你的名字 → 下拉菜单里选「个人信息」，进入 /#/system/profile。')
para(doc, '2. 左边是大预览，右边是一排维度标签：发型 / 眼睛 / 眉毛 / 嘴巴 / 胡子 / '
          '配饰 / 衣服 / 衣服图案 / 外框 / 肤色 / 发色 / 背景色 ……')
para(doc, '3. 点任一标签，下方出现该维度的缩略图，点一个即**即时预览**（还没保存）。')
para(doc, '4. 不想一个个挑就点「随机一个」，再在预览上微调。')
para(doc, '5. 右上角「风格」下拉可切换三套素材：卡通 / 线描 / 简约。')
para(doc, '6. 满意后点 **保存头像** —— 右上角的小头像会立刻跟着变，不用刷新页面。')
h2(doc, '13.2 改密码')
para(doc, '同一页右侧「修改密码」：填原密码 + 新密码（至少 6 位）+ 确认。')
para(doc, '**改完会被强制退出登录**，需要用新密码重新进 —— 这是安全惯例，不是 bug。', 9.5)
h2(doc, '13.3 谁能改、能改谁')
table(doc, ['问题', '答案'],
      [['操作工能改自己头像吗', '**能**。这个接口不需要「系统管理」权限'],
       ['能改别人的头像吗', '**不能**。只能改自己（接口只操作当前登录账号）'],
       ['管理员能帮别人改吗', '目前不能。如需要，得在用户管理页加一个入口'],
       ['头像会存在哪', '数据库里只存「风格 + 配置」（几百字节），图片是前端实时画的']],
      widths=[4.6, 10.4])
h2(doc, '13.4 素材从哪来（有人会问）')
para(doc, '头像素材来自开源库 DiceBear 的 avataaars / open-peeps / personas 三套，'
          '已装成本地依赖，**不联网**。授权核对与原文见仓库根目录 THIRD-PARTY-NOTICES.md：'
          'avataaars「个人与商用免费」、open-peeps「CC0 1.0」、personas「CC BY 4.0（需署名）」。', 9.5)
doc.save(os.path.join(BASE, '用户手册-v1.1.docx'))
print('  已生成 用户手册-v1.1.docx')

# ---------------------------------------------------------------- 5
p = os.path.join(BASE, '需求分析报告-v2.0.docx')
doc = Document(p)
h1(doc, '八、增补：本轮新功能与需求状态更新（2026-12-14，v2.1）')
para(doc, '本附录记录 11-30 之后新增的功能，以及对既有需求条目的状态调整。', 10, ORANGE)
h2(doc, '8.1 新增功能（原 93 条需求之外）')
table(doc, ['功能', '对应原需求', '说明'],
      [['二维捏脸头像', 'REQ-M01-01 用户管理（延伸）',
        '16 个维度、数百种组合、三套素材；实际是「用户档案」的自然延伸'],
       ['个人中心（改密码 / 头像）', 'REQ-M01-01',
        '走 /core/me/，不需要系统管理权限；改密码后强制重登'],
       ['按角色待办卡片', 'REQ-M12-01 全厂总览看板',
        '7 个岗位看到各自的待办；超管裁剪到 12 张'],
       ['库存周转率与缺料预警接口', 'REQ-M06-07 安全库存预警',
        '**状态由「部分」→「完成」**（原缺预警入口，现已有聚合接口）'],
       ['AGV 地图动画（D，未合）', 'REQ-M11-07 位置与路径可视化',
        '代码在 dw3，合入后此项由「完成」保持，但演示效果增强']],
      widths=[4.0, 4.6, 6.4], size=8.5)
h2(doc, '8.2 需求状态调整（总表）')
table(doc, ['类别', '11-30 定稿', '12-14 更新', '依据'],
      [['完成', '59', '**60**', 'M06-07 安全库存预警：缺料预警接口已交付'],
       ['部分完成', '25', '**24**', '同上（该条移出「部分」）'],
       ['未做', '9', '9', '无变化'],
       ['合计', '93', '93', '新增功能属于延伸，不改需求条目数']],
      widths=[2.6, 3.4, 3.4, 5.6], size=8.5)
h2(doc, '8.3 完成率口径（避免答辩被问住）')
para(doc, '完成 60 条占 64.5%；把「部分完成」算进来，主功能覆盖率 **90.3%**。'
          '两个数都要能解释：前者是「严格达标」，后者是「有东西可用」。', 9.5)
h2(doc, '8.4 仍未做的 9 条（不变）')
para(doc, '5 条需求本身标注拓展/第二代；1 条需扫码枪（扫码上架）；3 条工期主动砍'
          '（急单重排冻结区、排班表、自检首件）。详见需求追溯矩阵 xlsx。', 9.5)
doc.save(os.path.join(BASE, '需求分析报告-v2.1.docx'))
print('  已生成 需求分析报告-v2.1.docx')
