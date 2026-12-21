# -*- coding: utf-8 -*-
"""一次生成三份文档：
  1. 给BCD的任务分配-v1.0.docx
  2. 给BCD的信息同步-v1.0.docx
  3. 平台总体计划-v1.0.docx（给组长自己看）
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

OUTDIR = r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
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
        return para

    def b(self, text, size=9.5):
        para = self.d.add_paragraph(style='List Bullet')
        para.paragraph_format.space_after = Pt(2)
        r = para.add_run(text)
        r.font.size = Pt(size)

    def code(self, lines, size=8.5):
        para = self.d.add_paragraph()
        para.paragraph_format.left_indent = Cm(0.5)
        para.paragraph_format.space_before = Pt(2)
        para.paragraph_format.space_after = Pt(6)
        r = para.add_run('\n'.join(lines))
        r.font.name = 'Consolas'
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)

    def table(self, headers, rows, widths=None, size=8.5, fill='162E58'):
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
        self.d.add_paragraph().paragraph_format.space_after = Pt(1)

    def save(self, name):
        path = os.path.join(OUTDIR, name)
        os.makedirs(OUTDIR, exist_ok=True)
        self.d.save(path)
        print('  已生成 %-38s %5.1f KB' % (name, os.path.getsize(path) / 1024))


# ============================================================ 文档 1
d = Doc()
d.title('SmartWorks 任务分配单')
d.center('版本 v2.0　｜　2026-12-14　｜　按「批次」而不是日期组织：一批做完验收通过再开下一批')
d.center('基线：main 已合入 C 的视觉 T4 模型（284 测试通过 / 68 模型 0 规范违规）', 9.5)

d.h1('〇、读之前要知道的三件事')
d.table(['#', '规则', '为什么'],
        [['1', '一批只做 2~3 项，做完在群里报「做了什么 + 证据 + 能不能演示」', '上一轮的问题是：一口气说做了 10 项，其中一半没推代码'],
         ['2', '每项必须有证据：commit 哈希 / 一条能跑的命令 / 一个页面 URL', '没有证据 = 没做，不进验收'],
         ['3', '动了别人模块的，先在群里说一声再动', 'B 动了 D 的 logistics/equipment，合并时多花了半天']],
        widths=[0.8, 8.0, 6.6])

d.h1('一、B（工艺与计划）')

d.h2('第一批（做完就报，不用等其他人）')
d.table(['#', '任务', '验收标准'],
        [['B-1', '核对 requirements.txt：我已在 main 补了 ortools / scikit-learn / joblib 三行，'
                '你确认版本号对不对，并在你那台机器上 pip install 后跑一次',
          '`python manage.py benchmark_schedule --date 2026-11-26 --time-limit 10` 输出里\n'
          'solver 显示 cp-sat（不是 rule-fallback）'],
         ['B-2', '把 benchmark 的**真实输出**贴到群里：求解状态、目标值、用时、换型次数',
          '能看见「规则版 vs CP-SAT」两组数字，且 CP-SAT 更优'],
         ['B-3', '合并后对齐前端 4 个页面：我合 main 时以 main 为底，'
                '你要把你加的算法开关**重新贴一遍**，不要整份覆盖 PathPlanner.vue',
          '4 个页面各自有下拉；PathPlanner 的 SVG 交互仍在']],
        widths=[1.2, 8.4, 5.8])

d.h2('第二批（等第一批验收后）')
d.table(['#', '任务', '为什么这个重要'],
        [['B-4', '排产加「人员有限产能」约束（现在人员是无限产能，只按技能匹配）',
          '这是 CP-SAT 目前最大的失真：4 个工人能同时干 10 道工序'],
         ['B-5', 'CP-SAT 结果加「可解释性输出」：每道工序为什么排在这台设备上',
          '答辩被问「凭什么这么排」时要能答']],
        widths=[1.2, 8.0, 6.2])

d.h2('第三批（可做可不做，看剩多少时间）')
d.table(['#', '任务', '说明'],
        [['B-6', '预测改 walk-forward 交叉验证（替代固定末 8 周 holdout）', '消除权重过拟合质疑'],
         ['B-7', 'AGV 时间窗与充电排队建模', '现在没建模，是已知限制']],
        widths=[1.2, 8.0, 6.2])

d.h1('二、D（设备 / 物流 / 成品仓）')

d.h2('第一批')
d.table(['#', '任务', '验收标准'],
        [['D-1', '解 PR #3 的 7 个冲突（以 main 为底，并入你的 W7 路由/API/迁移）',
          '`git merge main` 在你的 dw3 上零冲突，且 244 测试仍全绿'],
         ['D-2', 'OEE 产量归集：从「按工序类型近似分摊」改成「按 operation.equipment_id 实测」',
          'B 已确认 `pl_work_order_operation.equipment_id` 存在；改完后 OEE 页的 P 值'
          '从「近似」变成「实测」，报告里那条局限可以删'],
         ['D-3', 'OEE 页把「P>1 只告警不截断」在界面上显示出来',
          '现在只在后端告警，页面看不到异常，等于白告警']],
        widths=[1.2, 8.4, 5.8])

d.h2('第二批')
d.table(['#', '任务', '为什么'],
        [['D-4', 'AGV 地图加「装卸停留」时间', '现在只按里程/车速算，不含装卸，动画比实际快'],
         ['D-5', '状态流水接告警：critical 告警自动切 down 段', '现在换型/停机靠人点，数据不全']],
        widths=[1.2, 8.0, 6.2])

d.h1('三、C（执行与质量）')

d.h2('第一批')
d.table(['#', '任务', '验收标准'],
        [['C-1', '视觉 T4 冲 90%：加负样本（OK 图）做误报率测试，'
                '现在只有 6 张缺陷图，误报率无法证明',
          '给一张混淆矩阵（TP/FP/FN/TN）+ 误报率，样本里要有 OK 图'],
         ['C-2', 'T5 缺陷定位 recall 只有 0.11，换方法再试',
          '目标 recall@IoU0.5 ≥ 0.3；达不到就写清「传统法上限」并给出下一步'],
         ['C-3', '按决定改 1 处：成品入库以 D 的 models_finished 为唯一入口',
          '你的 inbound + biz_type=produce 保留但不挂页面，库存流水不重复']],
        widths=[1.2, 8.4, 5.8])

d.h2('第二批')
d.table(['#', '任务', '为什么'],
        [['C-4', '报工表加 equipment_id（OEE 精确化的根）', 'D 的 OEE 现在只能近似摊，加了就是实测'],
         ['C-5', 'GC10-DET（金属 10 类 3570 张）接入与重训', '数据量是现在 1800 张的 2 倍，且是金属材质']],
        widths=[1.2, 8.0, 6.2])

d.h1('四、A（组长）')
d.table(['#', '任务', '状态'],
        [['A-1', '补 requirements 三行', '✅ 已完成（main 615b7bd）'],
         ['A-2', '合 C 的预演分支 8c7d382', '✅ 已完成（main 38f61cf，284 测试通过）'],
         ['A-3', '合 D 的 PR #3', '等 D 解冲突'],
         ['A-4', '合 B 的 opt-algorithms', '等 B 确认依赖与 benchmark'],
         ['A-5', '契约补齐：6 路由 + 2 表 + 6 错误码 + ER 图', '待做'],
         ['A-6', '菜单归一：删我 init_core 里与 C 重复的 inv_*，保留 C 的 inventory_*', '待做'],
         ['A-7', '更新 docs/api-status.md（还写着 C 未开始、B 未开始）', '待做'],
         ['A-8', '主题系统（深浅色 + 3 套主题）、用户中心、logo/slogan', '见《平台总体计划》']],
        widths=[1.2, 9.6, 4.8])

d.save('给BCD的任务分配-v2.0.docx')


# ============================================================ 文档 2
d = Doc()
d.title('SmartWorks 信息同步单')
d.center('版本 v2.0　｜　2026-12-14　｜　已拍板的决定、统一的口径、必须守的规则')

d.h1('一、五个已拍板的决定（不用再讨论）')
d.table(['#', '决定', '理由'],
        [['1', '菜单以 C 的 `seed_c_menus`（`inventory_*` 前缀）为准，'
              'A 删掉 `init_core` 里重复的 `inv_*`',
          '同一路径两个 code 会重复插菜单，侧边栏出现两条一样的'],
         ['2', '成品入库以 D 的 `models_finished` 为唯一入口',
          'A 在 11-30 打通的闭环走的是它；两套并存会让库存流水重复记账'],
         ['3', 'OEE 页用 D 的 `OeeAnalysis.vue`（真三率），A 删掉自己的 `OeeBoard.vue`',
          'D 的有 A/P/Q 三率 + 换刀闭环；A 那版只有两率'],
         ['4', '重复页面：设备台账 / AGV 台账用 D 的，库龄分析用 A 的',
          '表格页 D 写得更全（341/339 行 vs 191/175）；库龄 A 那版已测通'],
         ['5', '演示统一用 A 的启动方式（`3-启动系统.bat`，5173 + 8000）',
          'D 的 8090 单端口网关现场会打架；五份文档和脚本都固化了这套']],
        widths=[0.8, 8.0, 6.6])

d.h1('二、八个必须统一的口径')
d.p('这张表是答辩的唯一口径。**任何材料里出现别的数字，都按这张改。**', 10, ORANGE, True)
d.table(['项', '统一写', '不再使用'],
        [['AGV makespan', '约 −62%（866.7~878.7 s 起算 → 327.1 s）', '−62.8% 这个死数'],
         ['排产 CP-SAT', '171 h → 118.25 h（−30.8%，当前演示数据）', '—'],
         ['AGV CP-SAT', 'makespan 只 −1.2%，**空驶 −17.8%**（主要省空驶）', '不夸大工期收益'],
         ['预测 MAPE', '单产品最优 2.49%；六产品平均 3.66% → 3.22%（两个都标口径）',
          '只写 2.49% 不提口径'],
         ['视觉 T4', '**二分类**（有缺陷/无缺陷），acc 87.16% / F1 0.9167 / 漏检 3.86%',
          '「六分类」「置信度 0.99」'],
         ['视觉 T5', '定位 recall@IoU0.5 = 0.11（传统法上限）', '「输出缺陷框」含糊说法'],
         ['CNN 尝试', '已试，acc 88.92% 但漏检 9.74%，**不采用**', '「已上线深度学习」'],
         ['OEE', '整体 67.4%（A 93.6 / P 74.9 / Q 96.0）', '「性能率未采集」']],
        widths=[2.6, 9.4, 4.0], size=8)

d.h1('三、三条必须守的规则')
d.h2('规则 1：证据制')
d.p('交接时必须给以下之一，否则算没做：commit 哈希 / 一条能跑出结果的命令 / 一个页面 URL / 文件路径+函数名。')
d.p('上一轮的教训：D 的初版交接单写「W7 完成」，但代码当时没推上去，我按缓存判断说「不在」，两边白折腾一轮。')

d.h2('规则 2：可选依赖必须写进 requirements')
d.p('B 的 CP-SAT 用了 try/except：没装 ortools 时不报错，而是静默回退规则版'
    '（返回 `reason: ortools_not_installed`）。演示时点「CP-SAT 优化」看起来正常，'
    '实际跑的是规则版。**这种静默降级比崩溃更难发现。**')
d.p('已补进 main（`615b7bd`）：`ortools>=9.10`、`scikit-learn>=1.5`、`joblib>=1.4`。'
    '`onnxruntime` 保持注释（无训练权重，装不上不影响功能）。', 9.5)

d.h2('规则 3：动别人模块先说一声')
d.p('本轮实例：B 动了 D 的 `logistics/equipment`（8 个文件重叠），'
    '合并时要人工判；D 和 A 都做了同样的 3 个页面 + OEE 页。')

d.h1('四、当前分支与合并状态')
d.table(['分支', '提交数', '状态', '谁处理'],
        [['main', '—', '已合入 C 的视觉 T4 模型（284 测试通过）', 'A'],
         ['origin/dw3（D）', '19 条', 'PR #3 待解冲突（7 文件）', 'D 解，A 验收'],
         ['origin/feature/opt-algorithms（B）', '5 条', '待确认依赖与 benchmark 输出', 'B 先自证，A 合'],
         ['origin/feature/c-apps（C）', '6 条', '✅ 已合入 main', '—']],
        widths=[4.6, 2.0, 6.2, 3.2])

d.h1('五、已知限制清单（答辩前不要忘）')
d.table(['#', '限制', '影响', '谁能改进'],
        [['1', '视觉 T5 定位 recall 只有 0.11', '缺陷位置只能粗略框', 'C'],
         ['2', '视觉只有 6 张缺陷图，没有 OK 图', '**误报率无法用样图证明**', 'C'],
         ['3', 'OEE 产量按工序类型近似分摊', '单台设备 P 值会失真', 'D（等 operation.equipment_id）'],
         ['4', '排产人员是无限产能', '4 个工人能同时干 10 道工序', 'B'],
         ['5', 'AGV 无时间窗/充电排队', '多车排队场景不准', 'B'],
         ['6', '换型时间 30 对是估算', '敏感性分析显示 ±50% 只影响 makespan ±0.3%', '无法改进（无实测数据）'],
         ['7', '只到批次级追溯，无单件', '查不到单件', '需扫码枪'],
         ['8', '本地路径含中文时 `cv2.imread` 静默返回 None', '批量导入图片会全失败',
          '已确认上传接口用的是 `imdecode`，安全；但任何人写脚本要注意']],
        widths=[0.8, 4.6, 5.4, 4.6], size=8.5)

d.save('给BCD的信息同步-v2.0.docx')


# ============================================================ 文档 3
d = Doc()
d.title('SmartWorks 平台总体计划')
d.center('版本 v1.0　｜　2026-12-14　｜　只谈做平台，不谈截止日与材料')
d.center('按依赖顺序排里程碑：前一关不过，后一关不开始', 9.5)

d.h1('一、现在站在哪')
d.table(['维度', '状态'],
        [['代码在谁手里', '四个人都有，分散在 main（A+C）、dw3（D）、opt-algorithms（B）'],
         ['主干 main', '已合 C（视觉 T4 + 库存周转 + 菜单种子），284 测试通过、68 模型 0 规范违规'],
         ['未合', 'D 的 19 条（PR #3 待解冲突）、B 的 5 条（待确认依赖）'],
         ['跑得起来的', '主干闭环 26/26 步、视觉上传判定、AGV 调度、排产、预测（都是各自口径）'],
         ['不能说的', '「六分类视觉」「CNN 已上线」「性能率未采集」「−62.8% 死数」']],
        widths=[3.0, 12.2])

d.h1('二、六个里程碑（按依赖顺序，不按日期）')

d.h2('M1 合并收口 —— 四个人一条主干')
d.table(['要做', '谁', '完成标志'],
        [['合 D 的 PR #3', 'D 解，A 验', 'main 上设备域 2 张新表 + 8 接口 + OEE 三率页可跑'],
         ['合 B 的 opt-algorithms', 'B 自证，A 合', 'benchmark 显示 solver=cp-sat'],
         ['契约补齐 + 菜单归一', 'A', 'api-contract / error-codes / ER 图与代码一致；侧边栏无重复项'],
         ['全量回归', 'A', '284+ 测试通过、26/26 闭环、npm build 通过']],
        widths=[5.0, 2.8, 7.4])
d.p('M1 不完成，后面所有功能都在流沙上做。', 9.5, ORANGE, True)

d.h2('M2 数字可信 —— 每个指标都能复跑')
d.table(['要做', '谁'],
        [['八项口径统一进代码与页面（见信息同步单第二节）', 'A'],
         ['视觉加 OK 图做误报率（6 张缺陷图不够）', 'C'],
         ['OEE 产量改按 operation.equipment_id 实测', 'D'],
         ['写一个 verify_metrics.py：一条命令跑出全部指标并打印', 'A']],
        widths=[10.6, 4.6])
d.p('为什么排这么前：答辩只有一个小时，老师必然抽查数字。现在有 8 处口径互相矛盾。', 9.5)

d.h2('M3 算法补缺 —— 从「能跑」到「够好」')
d.table(['缺口', '现状', '目标', '谁'],
        [['视觉 T4', 'acc 87.16%', 'acc ≥ 90%、漏检 < 5%、有误报率', 'C'],
         ['视觉 T5', 'recall@IoU0.5 = 0.11', '≥ 0.3 或给出明确的下一步方案', 'C'],
         ['排产', '人员无限产能', '加人员有限产能约束', 'B'],
         ['AGV', '无时间窗/充电排队', '至少加充电排队（电量约束已有一半）', 'B'],
         ['追溯', '批次级', '批次级保持，写清单件级前提（扫码枪）', '—']],
        widths=[2.6, 4.4, 5.4, 2.8])
d.p('这一层是「算法优化」，也是你们想做的第一件事。我的判断：值得做，但必须排在 M1、M2 之后。', 9.5)

d.h2('M4 体验层 —— 主题、深浅色、logo')
d.table(['项', '建议做法', '工时'],
        [['深浅色模式', 'Element Plus CSS 变量 + 一个 data-theme 属性切换；记住用户选择', '1~2 人日'],
         ['主题 3 套', '科技深色 / 白金黑金 / 可爱（不做 6 套，做 3 套并用变量驱动）', '3~4 人日'],
         ['工厂 logo + slogan', '手写 SVG（不用 AI 生图，避免风格不统一）', '0.5 人日'],
         ['头像', '**做头像选择器**（12 个预置 SVG + 色板），**不做捏脸**', '1~2 人日']],
        widths=[3.0, 8.6, 3.6])
d.p('为什么不做捏脸：要么引第三方库（体积大、风格不可控），要么自己写 canvas 分层（工期按周算）。'
    '预置头像 + 色板能达到 90% 的「个性化感」，成本 1/5。', 9.5)

d.h2('M5 功能扩展 —— 用户中心、轻量采购')
d.table(['项', '做什么', '工时', '优先级'],
        [['用户中心', '个人中心页：改密码 / 头像 / 主题 / 通知偏好 / 我的待办', '1~2 人日', '高'],
         ['轻量采购', '采购申请 → 采购单 → 到货入库 → 对账；**不做询价/比价/合同**', '4~6 人日', '中'],
         ['全量采购', '供应商报价、比价、合同、发票、付款', '2~3 周', '**不做**（已写进非目标）'],
         ['客户门户', '客户自助下单 / 查进度', '另做一个平台', '**暂不做**（你也说不急）']],
        widths=[2.4, 8.2, 2.4, 2.2])

d.h2('M6 数据与算法迭代')
d.table(['项', '说明', '前置条件'],
        [['GC10-DET（金属 10 类 3570 张）', 'C 提的下一步；比现在 1800 张大一倍，且材质对', '需人工下载（Kaggle/百度盘）'],
         ['故障类型诊断（10 类）', '现在只有三态（正常/磨损/异常）', '需带故障标签的数据'],
         ['RUL 预测性维护', '用运行小时 + 振动趋势估剩余寿命', '需长周期数据'],
         ['MTD 跨域对照', 'C 已试：跨域召回 71.72%，非金属材质，只作对照', '已完成']],
        widths=[4.0, 6.4, 4.8])

d.h1('三、你们那份 wishlist 的评估')
d.table(['你提的', '我的判断', '理由', '工时'],
        [['算法优化', '✅ 做，优先级最高', '已有 CP-SAT/A*/LR 底座，缺口明确且可量化', '5~8 人日'],
         ['多找数据来检验', '⚠️ 有条件做', 'GC10 需人工下载；**先做交叉验证与误报测试更划算**', '2~3 人日（下载）+3 人日（训练）'],
         ['用户中心', '✅ 做', '用户/角色/菜单已有，缺个人中心，成本极低', '1~2 人日'],
         ['原料采购', '⚠️ 做轻量版', '完整采购是大工程且已写进非目标；轻量闭环能讲清业务', '4~6 人日'],
         ['客户端平台', '❌ 暂不做', '你自己也说不急；integration 空壳够用', '—'],
         ['深浅色模式', '✅ 做', 'CSS 变量即可，观感提升明显', '1~2 人日'],
         ['logo + slogan', '✅ 做', '手写 SVG，半小时的事，专业感提升', '0.5 人日'],
         ['主题 6 套', '⚠️ 降级为 3 套', '6 套是 6 次配色设计 + 6 次回归，边际收益递减', '3~4 人日（3 套）'],
         ['头像捏脸', '⚠️ 降级为头像选择器', '捏脸工期按周算，价值低', '1~2 人日（选择器）']],
        widths=[2.6, 3.0, 7.4, 3.0], size=8)

d.p('')
d.p('全部做：约 20~28 人日（4 人各 5~7 天）。如果只做「算法 + 用户中心 + 深浅色 + logo」：约 8~12 人日。', 10, NAVY, True)

d.h1('四、我建议的执行顺序（不做 6 套主题的理由在这）')
d.table(['顺序', '阶段', '为什么这个顺序'],
        [['1', 'M1 合并收口', '四个人四个分支，谈任何新功能之前得先有同一条主干'],
         ['2', 'M2 数字可信', '现在 8 处口径矛盾，越晚统一越难改（文档、PPT、页面都要跟着改）'],
         ['3', 'M3 算法补缺', '这是「算法优化」的正题，但必须在可信的数字之上做'],
         ['4', 'M4 体验层', '观感是加分项，但排在正确性后面；做完正好可以拿去演示'],
         ['5', 'M5 功能扩展', '用户中心便宜先做；采购是业务闭环，工作量最大，放后面'],
         ['6', 'M6 数据迭代', '依赖外部数据下载，不可控因素多，放最后']],
        widths=[0.9, 3.2, 11.1])

d.h1('五、三个风险')
d.table(['#', '风险', '怎么避免'],
        [['1', '合并把功能合坏', '每合一个分支就跑一次全量测试 + 26/26 闭环，坏了立刻回退那一次合并'],
         ['2', '四个人继续各做各的', '每批任务只 2~3 项，验收通过再开下一批；分支在 M1 后冻结'],
         ['3', '口径再漂移', '把八项口径写进 `docs/glossary.md`，任何人改数字必须改这份文件']],
        widths=[0.8, 4.6, 10.0])

d.h1('六、一句话')
d.p('现在最值钱的不是再加功能，是**把四个人做的东西合成一个能一口讲清的系统**。'
    'M1 和 M2 做完，你们已经有一个可以拿去任何场合演示的产品；'
    'M3 之后才是「做得更好」，M4 之后是「看起来更好」。', 10.5, NAVY, True)

d.save('平台总体计划-v1.0.docx')
print()
print('  三份文档已全部生成')
