# -*- coding: utf-8 -*-
"""生成《产品知识点全解》Word：每个知识点都配「专业表述 + 大白话 + 我们用在哪 + 异同对比」。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from docx import Document                                        # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT                    # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH                     # noqa: E402
from docx.oxml import OxmlElement                                 # noqa: E402
from docx.oxml.ns import qn                                       # noqa: E402
from docx.shared import Cm, Pt, RGBColor                           # noqa: E402

OUT = (r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
       r'\产品知识点全解-v1.0.docx')

NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
GREY = RGBColor(0x60, 0x66, 0x70)
BLACK = RGBColor(0x22, 0x22, 0x22)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.0)
sec.top_margin = sec.bottom_margin = Cm(1.9)

normal = doc.styles['Normal']
normal.font.name = '宋体'
normal.font.size = Pt(10)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
normal.paragraph_format.line_spacing = 1.45
normal.paragraph_format.space_after = Pt(5)


def title(text, size=20):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = NAVY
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
    p.paragraph_format.space_before = Pt(15)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(14.5)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def h2(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(11.5)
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


def bullet(text, size=10):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.font.size = Pt(size)


def code(lines, size=8.5):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6)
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


def concept(name, pro, plain, ours=None, compare=None):
    """一个知识点的标准结构：专业表述 / 大白话 / 我们用在哪 / 异同。"""
    h2('▸ ' + name)
    table(['', '内容'],
          [['专业表述', pro],
           ['大白话', plain]] +
          ([['我们用在哪', ours]] if ours else []) +
          ([['异同/对比', compare]] if compare else []),
          widths=[2.4, 14.6], size=9)
    # 大白话那行换成橙色，视觉上区分
    tb = doc.tables[-1]
    try:
        for r in tb.rows[1:]:
            if r.cells[0].text.strip() == '大白话':
                for p in r.cells[1].paragraphs:
                    for run in p.runs:
                        run.font.color.rgb = ORANGE
    except Exception:                                              # noqa: BLE001
        pass


# ============================================================ 封面
title('SmartWorks 智能车间感知分析与决策平台')
title('产品知识点全解', 16)
center('版本 v1.0　｜　2026-11-15　｜　每个知识点都配「专业表述 + 大白话 + 我们用在哪 + 异同对比」')
para('')
center('用途：答辩问答、写报告、给新人讲、自己复习', 10)

h1('怎么读这份文档')
table(['行', '作用', '什么时候看'],
      [['专业表述', '能直接写进报告、能在答辩时说出来', '要显得专业时'],
       ['大白话', '用生活里的比喻讲清同一个东西', '自己没搞懂时'],
       ['我们用在哪', '这条知识点在本项目里的具体落点（文件或功能）', '被问“你们具体怎么做的”'],
       ['异同/对比', '和相近技术的区别、为什么选这个', '被问“为什么不用另一个”']],
      widths=[2.6, 9.4, 5.0])

para('')
para('全文 12 章：全局地图 → 后端 → 前端 → 数据 → 接口 → 算法 → 工程 → 部署 → '
     '技术栈异同速查 → 答辩 20 句 → 名词表 → 学习路线。', 10, GREY)

# ============================================================ 1 全局
h1('一、先看全局：一次点击，系统里发生了什么')
para('这一章最重要。搞懂这条链路，后面所有知识点都只是它的局部放大。')

h2('1.1 端到端 8 步（以「点开工」为例）')
table(['步', '发生什么', '在哪一层', '专业术语'],
      [['1', '你点了「开工」按钮', '浏览器', '前端事件绑定'],
       ['2', '前端把请求打包：POST + JSON + Token', '浏览器', 'HTTP 请求 / 鉴权头'],
       ['3', 'Vite 把 /api 转发到 8000 端口', '前端开发服务器', '反向代理（proxy）'],
       ['4', 'Django 根据 URL 找到对应的处理函数', '后端路由层', 'URL 路由 / 分发'],
       ['5', '中间件先检查登录状态和权限', '后端中间件层', '认证 / 授权'],
       ['6', '处理函数校验参数、执行业务规则、改数据库', '后端业务层', '视图 / 服务 / 事务'],
       ['7', '结果按统一格式 {code,message,data} 返回', '后端', '响应序列化'],
       ['8', '前端拆包、判断 code===0、刷新表格并提示成功', '浏览器', '拦截器 / 状态更新']],
      widths=[1.0, 7.0, 3.4, 5.6])

para('')
para('这一段可以直接背下来讲：', 10, ORANGE, True)
center('「浏览器发 HTTP 请求 → 反向代理转到后端 → 路由分发 → 中间件鉴权 → '
       '视图执行业务与事务 → 序列化成统一响应体 → 前端拦截器拆包并更新界面」', 9.5, NAVY)

h2('1.2 五层架构与 12 个应用')
table(['层', '职责', '技术', '规模'],
      [['交互层', '页面、组件、路由、菜单渲染', 'Vue 3 + Vite + Element Plus', '42 真实页面'],
       ['决策层', '七项课程任务的算法', 'apps/algorithms 纯函数', '7 项全部实现'],
       ['业务层', '单据、状态机、规则校验', '6 个业务应用', '—'],
       ['数据层', '表结构、迁移、字段规范', 'Django ORM + SQLite', '88 张表'],
       ['感知层', '时序、路网、图像、订单接入', '模拟器 + 教师数据集', '3 类数据源']],
      widths=[2.2, 6.6, 5.6, 2.6])

# ============================================================ 2 后端
h1('二、后端是怎么实现的')

concept('后端 / 后端框架',
        '后端是在服务器上运行、负责业务规则与数据持久化的程序。框架提供路由、ORM、'
        '中间件、认证等基础设施，使开发者只写业务。',
        '后端就是「后厨」：客人（浏览器）看不到它，但它决定菜怎么做、料从哪来、'
        '账记在哪。框架就是后厨里现成的灶台、冰箱、流水线，不用自己砌。',
        ours='Django 6.1.2 + Django REST Framework 3.18.3，共 12 个应用。',
        compare='Django（全家桶，自带 ORM/迁移/后台/认证）vs Flask（最小化，什么都要自己装）'
                'vs FastAPI（异步优先，文档自动生成）。我们选 Django 是因为四个人都是新手，'
                '「自带的东西多」= 少踩坑。')

concept('MTV 与「应用（app）」',
        'Django 采用 MTV：Model（数据）、Template（模板）、View（视图）。'
        '一个项目可切成多个 app，每个 app 有自己的 models/views/urls/migrations。',
        '把一个系统切成若干「部门」：core 管人事、masterdata 管档案、'
        'planning 管排班。每个部门自己的文件放自己抽屉里，不互相翻。',
        ours='12 个 app：core / masterdata / process / order / planning / inventory / '
             'production / quality / equipment / logistics / analytics / integration。',
        compare='按业务边界切（我们这样，便于分工）vs 按技术层切（models 全放一个包，'
                '适合小项目）。我们是四人并行，必须按业务切，否则天天改同一个文件。')

concept('ORM 与「模型（Model）」',
        'ORM（对象关系映射）把数据库表映射成 Python 类：一个类=一张表，一个属性=一列，'
        '一个实例=一行。查询用方法链而不是写 SQL。',
        '不用自己写「SELECT * FROM ...」，而是像操作 Python 对象一样操作数据。'
        '好比不用记「第 3 排第 5 列的格子」，直接说「张小三的手机号」。',
        ours='88 张表全部由 models.py 定义。例如规划模块的工单表：',
        compare='ORM（可移植、防注入、有类型检查）vs 原生 SQL（最灵活、最快）。'
                '我们只在统计聚合时用 ORM 的 annotate/aggregate，不手写 SQL。')

code(['class WorkOrder(models.Model):',
      '    code = models.CharField(max_length=32, unique=True)   # 工单号',
      '    product = models.ForeignKey("masterdata.Product", on_delete=models.PROTECT)',
      '    qty = models.DecimalField(max_digits=12, decimal_places=3)  # 数量，禁 float',
      '    status = models.CharField(max_length=16, choices=WorkOrderStatus.choices)',
      '    updated_at = models.DateTimeField(auto_now=True)       # 乐观锁用它做版本',
      '    class Meta:',
      '        db_table = "pl_work_order"                         # 表名前缀规范'])

concept('迁移（Migration）',
        '迁移是「数据库结构的版本控制」：改模型 → 生成迁移文件 → 执行迁移 → 表结构变更。',
        '像装修的施工单：先写「要在墙上开个门」，再去施工。施工单留档，'
        '换个人接手也能知道这面墙为什么有门。',
        ours='共 4 类操作：makemigrations 生成、migrate 执行、'
             '合并后重建库（因为多人各自建了 0001，内容冲突）。',
        compare='Django 迁移（自动生成 + 可回溯）vs 手工改表（无记录、多人必乱）。'
                '我们踩过坑：两人各建了 planning/0001，内容不同，最后只能重建数据库。')

concept('视图（View）与 DRF 的 ViewSet',
        'View 接收请求、调业务、返回响应。DRF 的 ViewSet 把「增删改查」打包成一个类，'
        '由 Router 自动生成 6 条路由。',
        'ViewSet 就是「标准动作套餐」：查列表、查单条、新增、全改、部分改、删除，'
        '一个类写完，路由自动配好，不用一条条写。',
        ours='主数据 7 个 ViewSet + 业务若干，共 249 条 API 路由。'
             '例如 ProductViewSet 继承 BaseMasterDataViewSet，自动获得分页/搜索/排序/下拉。',
        compare='ViewSet（省代码、风格统一）vs 函数视图（直观但重复）。'
                '我们用 ViewSet + 基类，新增一个主数据资源只需 6 行。')

concept('序列化器（Serializer）',
        'Serializer 负责「模型对象 ↔ JSON」的双向转换，同时做字段校验。',
        '就是「翻译 + 门卫」：把数据库里的对象翻译成前端能读的 JSON，'
        '同时把前端传来的数据检查一遍（缺字段、类型不对、超范围都拦下）。',
        ours='每个应用一个 serializers.py。我们习惯把前端要显示的「中文名」'
             '也在序列化器里算好（如 step_type_label、user_name），避免前端各写一套映射。',
        compare='Serializer（DRF 标准，校验强）vs 手写 dict（快但没校验）。'
                '手写 dict 的代价是：前端传错数据时后端不报错，脏数据悄悄进库。')

concept('URL 路由与 Router',
        'URLconf 把「路径」映射到「视图」。DRF Router 根据 ViewSet 自动生成 '
        'list / detail / 自定义 action 的路由。',
        '就是「总机转分机」：打 8000/api/v1/planning/work-orders/ 就转到工单那个部门，'
        '后面的 /13/ 表示找 13 号那一单。',
        ours='config/urls.py 挂 12 个应用的 urls；每个应用用 DefaultRouter 注册资源。',
        compare='一级路由（/work-orders/）vs 动作路由（/work-orders/13/release/）。'
                '动作类接口我们用 @action 装饰器，保证路径语义清晰。')

concept('中间件（Middleware）',
        '中间件是夹在「请求进来」和「响应出去」之间的处理链，按顺序执行。',
        '像进大楼的门禁：刷卡（认证）、查权限（授权）、记进出记录（日志），'
        '每一道都能拦人或放行。',
        ours='CORS 中间件（跨域）、Session/Auth 中间件、simple-history 中间件（记录数据修改历史）。',
        compare='中间件（全局生效、顺序敏感）vs 装饰器（单个视图生效）。'
                '鉴权我们放在 DRF 的 permission_classes，比中间件更细。')

concept('认证（Authentication）与授权（Authorization）',
        '认证回答「你是谁」，授权回答「你能干什么」。本项目用 Token 认证 + '
        '角色-菜单-权限码授权。',
        '认证是查身份证，授权是看你的工牌能不能进这个车间。',
        ours='登录成功发一个 Token，之后每个请求带 Authorization: Token xxx。'
             '授权是三层：用户→角色→菜单（菜单上带 permission_code）。',
        compare='Token（无状态、适合前后端分离）vs Session（要存 Cookie、跨域麻烦）。'
                '我们选 Token 就是因为前端是独立部署的。')

concept('权限码与数据范围',
        '权限码控制「能不能调用这个接口」；数据范围（DataScope）控制「能看到哪些行」。',
        '权限码是「能不能进这个门」，数据范围是「进门后只能看自己负责的那几个工位」。',
        ours='ModulePermission（权限码）+ DataScope（按部门/车间过滤）。'
             '超管直接放行；普通用户按角色菜单算权限码。'
             '实测：admin 看 11 个根节点，c1 只看 2 个（工作台+质量管理）。',
        compare='粗粒度（一资源一码，我们这样，四人好维护）vs 细粒度（读写分码，'
                '30 多个码容易漏配，出现莫名 403）。需要时可改成 dict 按方法取值。')

concept('统一响应体与统一异常',
        '所有接口返回同一结构：{code, message, data}。异常由 exception_handler 统一转成'
        '这个结构，并映射到对应 HTTP 状态码。',
        '不管是成功还是失败，信封长得一样。前端只要看信封上的 code：0 就是成功，'
        '其他就弹 message 给用户。',
        ours='apps/core/exceptions.py。错误码分段：10xxx 通用、12xxx 工艺、13xxx 质量、'
             '14xxx 设备物流、19xxx 算法。',
        compare='业务码（信封里的 code，表达「为什么失败」）vs HTTP 状态码（表达「大类失败」）。'
                '两者都要有：HTTP 让运维/网关能看懂，业务码让前端能精准提示。'
                '我们踩过坑：只在子类写 status_code=409 无效，必须通过父类构造参数传。')

concept('分页 / 过滤 / 搜索 / 排序',
        '列表接口统一支持四种查询能力，由 DRF 的 Pagination + django-filter + '
        'SearchFilter + OrderingFilter 提供。',
        '一个列表页要能：翻页、按条件筛、按关键字搜、点表头排序。'
        '这四件事不写在每个接口里，而是在基类里统一配好。',
        ours='统一分页结构 {count, page, page_size, results}；每个 ViewSet 声明 '
             'search_fields / filterset_fields / ordering_fields。',
        compare='页码分页（我们这样，适合表格）vs 游标分页（适合无限滚动/大数据量）。')

concept('事务（Transaction）与并发控制（乐观锁）',
        '事务保证「一组操作要么全成功要么全回滚」。并发控制防止两人同时改同一行互相覆盖。',
        '事务是「一笔记账要么记全，要么不记」。乐观锁是「交表时带上『我看到的是第 3 版』，'
        '如果柜子里已经是第 4 版，就让你重新看一遍再交」。',
        ours='apps/core/optimistic.py：前端带 expected_updated_at，服务端比对，'
             '不一致返回 409 + 10409「记录已被他人修改，请刷新」。已接入工单的下达/完工/取消。',
        compare='乐观锁（不加锁、冲突时提示重试，适合冲突少的场景）vs '
                '悲观锁（SELECT FOR UPDATE，锁住不给改，适合冲突多但要排队）。'
                '车间业务冲突概率低，乐观锁零成本。两个坑：状态码要通过父类构造参数传；'
                '比较容差必须是 1 秒（接口时间只到秒，库里到微秒）。')

concept('管理命令（Management Command）',
        'manage.py xxx 形式的自定义脚本，用于初始化数据、导入导出、跑实验。',
        '就是「运维用的小工具」：一键灌演示数据、一键扫告警、一键跑对比实验。'
        '不写在页面上，因为这些都是「一次性/批量」的事。',
        ours='init_core / init_demo / seed_roles / seed_process / seed_routes / seed_orders / '
             'import_road_network / seed_agvs / import_sensor_csv / check_alarms / '
             'check_schema / demo_w5_schedule 等 20 多个。全部幂等。',
        compare='管理命令（可重复执行、能进自动化）vs 手工在后台点（不可复现）。'
                '我们要求所有初始化都能一条命令重来，这样换机器不用靠记忆。')

concept('算法与业务分离',
        '算法实现为纯函数（输入数据 → 输出结果），不依赖数据库和 Web 框架，'
        '由 service 层做「数据库 → 纯函数」的适配。',
        '算法像计算器：给它数字它给答案，它不知道数据从哪来。'
        '这样换个数据源、或者单测时直接喂假数据，都不用动算法。',
        ours='apps/algorithms/scheduling/path/（路网、Dijkstra、2-opt）、'
             'logistics/scheduling.py（AGV 贪心插入+relocate）、'
             'algorithms/vision/（OpenCV）、order/forecasting.py（SARIMA）。',
        compare='纯函数（可单测、可被实验复用）vs 写在视图里（测试要建库、无法脱离 Web）。'
                '我们把 14 个路径测试跑在 SimpleTestCase 上，0.03 秒完成，不建测试库。')

# ============================================================ 3 前端
h1('三、前端是怎么实现的')

concept('单页应用（SPA）',
        'SPA 只加载一个 HTML，之后由 JavaScript 切换内容，不整页刷新。',
        '像一本活页笔记本：封面（HTML）一直不变，翻页只是换里面的活页（组件），'
        '不用把整本书重新印一遍。',
        ours='Vue 3 + Vite，路由切换不刷新页面，操作感更接近桌面软件。',
        compare='SPA（体验好、前后端彻底分离）vs 服务端渲染（首屏快、SEO 好）。'
                '我们内网使用，不需要 SEO，所以选 SPA。')

concept('Vue 3 与组合式 API',
        'Vue 用「响应式数据」驱动界面：数据变，界面自动更新。'
        '组合式 API（setup + ref/computed）把相关逻辑写在一起。',
        '以前是「界面变了去改数据，数据变了去改界面」，两头维护容易漏。'
        'Vue 是「只改数据，界面自己跟着变」。',
        ours='全部 42 个页面用 <script setup>；usePolling 就是一个组合式函数，'
             '三行接入自动刷新。',
        compare='组合式 API（逻辑按功能聚合，好复用）vs 选项式 API（按 data/methods 分块，'
                '复杂页面会散）。我们选组合式是因为要抽公共逻辑（轮询、表格、字典下拉）。')

concept('Vite 与「开发服务器 / 生产打包」',
        'Vite 开发时按需编译（秒级热更新），生产时打包成静态文件（压缩、合并）。',
        '开发时像「现点现做」，改一行立刻看到；上线时像「提前做好冷冻，客人来了加热」，'
        '因为上线要的是快和稳。',
        ours='开发：npm run dev（5173 端口）。生产：npm run build 出 dist/，由 nginx 托管。',
        compare='Vite（基于 esbuild，快）vs Webpack（生态老、配置复杂）。'
                '注意：Vite 开发服务器不能用于生产，它要实时编译、没有 gzip/CDN。')

concept('前端路由：hash 模式 vs history 模式',
        'hash 模式把路径放在 # 后面（/#/planning/schedule），history 模式用真实路径'
        '（/planning/schedule，需要服务端把所有路径回落到 index.html）。',
        'hash 是「书里加书签」，地址栏 # 后面怎么变，浏览器都不会去问服务器；'
        'history 是「换真实门牌号」，服务器必须认识每个门牌号，否则 404。',
        ours='用 createWebHashHistory（hash 模式），所以地址形如 localhost:5173/#/dashboard。'
             '好处是部署时不用配 try_files 回落。',
        compare='hash（零服务端配置、兼容老浏览器）vs history（地址好看、要做回落配置）。'
                '我们内网演示，优先省事。')

concept('菜单驱动的前端（后端下发菜单）',
        '菜单不是写死在前端路由表，而是登录后从后端拉一棵菜单树，前端动态渲染侧边栏。',
        '菜单像「电视频道表」，由电视台（后端）发给你，换台单不用改电视机。'
        '加一个页面只是加一条菜单数据。',
        ours='GET /api/v1/core/me/ 返回菜单树 + 权限码；角色改菜单后重新登录即变。'
             '菜单表 58 条，10 个目录。',
        compare='后端下发（改权限不用改代码、不用发版）vs 前端写死（灵活但每次都要改代码）。'
                '这是「元数据驱动」在前端侧的体现。')

concept('状态管理（Pinia）',
        'Pinia 集中存放「跨页面共享的状态」，如当前用户、权限码、Token。',
        '有些数据很多页面都要用（比如「我是谁、我有什么权限」），'
        '不能每页自己存一份，要放一个公共抽屉里，谁用谁取。',
        ours='stores/user.js 存 token / userInfo / permissions，并提供 hasPermission(code) '
             '供按钮级控制（已就绪，暂未大量使用）。',
        compare='Pinia（Vue 3 官方，轻、类型友好）vs Vuex（老一代）vs 全局变量（不可控）。')

concept('Axios 封装与拦截器',
        '拦截器在请求发出前和响应回来时统一处理：加 Token、拆统一响应体、统一弹错误。',
        '像快递站：所有包裹出门前统一贴单（加 Token），进门后统一拆包（拆 code/message/data），'
        '坏件统一登记（弹错误提示）。业务代码只拿「真正想要的东西」。',
        ours='utils/request.js：baseURL = /api/v1；响应拦截里 code!==0 就抛错并提示，'
             '业务里只写 const data = await listProducts(...)。',
        compare='拦截器统一处理（业务代码干净）vs 每个请求都写一遍（漏一个就出 bug）。')

concept('组件化与 Element Plus',
        '把重复的界面抽成组件（表格、查询区、字典下拉），用 props 传参、事件回传。',
        '像乐高：表格底座做一次，各处插不同的积木（列定义）。',
        ours='BaseTable / SearchForm / DictSelect / StatusTag / NodePicker + '
             'Element Plus 的 el-table、el-form、el-tree 等。',
        compare='自己写全部（可控但慢）vs 组件库（快但要学 API）。'
                '新手团队选组件库是对的，代价是个别样式要覆盖。')

concept('轮询（Polling）',
        '按固定间隔重复请求接口，让界面近似实时。',
        '像每隔 30 秒抬头看一眼白板，而不是等别人喊你。数据不是真·实时，'
        '但延迟可控、实现极简。',
        ours='composables/usePolling.js，已接入工作台(30s)/设备告警(30s)/生产看板(60s)。'
             '三个细节：后台标签页跳过、失败只告警不弹框、卸载时清定时器。',
        compare='轮询（简单、有延迟）vs WebSocket（真实时、要维护长连接）vs SSE（单向推送）。'
                'WebSocket 要装 Channels + 改 ASGI，约两天；轮询 1 小时，30 秒延迟对看板够用。')

# ============================================================ 4 数据
h1('四、数据是怎么设计的')

concept('关系型数据库与 SQLite / PostgreSQL',
        '关系型数据库用「表 + 行 + 列 + 外键」组织数据。SQLite 是单文件数据库；'
        'PostgreSQL 是独立服务的数据库，支持高并发。',
        'SQLite 像 Excel 文件，一个文件就是整个库，拷走就搬走了；'
        'PostgreSQL 像专门的档案室，几十个人同时查也不打架。',
        ours='第一代用 SQLite（一个 db.sqlite3 文件），切 PostgreSQL 只改 .env 里的 '
             'DB_ENGINE，ORM 层不用动。',
        compare='SQLite（零配置、单机、写入会锁全库）vs PostgreSQL（要装服务、'
                '并发强、类型丰富）。演示用 SQLite，公司上线必须 PostgreSQL。')

concept('表设计规范 R1~R9',
        '统一命名与字段约定，让 88 张表长得一样，代码能通用。',
        '像规定「所有员工工牌都必须有编号、姓名、部门、在职状态」——'
        '这样任何一扇门禁都能通用，不用每扇门一套规则。',
        ours='R1 表名前缀 / R2 code / R3 name / R4 is_active / R5 created_at / '
             'R6 金额 decimal(12,2) / R7 数量 decimal(12,3) / R8 主键 id / R9 __str__。'
             '由 manage.py check_schema 自动检查。',
        compare='规范写在文档里（靠自觉，一周就松）vs 做成检查（读 _meta 查实际表，'
                '违规退出码非 0）。我们做成了检查：首轮查出 28 项违规，全在自己代码里。')

concept('外键、唯一约束与索引',
        '外键保证「引用的行一定存在」；唯一约束保证「不重复」；索引让查询变快。',
        '外键是「不能凭空写一个不存在的人」；唯一约束是「工号不能重」；'
        '索引是「书后面的目录」，不然每查一次要翻整本书。',
        ours='例：工单→产品用 PROTECT（产品被引用就不许删）；'
             '员工技能对 (user, step_type) 加唯一约束；'
             '常查的 step_type+level 加联合索引。',
        compare='PROTECT（不许删）vs CASCADE（跟着删）vs SET_NULL（置空）。'
                '主数据用 PROTECT 保护历史，从属明细用 CASCADE。')

concept('批次级追溯',
        '以「批次」为最小追溯单位，记录批次→工单→工序→设备→操作人→检验结果的链条。',
        '一批钢料像一锅汤，能查到这锅汤分给了哪几桌、谁盛的、用的什么锅。'
        '但查不到「第几勺」，因为没给每勺编号。',
        ours='in_batch + production_tracerecord + 正查/反查接口。'
             '未做单件级追溯，因为产线没有打标扫码环节（写进非目标）。',
        compare='批次级（成本低、够用）vs 单件级（要打标扫码，投入大）。'
                '第一代明确做批次级，这是取舍不是能力不足。')

# ============================================================ 5 接口
h1('五、接口是怎么设计的')

concept('REST 风格',
        '用 HTTP 方法表达动作（GET 查、POST 建、PATCH 改、DELETE 删），'
        '用名词表示资源（/work-orders/）。',
        'URL 是「地址」，方法是「动词」。同一个地址，GET 是看，POST 是新建，'
        'DELETE 是撕掉。这样一看地址就知道在操作什么。',
        ours='所有资源都按 REST 组织；非增删改查的动作（下达/完工/派车）用 '
             '/资源/{id}/动作/ 的形式。',
        compare='REST（语义清晰、可缓存）vs RPC（/doSomething 一把梭）vs GraphQL'
                '（前端自选字段、学习成本高）。我们选 REST，因为四人容易对齐。')

concept('HTTP 状态码 vs 业务错误码',
        'HTTP 状态码表达「大类」（200 成功、400 参数错、401 未认证、403 无权限、'
        '404 不存在、409 冲突、500 服务器错）；业务码表达「具体原因」。',
        'HTTP 码是「挂号单上的科室」（内科/外科），业务码是「医生写的诊断」'
        '（具体是哪种病）。前端靠业务码给用户精准提示。',
        ours='错误码分段：10001 参数校验、10201 未登录、10202 无权限、10301 不存在、'
             '10409 并发冲突、10900 未捕获、11001/11002 业务规则、'
             '12xxx 工艺、13xxx 质量、14xxx 设备物流、19xxx 算法。',
        compare='只用 HTTP 码（信息太少，前端只能提示「失败了」）vs '
                '只用业务码（运维和网关看不懂）。两个都要。')

concept('契约先行（API Contract）',
        '在写代码之前先把接口「路径、入参、返回、错误码」写进文档并冻结，'
        '各方按契约开发。',
        '像盖房子先出施工图，水电木工各干各的也不会撞。'
        '没有图纸就只能一边干一边吵。',
        ours='docs/api-contract.md（29.8 KB，249 条路由），改接口前先改契约。'
             'drf-spectacular 还能自动从代码生成 Swagger（/api/docs/）。',
        compare='契约先行（四人并行不返工）vs 边写边定（先写的人定型，后写的人返工）。'
                '我们的经验：字段名不一致导致的返工最贵（例：from_code vs from_node_code）。')

# ============================================================ 6 算法
h1('六、七项任务用到的算法')

concept('Dijkstra 最短路（任务 3）',
        '单源最短路算法：从起点出发，每次取「当前距离最小」的节点扩展，'
        '复杂度 O((V+E) log V)。',
        '像往水里扔石子看波纹：先到最近的，再到稍远的，保证每个点第一次被「定下来」时'
        '走的就是最短路。',
        ours='apps/algorithms/scheduling/path/graph.py。29 节点全对全 841 格 0.45 ms。'
             '与暴力枚举 5/5 一致，与队友矩阵 841 格零误差。',
        compare='Dijkstra（非负权最短路）vs BFS（最少跳数，不看距离）vs A*（有启发式，'
                '更快但要估函数）vs 暴力枚举（保证最优但指数级）。'
                '实测：按「跳数最少」规划会让 122/406 个点对绕远，最坏多走 134% 里程。')

concept('2-opt 与贪心插入（任务 1/2）',
        '2-opt 通过「翻转一段路径」迭代改进巡回顺序；贪心插入每次把任务插到'
        '「完工时间增量最小」的车与位置。',
        '2-opt 是「把绳子中间对折一下看会不会更短」，不断试。'
        '贪心插入是「每个新活儿都交给最不忙的那台车」。',
        ours='路径规划用最近邻构造 + 2-opt；多 AGV 用贪心插入 + relocate 局部改进。'
             '实测 makespan 878.7 s → 327.1 s（−62.8%），6/12/20/30 单缩短 34.5%~41.0%。',
        compare='精确算法（最优但算不完）vs 启发式（快、近优）。'
                '注意目标函数是字典序：先 min makespan，再 min 空驶，'
                '所以小规模时空驶率会略升——这是取舍不是 bug。')

concept('SARIMA 与 MAPE（任务 7）',
        'SARIMA 是带季节性差分与自回归滑动平均的时间序列模型；MAPE 是平均绝对百分比误差。',
        'SARIMA 会看「上几周多少、去年这时候多少、最近趋势怎么走」来猜下周。'
        'MAPE 就是「猜错的比例」，越小越准。',
        ours='apps/order/forecasting.py，数据是老师给的 6 零件 × 261 周。'
             '口径：末 8 周做 holdout，MAPE 剔除 0 值。结果 MAPE 2.49%。',
        compare='SARIMA（能处理季节性）vs 朴素法（用上周值）vs MA(4)（四周均值）vs '
                'Prophet/LSTM（更复杂）。同口径实测：朴素法 6.10%、MA(4) 13.74%、'
                '同周去年 5.04%、SARIMA 2.49%。')

concept('OpenCV 传统视觉（任务 4/5）',
        '用滤波、阈值分割、形态学、轮廓分析等图像处理方法检测缺陷并提取连通域。',
        '不训练神经网络，而是「按规则找不合理的地方」：'
        '先把图变光滑去掉噪点，再按明暗划出可疑区域，最后看哪些区域形状/大小像缺陷。',
        ours='algorithms/vision/（preprocess / defect / recognize）。'
             '实测：真实缺陷图上传 → result_label=defect，置信度 0.99，输出缺陷框与部件坐标。',
        compare='传统方法（可解释、数据量小、不需 GPU）vs CNN/YOLO（精度上限高，'
                '要标注数据与算力）。我们有 1800 张标注图，但四人都没深度学习经验，'
                '而且传统方法在「背景单一、缺陷明显」的机加工表面图上足够。')

concept('阈值告警与去重（任务 6）',
        '对时序通道设两级阈值（warning/critical），超限生成告警；同类告警在一定时间窗内不重复报。',
        '像体温计：37.5 度提醒，38.5 度报警。但不会每测一次都报一遍，'
        '否则一天 200 条没人看。',
        ours='振动 1.8/2.4、温度 55/65、电流 11/13；同类 60 分钟内不重复。'
             'critical 自动开维修工单（实测 8 台设备 → 7 条告警、3 条 critical 开 3 张单）。',
        compare='静态阈值（简单可解释）vs 统计过程控制 SPC（按 3σ 判异常）vs '
                '机器学习异常检测（要大量正常样本）。第一代用静态阈值 + SPC 展示。')

# ============================================================ 7 工程
h1('七、工程质量怎么保证')

concept('单元测试与测试金字塔',
        '单元测试测函数级逻辑，接口测试测 HTTP 行为，集成测试测跨模块链路。'
        '金字塔形：底层多、上层少。',
        '单元测试是「零件单独通电试」，接口测试是「装好了按按钮看反应」，'
        '集成测试是「整机跑一遍」。零件级测试最多，最省时间。',
        ours='152 个测试：路径算法 14、权限 17、数据范围 12、乐观锁 10、'
             '统一响应 4、设备/物流/库存/工艺/质量若干。',
        compare='测试先行（TDD，质量高但慢）vs 事后补测（我们这样）。'
                '我们的底线是：算法与权限必须有测试，因为这两块「错了肉眼看不出来」。')

concept('可执行规范（check_schema）',
        '用脚本读 Django 的 _meta 检查实际建出来的表结构是否符合规范，违规时退出码非 0。',
        '不靠人眼看代码，而是「造好了拿卡尺量」：量的是真实建出来的表，'
        '不是「看起来像样的代码」。',
        ours='manage.py check_schema，28 个模型 0 违规；首轮查出 28 项违规。'
             '可接入提交前检查（退出码非 0 能拦住提交）。',
        compare='读源码文本（能绕开，写个别名就查不到）vs 读 _meta（查的是真实表结构）。'
                '我们选后者。')

concept('Git 分支、PR 与冲突',
        '每人一个功能分支，提交后开 PR 合并到 main；多人在同一文件同一区域改动时产生冲突，'
        '需手工解决。',
        '像多人改同一份文档：各写各的草稿（分支），交上来统一合（PR）。'
        '如果两个人改了同一句话，就要人来决定留哪句（冲突）。',
        ours='每人 feature 分支 + PR；main 保护。踩过的坑：',
        compare='分支+PR（可追溯、能回滚）vs 直接改 main（简单但一崩全崩）。'
                '我们还踩到 rebase 的坑：仓库有合并历史时 pull --rebase 必冲突，'
                '已改成 pull --no-rebase。')

bullet('两人各建了 planning/0001 迁移，内容不同 → 只能重建数据库')
bullet('自动 pull --rebase 在有合并历史的仓库上必冲突，把工作区留在冲突标记里 → 改成 merge 并加询问')

concept('虚拟环境与依赖锁定',
        'venv 为项目建一个独立的 Python 环境；requirements.txt 锁定依赖版本，保证多人一致。',
        '像给项目单独一个工具箱，不跟系统里的工具混。'
        'requirements.txt 就是工具清单（含型号），照着买就能装出一模一样的一套。',
        ours='.venv + backend/requirements.txt（含 Django/DRF/NumPy/OpenCV/statsmodels 等）。'
             '注意 venv 不可拷贝（里面写死绝对路径），必须在新机器重建。',
        compare='venv（轻、Python 自带）vs conda（重、能装非 Python 依赖）vs '
                'Docker（最一致，但要装 Docker，第一代非目标）。')

concept('日志、操作留痕与可追溯',
        '记录「谁在什么时候对什么做了什么」，分为应用日志（排错）与操作日志（审计）。',
        '应用日志是「设备维修记录」，操作日志是「谁动过账本」。'
        '出问题先看应用日志，追责看操作日志。',
        ours='core_operation_log 记录登录/分配菜单/单据确认等关键动作，只读不可改；'
             '前端有操作日志页（只读）。',
        compare='操作日志（追加、不可改，用于审计）vs 数据历史（simple-history，'
                '记录字段级变更，用于回滚）。我们两个都有：simple-history 记录表变更。')

# ============================================================ 8 部署
h1('八、运行与部署：开发模式 vs 生产模式')

concept('开发模式（你现在这样）',
        '前端用 Vite 开发服务器（5173）实时编译，后端用 Django runserver（8000），'
        '数据库是本地 SQLite 文件，靠双击 bat 启动。',
        '一台电脑同时当「服务器」和「客户端」：双击 bat = 开门营业，关掉窗口 = 打烊。'
        '数据只在这台电脑上，别人看不到。',
        ours='scripts/0~7 共 8 个 bat：环境自检、装依赖、初始化库、启动、提交推送、'
             '停止、装视觉依赖、重载菜单。',
        compare='开发模式（改代码立刻生效、无需配置）vs 生产模式（多人访问、要稳定与安全）。'
                '答辩用开发模式，公司上线必须切生产模式。')

concept('生产模式（给公司用）',
        '前端 npm run build 出静态文件由 nginx 托管；后端用 waitress/gunicorn 多进程；'
        '数据库换 PostgreSQL；全部注册为系统服务开机自启；DEBUG=False。',
        '开发模式是「自家厨房试菜」，生产模式是「正式开门做生意」：'
        '要有固定门面（域名/IP）、专职灶台（多进程）、大冰箱（PostgreSQL）、'
        '还要挂个「正在营业」的牌子（开机自启）。',
        ours='待做（中期后）。要改三处配置：DJANGO_DEBUG=False、'
             'DJANGO_ALLOWED_HOSTS=内网IP或域名、DB_ENGINE=postgres。'
             '前端代码几乎不用改，因为接口用的是相对路径 /api/v1。',
        compare='自建服务器（可控、要维护）vs 云服务器（租、免运维）vs PaaS（只传代码）。'
                '我们有完整后端与数据库，属于 IaaS 这一档：需要一台能自由装环境的机器。')

concept('客户端形态：网页 / 手机网页 / 小程序 / App',
        '四者的区别只在「客户端」，后端与数据库完全一致。',
        '同一间厨房，可以堂食（电脑网页）、外卖（手机网页）、电话订餐（小程序）、'
        '专用配送（App）。菜是同一锅。',
        ours='第一代只有电脑网页。车间最该补的是「手机网页（H5）+ 扫码」，'
             '不是原生 App——App 要上架、要签名、每台手机装一遍、更新麻烦。',
        compare='网页（免安装、更新即生效）vs H5（免安装、适配手机）vs '
                '小程序（微信内、要审核）vs 原生 App（体验最好、维护最贵）。')

# ============================================================ 9 速查
h1('九、技术栈异同速查表（答辩最常被问的「为什么不用另一个」）')
table(['维度', '我们用的', '常见替代', '关键差别 / 为什么这么选'],
      [['后端框架', 'Django + DRF', 'Flask / FastAPI',
        'Django 自带 ORM、迁移、后台、认证；新手少踩坑。FastAPI 异步强、'
        '自动文档好，但要自己搭 ORM 与迁移'],
       ['数据库', 'SQLite', 'PostgreSQL / MySQL',
        'SQLite 零配置单文件，但写入锁全库；多人并发必须换 PostgreSQL'],
       ['数据访问', 'ORM', '原生 SQL', 'ORM 可移植、防注入、有类型；原生 SQL 最灵活'],
       ['接口风格', 'REST', 'GraphQL / RPC', 'REST 语义清晰、四人好对齐；GraphQL 前端灵活但学习成本高'],
       ['前端框架', 'Vue 3', 'React', 'Vue 中文资料多、模板直观；React 生态更大但概念多'],
       ['构建工具', 'Vite', 'Webpack', 'Vite 基于 esbuild，开发秒级热更新；Webpack 生态老、配置复杂'],
       ['路由模式', 'hash', 'history', 'hash 零服务端配置；history 地址好看但要配回落'],
       ['状态管理', 'Pinia', 'Vuex / 全局变量', 'Pinia 轻、类型友好，是 Vue 3 官方推荐'],
       ['实时更新', '轮询 30s', 'WebSocket / SSE', '轮询 1 小时落地；WebSocket 真实时但要 Channels + ASGI，约两天'],
       ['并发控制', '乐观锁', '悲观锁', '冲突少用乐观锁（提示重试）；冲突多用悲观锁（排队）'],
       ['最短路', 'Dijkstra', 'BFS / A* / 暴力枚举', 'Dijkstra 按距离最优；BFS 按跳数会绕远；A* 要估函数'],
       ['巡回优化', '最近邻 + 2-opt', '精确 TSP / 遗传算法', '启发式快且近优；精确解在规模上不可行'],
       ['预测', 'SARIMA', '朴素法 / MA / LSTM', 'SARIMA 能处理季节性且可解释；LSTM 要大量数据与调参'],
       ['视觉', 'OpenCV 传统方法', 'CNN / YOLO', '传统方法可解释、无需 GPU、小数据可用；CNN 上限高但要标注与算力'],
       ['视觉告警', '静态阈值 + SPC', '机器学习异常检测', '阈值可解释、易维护；ML 需大量正常样本'],
       ['依赖隔离', 'venv', 'conda / Docker', 'venv 轻；Docker 最一致但要装 Docker（第一代非目标）'],
       ['架构形态', '模块化单体（12 app）', '微服务', '单体部署简单、事务好管；微服务要服务发现、网关、分布式事务'],
       ['测试', 'Django TestCase', 'pytest-django / Jest', '内置够用；前端自动化测试未做（列入局限）'],
       ['部署', '双击 bat（开发）', 'nginx + gunicorn', '开发零配置；生产要反向代理与多进程']],
      widths=[2.4, 3.6, 3.6, 7.4], size=8)

# ============================================================ 10 答辩
h1('十、答辩常用表述 20 句（专业版 + 大白话版）')
table(['#', '专业表述（可照读）', '大白话（自己理解用）'],
      [['1', '系统采用五层架构：感知、数据、业务、决策、交互',
        '从"数据怎么进来"到"界面长什么样"，分了五层，各管一段'],
       ['2', '12 个 Django 应用按业务边界切分，一张表只归一个应用',
        '十二个抽屉，每个抽屉只放一类东西，谁改都不会翻乱别人的'],
       ['3', '算法实现为纯函数，与业务层通过 service 适配',
        '算法是计算器，只认数字不认数据库，所以能单独测'],
       ['4', '统一响应体 {code,message,data}，前端只判断 code===0',
        '所有回信都是同一个信封，前端只看邮戳'],
       ['5', '错误码按号段分工，算法异常独立 19000 段',
        '错误码分段，一看号码就知道是谁家的问题'],
       ['6', '数据规范 R1~R9 做成可执行检查，违规退出码非 0',
        '表结构有九条硬规矩，而且写成了自动卡尺，不合规直接报错'],
       ['7', '接口级权限按角色-菜单-权限码三层控制，超管全放行',
        '菜单和接口都按岗位配，超管能看全部，别人只能看自己那摊'],
       ['8', '数据范围按部门/车间过滤，避免越权查看',
        '同一张表，不同人只能看到自己负责的那几行'],
       ['9', '工单状态流转采用乐观锁，冲突返回 409',
        '两个人同时改同一张单，后交的那个人会被提示"先刷新"'],
       ['10', '路网 29 节点 48 边，Dijkstra 全对全 841 格 0.45 ms',
        '二十九个路口全算一遍最短距离，不到一毫秒'],
       ['11', '与独立实现逐格比对，841 格零误差',
        '跟队友各写一套，一格格对，没有一格不一样'],
       ['12', '不可达一律返回 None，不填 999999',
        '走不通就说走不通，不能填个大数骗调度'],
       ['13', '多 AGV 调度采用贪心插入 + relocate，makespan 缩短 62.8%',
        '每来一个活儿交给最不忙的车，再把顺序微调，总完工时间少了一半多'],
       ['14', '目标函数为字典序：先 min makespan，再 min 空驶',
        '先保总时间最短，再省空跑；所以小规模时空驶率略升是取舍'],
       ['15', '订单预测 SARIMA，末 8 周 holdout，MAPE 2.49%',
        '拿最后八周当考卷，平均猜错 2.49%'],
       ['16', '视觉采用传统图像处理，滤波-阈值-形态学-轮廓',
        '不训练神经网络，按规则先把图弄干净再找可疑区域'],
       ['17', '阈值两级告警，同类 60 分钟内不重复报',
        '超一点提醒、超很多报警，但不会一件事反复吵你'],
       ['18', '看板采用轮询刷新，30 秒周期，后台标签页跳过',
        '每三十秒自动看一眼数据，页面没在前台就不看，省资源'],
       ['19', '开发模式为 Vite + runserver，生产模式切 nginx + PostgreSQL',
        '现在是一台电脑当服务器；给公司用要换成正式服务器和数据库'],
       ['20', '七项算法全部实现并实测出指标，主干闭环联调是唯一空白',
        '七个算法都能跑出数；还剩"点完按钮自动串起来"这一环没通']],
      widths=[0.8, 8.8, 7.4], size=8.5)

# ============================================================ 11 名词
h1('十一、名词表（一句话解释，忘了就查这里）')
table(['名词', '一句话大白话'],
      [['ORM', '用 Python 类操作数据库，不写 SQL'],
       ['模型 Model', '一个类对应一张表'],
       ['迁移 Migration', '改表结构的施工单，能回放'],
       ['序列化 Serializer', '对象和 JSON 互转，顺便当门卫检查数据'],
       ['视图 View', '接收请求、干活、回话的那个函数'],
       ['ViewSet', '把增删改查打包成一个类'],
       ['Router', '自动配 URL 的机器'],
       ['中间件 Middleware', '请求进出的门禁，一层层过'],
       ['认证 / 授权', '查你是谁 / 查你能干啥'],
       ['Token', '登录后发的通行证，每次请求带上'],
       ['权限码', '一个字符串，代表"有没有这项操作权"'],
       ['数据范围 DataScope', '同一张表只能看自己那几行'],
       ['统一响应体', '所有回信同一个信封'],
       ['业务码', '信封上的诊断编号'],
       ['分页 Pagination', '一次只给一页，别给一万行'],
       ['过滤 / 搜索 / 排序', '列表页的四项基本能力'],
       ['事务 Transaction', '一组操作要么全成功要么全不成功'],
       ['乐观锁', '交表时带上"我看到的是第几版"'],
       ['幂等 Idempotent', '跑一次和跑十次结果一样'],
       ['管理命令', 'manage.py xxx 形式的批量小工具'],
       ['SPA', '一个页面，切换不刷新'],
       ['响应式', '数据一变界面自动变'],
       ['组合式函数', '把可复用逻辑抽成一个函数'],
       ['响应式拦截器', '请求/响应统一处理的地方'],
       ['hash 路由', '地址栏带 #，不用服务器配合'],
       ['轮询', '每隔一会儿问一次，近似实时'],
       ['WebSocket', '长连接双向推送，真实时'],
       ['Dijkstra', '按距离找最短路'],
       ['2-opt', '把路径折一下看会不会更短'],
       ['贪心插入', '每个活儿交给当前最不忙的'],
       ['makespan', '所有任务全部做完的总时间'],
       ['SARIMA', '带季节性的时间序列预测模型'],
       ['MAPE', '平均猜错的百分比，越小越准'],
       ['holdout', '留出最后一段当考卷'],
       ['OpenCV', '开源图像处理库'],
       ['阈值告警', '超过设定值就报警'],
       ['SPC', '统计过程控制，看过程稳不稳'],
       ['venv', '给项目单独一个 Python 工具箱'],
       ['反向代理', '前台统一收件，再转给内部各部门（nginx/Vite proxy）'],
       ['PR', '合并请求，合并前能 review'],
       ['CI/CD', '自动测试与自动发布（我们没上）']],
      widths=[3.6, 13.4], size=8.5)

# ============================================================ 12 学习路线
h1('十二、如果要从零再学一遍：按这个顺序')
table(['阶段', '先学什么', '学到什么程度算够', '对应本项目哪块'],
      [['第 1 步', 'HTTP 与 REST 基础（请求/响应/方法/状态码）', '能看懂一次请求的 8 个要素', '所有接口'],
       ['第 2 步', 'Python 基础 + 一个 Django 项目跑起来', '能建表、能写一个 GET 接口', 'core 应用'],
       ['第 3 步', 'ORM 与迁移', '能设计 3 张关联表并迁移', '88 张表'],
       ['第 4 步', 'DRF：Serializer + ViewSet + 统一响应', '能写出带分页与校验的列表接口', '249 条路由'],
       ['第 5 步', '认证授权（Token + 角色权限）', '能做出"两个账号看到不同菜单"', '7 个岗位角色'],
       ['第 6 步', 'Vue 3：响应式、组件、路由', '能写一个带表格和弹窗的页面', '42 个页面'],
       ['第 7 步', 'Axios 拦截器 + 统一拆包', '业务代码只拿 data', 'request.js'],
       ['第 8 步', '一个算法（先 Dijkstra）+ 单测', '能脱离 Web 框架测试', '任务 3'],
       ['第 9 步', 'Git 分支与 PR', '两人不互相覆盖', '四人协作'],
       ['第 10 步', '部署：build + nginx + 生产数据库', '别人能用网址访问', '中期后待做']],
      widths=[1.6, 6.0, 5.4, 4.0])

para('')
para('最后一句：这份系统真正的知识密度不在"用了多少技术"，而在「四个人、八周、'
     '一台笔记本，把七项算法和一条业务链做出可核对的数字」。'
     '技术栈是工具，取舍与可验证性才是工程能力。', 10, NAVY, True)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print('已生成：%s' % OUT)
print('  大小：%.1f KB' % (os.path.getsize(OUT) / 1024))
