# -*- coding: utf-8 -*-
"""生成《给BCD的任务分配 v3.0》—— 反映 12-14 本轮完成后的新分工。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from docx import Document                                        # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT                    # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH                     # noqa: E402
from docx.oxml import OxmlElement                                 # noqa: E402
from docx.oxml.ns import qn                                       # noqa: E402
from docx.shared import Cm, Pt, RGBColor                          # noqa: E402

OUT = (r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
       r'\给BCD的任务分配-v3.0.docx')
NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
RED = RGBColor(0xB0, 0x2A, 0x1E)
GREEN = RGBColor(0x1E, 0x7B, 0x4F)
GREY = RGBColor(0x60, 0x66, 0x70)
BLACK = RGBColor(0x22, 0x22, 0x22)


class Doc:
    def __init__(self):
        self.d = Document()
        s = self.d.sections[0]
        s.page_width, s.page_height = Cm(21.0), Cm(29.7)
        s.left_margin = s.right_margin = Cm(1.9)
        s.top_margin = s.bottom_margin = Cm(1.8)
        n = self.d.styles['Normal']
        n.font.name = '宋体'
        n.font.size = Pt(10)
        n.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        n.paragraph_format.line_spacing = 1.42
        n.paragraph_format.space_after = Pt(5)

    def title(self, text, size=18, color=None):
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.bold = True
        r.font.color.rgb = color or NAVY
        r.font.name = '微软雅黑'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

    def center(self, text, size=10, color=None):
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.color.rgb = color or GREY

    def h1(self, text):
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(13)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.size = Pt(13.5)
        r.font.bold = True
        r.font.color.rgb = NAVY
        r.font.name = '微软雅黑'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

    def h2(self, text):
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(9)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.size = Pt(11)
        r.font.bold = True
        r.font.color.rgb = TEAL
        r.font.name = '微软雅黑'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

    def p(self, text, size=10, color=None, bold=False):
        para = self.d.add_paragraph()
        r = para.add_run(text)
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color or BLACK

    def b(self, text, size=9.5):
        para = self.d.add_paragraph(style='List Bullet')
        para.paragraph_format.space_after = Pt(2)
        r = para.add_run(text)
        r.font.size = Pt(size)

    def table(self, headers, rows, widths=None, size=8.5):
        t = self.d.add_table(rows=1, cols=len(headers))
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
        self.d.add_paragraph().paragraph_format.space_after = Pt(1)

    def save(self, name):
        path = os.path.join(r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档', name)
        self.d.save(path)
        print('  已生成 %-40s %5.1f KB' % (name, os.path.getsize(path) / 1024))


d = Doc()
d.title('SmartWorks 任务分配单')
d.center('版本 v3.0　｜　2026-12-14 晚　｜　按「批次」组织，一批验收通过再开下一批')
d.center('本轮变化：main 已合 C（含补合 4 个文件）、依赖补齐、头像与个人中心完成、契约与菜单归一', 9.5)

d.h1('〇、本轮 A 已经做完的（不用再做）')
d.table(['#', '事项', '结果'],
        [['1', '合 C 的 feature/c-apps', '已合 8c7d382，又补合被漏掉的 4 个文件（含 seed_c_menus）'],
         ['2', '补 ortools / scikit-learn / joblib', '写进 requirements.txt，注释说明「不装会静默回退」'],
         ['3', '二维捏脸头像 + 个人中心', '16 维 × 数百种组合；顶栏显示；`/system/profile` 改头像与密码'],
         ['4', '契约补齐', 'api-contract 加 2.13（D 的 8 个接口）与 2.14（B 的 8 处参数扩展）'],
         ['5', '错误码登记', '14311~14314、14221~14222 已进 error-codes.md，并写了号段占用经验'],
         ['6', 'ER 图更新与更正', '补 2 张新表 + 3 处字段；**更正 4 处与实现不符的状态机描述**'],
         ['7', '菜单归一', '仓储 7 条 code 改为 C 的 `inventory_*`；4 处页面路径改为 C 的新页面；init_core 改成真 upsert'],
         ['8', 'api-status.md 重写', '上一版停在 11-15，多数模块写「未开始」，已按实测重写'],
         ['9', '新增菜单↔路由检查脚本', '`scripts/check_menu_routes.py`：当前 **0 条失效链接**']],
        widths=[0.8, 5.0, 9.4])

d.h1('一、main 当前的真实状态（谁都可以核对）')
d.table(['项', '数值', '怎么核'],
        [['数据模型 / 表', '68 / 88', '`manage.py check_schema`'],
         ['业务接口', '466 条', '`/api/v1/` 叶子路径'],
         ['页面', '57 个（51 路由，占位 0）', 'router 统计'],
         ['测试', '**284 passed / 2 failed**', '`pytest -o addopts="" -q`（2 个是沙箱 Excel 用例）'],
         ['字段规范', '68 模型 0 违规', '`manage.py check_schema`'],
         ['菜单 ↔ 路由', '**0 条失效链接**', '`scripts/check_menu_routes.py`'],
         ['未合并分支', 'D 的 dw3（19 提交）、B 的 opt-algorithms（5 提交）', '`git log origin/main..origin/dw3`']],
        widths=[3.0, 6.0, 6.2])

d.h1('二、D（设备 / 物流 / 成品仓）')

d.h2('第一批 —— 解 PR #3（最高优先，其他人都等着）')
d.table(['#', '任务', '验收标准'],
        [['D-1', '解 PR #3 的 7 个冲突。原则：**以 main 为底**，把你的 W7 路由/API/迁移并进去',
          '你的 dw3 上 `git merge main` 零冲突，且 244 测试仍全绿'],
         ['D-2', '合完后在群里报三样：合并提交号、迁移文件名、测试输出最后 3 行',
          '我能在 main 上 `git show` 看到，并能跑通迁移']],
        widths=[1.2, 8.4, 5.8])

d.h2('第二批 —— OEE 精度')
d.table(['#', '任务', '为什么'],
        [['D-3', 'OEE 产量从「按工序类型近似分摊」改成「按 operation.equipment_id 实测」',
          'B 已确认 `pl_work_order_operation.equipment_id` 存在。改完这条局限就能从报告里删掉'],
         ['D-4', 'OEE 页把「P>1 只告警不截断」显示出来', '现在只在后端告警，页面看不到异常，等于白告警'],
         ['D-5', 'AGV 地图加「装卸停留」时间', '现在只按里程/车速算，动画比实际快']],
        widths=[1.2, 8.0, 6.2])

d.h1('三、B（工艺与计划）')

d.h2('第一批 —— 自证 CP-SAT 真在跑')
d.table(['#', '任务', '验收标准'],
        [['B-1', '贴 `benchmark_schedule` 的真实输出：求解状态、目标值、用时、换型次数',
          '输出里 solver 显示 cp-sat（不是 `reason: ortools_not_installed`）'],
         ['B-2', '确认 requirements 里三行版本号对不对（我补的 ortools>=9.10 / scikit-learn>=1.5 / joblib>=1.4）',
          '你在自己机器上 `pip install -r requirements.txt` 后能跑通 benchmark'],
         ['B-3', '合并到我 main 之后，把你加的 4 个页面算法开关**重新贴一遍**',
          '以 main 为底，别整份覆盖 PathPlanner.vue（那页有我的 SVG 交互）']],
        widths=[1.2, 8.4, 5.8])

d.h2('第二批')
d.table(['#', '任务', '为什么重要'],
        [['B-4', '排产加「人员有限产能」约束（现在 4 个工人能同时干 10 道工序）', '这是 CP-SAT 目前最大的失真'],
         ['B-5', 'CP-SAT 结果加可解释输出：每道工序为什么排在这台设备上', '被问「凭什么这么排」要能答']],
        widths=[1.2, 8.0, 6.2])

d.h1('四、C（执行与质量）')

d.h2('第一批 —— 视觉指标')
d.table(['#', '任务', '验收标准'],
        [['C-1', '**加 OK 图做误报率测试**（现在只有 6 张缺陷图，误报率无法证明）',
          '给一张混淆矩阵（TP/FP/FN/TN）+ 误报率；样本里必须有 OK 图'],
         ['C-2', 'T4 冲 90%：acc 87.16% → ≥90%，漏检 < 5%',
          '同一测试集对比，给新旧两组数字'],
         ['C-3', 'T5 缺陷定位 recall 只有 0.11，换方法再试',
          '目标 recall@IoU0.5 ≥ 0.3；达不到就写清「传统法上限」并给下一步方案']],
        widths=[1.2, 8.4, 5.8])

d.h2('第二批')
d.table(['#', '任务', '为什么'],
        [['C-4', '按已定方案改 1 处：成品入库以 D 的 models_finished 为唯一入口',
          '你的 inbound + biz_type=produce 保留但不挂页面，否则库存流水会重复记账'],
         ['C-5', '报工表加 equipment_id（如果 D 嫌 operation 那条路不好走）',
          '这是 OEE 精确化最直接的根；与 D-3 二选一即可']],
        widths=[1.2, 8.0, 6.2])

d.h1('五、A（我自己）—— 接下来这批')
d.table(['#', '任务', '说明'],
        [['A-1', 'M4 体验层：深浅色模式 + 3 套主题（科技深色/白金黑金/可爱）', '主题用 CSS 变量驱动，头像背景色跟着变'],
         ['A-2', '工厂 logo + slogan（手写 SVG）', '不引外部素材，避免授权问题'],
         ['A-3', '合 D 的 PR #3（等 D-1 完成后验收）', '合完立刻跑 26/26 闭环 + 全量测试'],
         ['A-4', '合 B 的 opt-algorithms（等 B-1 完成后）', '合完重跑 benchmark 核数字'],
         ['A-5', 'M2 数字口径统一：8 处矛盾整改 + 五份文档同步更新', '测试报告/大报告/详设里的旧数字全部改掉']],
        widths=[1.2, 9.0, 4.8])

d.h1('六、这批的依赖关系（谁等谁）')
d.table(['等待方', '被等方', '等什么', '卡住的后果'],
        [['D-1（解冲突）', '—', '无前置，立刻可做', '整个 M1 合并卡住'],
         ['B-1（贴输出）', '—', '无前置', 'B 的 5 个提交不敢合（怕是回退版）'],
         ['A-3（合 D）', 'D-1', 'D 解完冲突', '设备域 2 表 8 接口进不了 main'],
         ['A-4（合 B）', 'B-1', 'B 证明真跑 CP-SAT', 'CP-SAT/A*/RF 进不了 main'],
         ['A-2（logo）', '—', '无前置', '—'],
         ['C-1（误报率）', 'C 自己找 OK 图', '需 NEU-DET 的 OK 样本', '视觉指标不完整']],
        widths=[3.0, 2.4, 4.6, 5.4])

d.h1('七、三条不变的规矩')
d.b('证据制：交付必须给 commit 哈希 / 一条能跑的命令 / 一个页面 URL / 文件路径+函数名，否则算没做。')
d.b('可选依赖必须写进 requirements：不写的后果是「不报错但行为不对」（ortools 静默回退已踩过）。')
d.b('动别人模块先说一声：这轮有 8 个文件是 D 和 B 同时改的，合并全靠人工判。')

d.p('')
d.p('一句话：这批只盯两件事 —— D 把 PR 解掉、B 把 CP-SAT 证明掉。'
    '这两件完成，M1（四个人一条主干）就通了，剩下才是加功能。', 10.5, NAVY, True)

d.save('给BCD的任务分配-v3.0.docx')
