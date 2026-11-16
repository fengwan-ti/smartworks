# -*- coding: utf-8 -*-
"""生成《A 的部分：做了什么 · 怎么实现 · 为什么这么做》。"""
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
       r'\A的部分-实现说明-v1.0.docx')

NAVY = RGBColor(0x16, 0x2E, 0x58)
TEAL = RGBColor(0x0B, 0x7B, 0x84)
ORANGE = RGBColor(0xC0, 0x5A, 0x1E)
RED = RGBColor(0xB0, 0x2A, 0x1E)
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


def title(text, size=19):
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
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def h2(text, color=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = color or TEAL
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


def code(lines, size=8):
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


def block(what, impl, why_pro, why_plain, verify=None):
    """统一四段：做了什么 / 怎么实现 / 为什么（专业）/ 为什么（大白话）+ 怎么验证。"""
    rows = [['做了什么', what],
            ['怎么实现', impl],
            ['为什么（专业）', why_pro],
            ['为什么（大白话）', why_plain]]
    if verify:
        rows.append(['怎么验证', verify])
    table(['', '内容'], rows, widths=[2.4, 14.6], size=9)
    tb = doc.tables[-1]
    try:
        for r in tb.rows[1:]:
            label = r.cells[0].text.strip()
            color = ORANGE if label.startswith('为什么（大白话') else None
            if color:
                for p in r.cells[1].paragraphs:
                    for run in p.runs:
                        run.font.color.rgb = color
    except Exception:                                              # noqa: BLE001
        pass


# ============================================================ 封面
title('SmartWorks 智能车间感知分析与决策平台')
title('A 的部分：做了什么 · 怎么实现 · 为什么这么做', 13)
center('版本 v1.0　｜　2026-11-15　｜　角色：组长 / 平台与集成')
para('')
center('每块都按「做了什么 → 怎么实现 → 为什么（专业）→ 为什么（大白话）→ 怎么验证」写', 9.5)

# ============================================================ 一 总览
h1('一、一句话定位')
para('我负责的不是某个业务模块，而是「让四个人能同时干活的那层地基」：'
     '统一数据规范、统一接口形态、权限框架、主数据、工程脚本、以及把所有人的代码合进主干。'
     '另外独立交付课程任务 3（路径规划）。', 10)

para('')
para('打个比方：', 10, ORANGE, True)
para('我是盖房子里的「打地基 + 拉水电 + 定施工规范」那个人。'
     'B/C/D 各自盖各自的楼层（工艺、执行质量、设备物流），'
     '我保证他们的墙能对齐、水电接口一样、最后能拼成一栋楼。', 10)

h2('交付总览（代码量按真实文件统计）')
table(['#', '交付块', '关键文件', '行数'],
      [['1', '项目骨架与 12 应用划分', 'config/settings.py、12 个 app 目录结构', '—'],
       ['2', '统一响应体与统一异常', 'core/exceptions.py、core/pagination.py', '110'],
       ['3', '权限体系（认证+权限码+数据范围）', 'core/permissions.py、core/scopes.py、core/services.py', '340'],
       ['4', '主数据 7 张表', 'masterdata/models.py、views.py、serializers.py、constants.py', '404'],
       ['5', '系统管理六页（前端）', 'views/system/*.vue', '1452'],
       ['6', '员工技能矩阵', 'planning/models.py、views.py、serializers.py', '620'],
       ['7', '任务 3 路径规划（算法+页面）', 'apps/algorithms/scheduling/path/*、PathPlanner.vue', '922'],
       ['8', '看板聚合接口', 'analytics/views.py', '135'],
       ['9', '数据规范与可执行检查', 'check_schema.py、data-standard.md', '208'],
       ['10', '工程脚本与集成合并', 'scripts/*（8 bat + 11 py）、合并 4 人代码', '2117'],
       ['—', '测试（65 个用例）', 'core/tests/*、path/tests/*', '733'],
       ['—', '**合计**', '', '**约 10,750 行**']],
      widths=[0.8, 5.6, 7.6, 3.0], size=8.5)

para('')
para('统计口径：只算我写的文件（含注释与空行）。'
     '数据来源见脚本 scripts/measure_a_work.py（可直接复跑核对）。', 9, GREY)

# ============================================================ 二 骨架
h1('二、项目骨架与 12 应用划分')

block('搭建 12 个 Django 应用的标准骨架，并统一全部配置：'
      'DRF 分页与异常处理器、CORS、数据库（默认 SQLite 可切 PostgreSQL）、'
      'Swagger、simple-history、import-export、时区与语言。',
      'config/settings.py 用 .env 控制可变项（DB_ENGINE / DJANGO_DEBUG / '
      'DJANGO_ALLOWED_HOSTS）；每个 app 结构固定为 '
      'models / serializers / views / urls / filters / admin / migrations / tests；'
      'config/urls.py 统一挂 12 个前缀（/api/v1/<app>/）。',
      '四人并行开发的前提是「结构一致」：一个人把业务写在 views.py，'
      '另一个人写在 services.py，合并时就要吵。骨架固定后，'
      '谁的代码放哪里是约定而不是选择，合并成本大幅下降。',
      '十二个抽屉，每个抽屉只放一类东西，而且抽屉的位置固定。'
      '这样谁找什么都知道去哪找，谁改什么都不会翻乱别人的抽屉。',
      'Django check 无问题；12 个应用共 249 条 API 路由可枚举。')

block('12 个应用怎么切：按业务边界，不按技术分层。',
      'core（用户/角色/菜单/字典/日志/通知）、masterdata（7 张主数据表）、'
      'process（工艺模板/路线/BOM/换型）、order（订单/MPS/预测）、'
      'planning（排产/工单/工序/技能）、inventory（仓/库位/批次/出入库/成品仓）、'
      'production（在制品/报工/异常/追溯）、quality（检验/缺陷/SPC/视觉）、'
      'equipment（设备/能力/时序/告警/维修）、logistics（路网/AGV/搬运/调度）、'
      'analytics（看板聚合）、integration（外部接入，预留）。',
      '按业务边界切，才能做到「一张表只归一个应用、一个应用只归一个人」。'
      '按技术分层（所有 model 放一起）在单人项目里很整齐，'
      '但在四人并行时每天都有人改同一个文件，迁移文件互相覆盖。',
      '不是按「前端一个人、后端一个人」分工，而是按「工艺一个人、设备一个人」。'
      '因为一个人最懂自己那摊的表，改起来不用问别人。',
      'git log 可见每人只改自己应用的目录（除少量跨模块修复）。')

para('')
para('一次真实的架构让步（可以主动讲，显得想过问题）：', 9.5, TEAL, True)
para('一个 Django 应用只有一个 models.py，但原料仓归 C、成品仓归 D。'
     '两人同时改这个文件会让 makemigrations 互相覆盖。'
     '所以把 models.py 拆成 models_warehouse.py（C）与 models_finished.py（D），'
     '外层只做汇总导入。成本 10 分钟，收益是两个人可以并行改表。')

# ============================================================ 三 统一响应
h1('三、统一响应体与统一异常')

block('所有接口返回同一个结构；所有异常也被转成这个结构。',
      '成功：{"code":0,"message":"ok","data":...}；'
      '分页：{"code":0,"data":{"count","page","page_size","results"}}；'
      '失败：{"code":<业务码>,"message":"<一句话中文>","data":null}。'
      '由 apps/core/exceptions.py 的 unified_exception_handler 统一处理，'
      '在 settings 的 REST_FRAMEWORK.EXCEPTION_HANDLER 注册。',
      '四人并行时，接口形态不一致会在合并阶段反复对齐（有人返回数组、'
      '有人返回对象、有人把错误放在 message 有人放在 detail）。'
      '统一后前端只写一次拆包逻辑，后续新增接口零成本。',
      '所有回信都是同一个信封。前端只看信封上的邮戳（code）：'
      '0 就是成功，其他就把 message 弹给用户。这样前端不用为每个接口写一套解析。')

h2('错误码分段')
table(['号段', '归属', '示例'],
      [['10001 / 10005 / 10006', '通用（参数校验 / 方法不允许 / 限流）', '参数校验失败'],
       ['10101 / 10201 / 10202', '认证与授权（登录失败 / 未认证 / 无权限）', '没有执行该操作的权限'],
       ['10301 / 10409', '不存在 / 并发冲突', '记录已被他人修改，请刷新'],
       ['10900', '未捕获异常（兜底 500）', '服务器内部错误'],
       ['11001 / 11002', '业务规则异常（BizError）', '工单数量必须大于 0'],
       ['12001~12004', 'B：工艺', '工序类型不在数据字典内'],
       ['13xxx', 'C：质量', '—'],
       ['14201~14602', 'D：设备与物流', '两点不连通'],
       ['19000 段', '算法异常', '预测数据文件不存在']],
      widths=[4.6, 7.4, 5.0])

para('')
para('这里有一个必须讲清的区别（老师很容易追问）：', 9.5, ORANGE, True)
table(['', 'HTTP 状态码', '业务错误码'],
      [['表达什么', '失败的大类（给网关、运维、监控看）', '失败的具体原因（给前端和用户看）'],
       ['例子', '400 / 401 / 403 / 404 / 409 / 500', '10001 / 10201 / 10202 / 10409'],
       ['前端怎么用', '一般只看「是不是 2xx」', '决定弹什么提示文案'],
       ['大白话', '挂号单上的「科室」', '医生写的「诊断」']],
      widths=[2.6, 7.0, 7.4])
para('两个都要有。只用 HTTP 码，前端只能提示「失败了」；只用业务码，'
     '运维和网关看不懂。', 9.5)

# ============================================================ 四 权限
h1('四、权限体系（认证 + 权限码 + 数据范围 + 菜单树）')
para('这块是我认为最值得讲的部分，因为它真正落地到了「同一个人看到不同东西」。')

h2('4.1 认证：Token')
block('登录成功返回 Token，之后每个请求带 Authorization: Token xxx。',
      'DRF 的 rest_framework.authtoken；登录接口校验用户名密码后 get_or_create Token；'
      '未认证统一返回 401 + 10201。',
      '前后端分离部署时，前端是独立的静态资源，不能用 Cookie-Session（跨域麻烦、'
      '还要 CSRF）。Token 是无状态的，前端放 localStorage，最省事。',
      'Token 就是「登录后发的通行证」，每次进门出示一次。'
      'Session 像「门卫记住你的脸」，但门卫（后端）和你在不同小区时就不方便了。')

h2('4.2 授权：角色 → 菜单 → 权限码')
block('权限码决定「能不能调用这个接口」；权限码不是写死在角色上，'
      '而是挂在菜单上，角色勾选菜单就间接获得了权限码。',
      'user_permission_codes(user)：'
      '① 超管直接 bypass（不查库，更快也更符合「超管看全部」）；'
      '② 普通用户取 user.roles → 每条角色的菜单 → 菜单上的 permission_code 去重；'
      '③ ViewSet 声明 required_perm，ModulePermission 判断是否在集合里。',
      '把权限码挂在菜单上有三个好处：'
      '①一个配置入口（配菜单=配权限）；'
      '②前端侧边栏与后端接口用的是同一份数据，不会出现「菜单能看见但接口 403」；'
      '③组织变化时改勾选即可，不用改代码。',
      '权限表不是单独一张表，而是「菜单上贴了个小标签，写着需要什么权限」。'
      '角色勾上这个菜单，就等于拿到了这个标签。一处配置，两处生效。')

code(['# apps/core/permissions.py（节选）',
      'def user_permission_codes(user):',
      '    if user is None or not user.is_authenticated:',
      '        return set()',
      '    if user.is_superuser:            # 超管全放行，不走查库',
      '        return {"*"}',
      '    return set(user.roles.filter(menus__is_active=True)',
      '               .values_list("menus__permission_code", flat=True)) - {None, ""}',
      '',
      'class ModulePermission(BasePermission):',
      '    def has_permission(self, request, view):',
      '        need = getattr(view, "required_perm", None)',
      '        if not need:                  # 没声明 = 只要求登录',
      '            return True',
      '        return need in user_permission_codes(request.user)'])

h2('4.3 一个刻意的设计：权限码做粗粒度')
table(['', '细粒度（读写分码）', '粗粒度（我们的选择）'],
      [['权限码数量', '每个资源 2 个：read / write，约 30+ 个', '每个资源 1 个，约 15 个'],
       ['维护成本', '四人维护 30 多个码，漏配就 403', '一资源一码，配错概率低'],
       ['出错现象', '「莫名 403」，排查成本高', '要么全有要么全无，容易判断'],
       ['要细分怎么办', '—', '把 required_perm 改成 dict 按方法取值即可，框架已支持'],
       ['大白话', '门上有两把锁（进得去/改得了）', '一把锁：能进门就都能干，够用']],
      widths=[2.6, 7.2, 7.2])
para('理由：课程项目里「能不能改」和「能不能看」的边界并不重要，'
     '重要的是**别让四个人因为漏配权限码而互相卡住**。', 9.5)

h2('4.4 数据范围（DataScope）')
block('权限码管「能不能调接口」，数据范围管「能看到哪些行」。',
      'core/scopes.py：DataScope.filter_queryset 会尝试从模型上找 scope_field'
      '（department / workshop 等），按当前用户的归属值过滤；'
      '超管直接 pass-through；模型没有该字段则不过滤；用户没有归属值也返回全部。',
      '多车间/多部门场景下，「能调接口」不等于「能看全量数据」。'
      '先做好这层框架，第二代接多车间时不用改视图。',
      '门禁让你进了这栋楼，但数据范围决定你只能看自己负责的那几个工位的数据。',
      '12 个测试覆盖：超管放行、部门过滤、车间过滤、匿名拒绝、'
      '无字段不过滤、无归属值不过滤。')

h2('4.5 菜单树与踩过的坑')
block('登录后返回一棵菜单树，前端据此渲染侧边栏。',
      'services.build_menu_tree(user)：超管取全部菜单，普通用户取角色菜单；'
      '然后建父子树、按 sort 排序。',
      '菜单树是「权限 + 导航」两件事的合体：它既决定了你看得见哪些入口，'
      '也决定了你有哪些权限码。所以它必须由后端算，不能前端自己拼。',
      '侧边栏不是写死的，是后端按你的身份算出来发你的。'
      '换岗位就换一份菜单，不用改程序。',
      '实测：admin 11 个根节点、planner 5 个、c1（质检员）2 个、'
      'op_zhang（操作工）2 个、sc1（调度员）2 个。')

para('')
para('⚠️ 这里踩过一个很隐蔽的坑（值得讲，因为它影响了所有人）：', 9.5, RED, True)
table(['', '内容'],
      [['现象', '给角色只勾了叶子菜单（如「产品」「物料」），父目录「主数据」没勾，'
                '结果侧边栏**整个空的**'],
       ['根因', 'build_menu_tree 只按「已分配菜单」建树；父目录不在集合里，所有节点都没有根'],
       ['为什么难查', '权限码是对的（4 个码都在），接口也是 200，'
                     '只有界面空 —— 看起来像前端 bug'],
       ['修法', '建树前自动补齐每个节点的祖先目录（inactive 的父节点不补）'],
       ['附带收益', '现在「只勾叶子也行」，配置角色的人不用再记得勾父目录']],
      widths=[2.6, 14.4])

# ============================================================ 五 主数据
h1('五、主数据：7 张表 + 一套通用基类')

block('产品族 / 产品 / 物料 / 客户 / 供应商 / 车间 / 工位，共 7 张表；'
      '7 个 ViewSet 共用一个基类；工位常量做成单一来源。',
      'masterdata/models.py 定义 7 张表（统一 R1~R9 规范）；'
      'views.py 的 BaseMasterDataViewSet 统一提供分页/搜索/排序/options 下拉/权限；'
      'constants.py 定义 WORKSHOPS 与 WORKSTATIONS（12 个工位，'
      '每个带 agv_load_point：N004 / N006 / N013~N020 / N026 / N029）。',
      '主数据是全系统的字典，必须「一处定义、处处引用」。'
      '工位和 AGV 装卸点是排产与物流的接缝，如果两处各写一份，'
      '排产算出来的目的地和 AGV 认得的点位就会对不上。',
      '主数据就像全公司的「通讯录」。通讯录如果有三份，'
      '每个人记的电话都不一样，就必然打错电话。',
      '实测：13 个工位（含下料区 ST-CUT-01 @ N006）、12 个装卸点不重复；'
      '每个 ViewSet 都有 /options/ 下拉接口供前端用。')

para('')
para('这里也有一次真实的修错：', 9.5, ORANGE, True)
para('init_demo 里原来**另写了一份工位列表**，没引用 constants.py。'
     '结果清理掉旧工位后，它又被重建出来，和新的 ST-CUT-01 同时挂在 N006 上'
     '（一个节点挂了两个工位）。已改成引用同一份常量，'
     '并在数据检查里加了「装卸点唯一性」告警。')

# ============================================================ 六 前端
h1('六、系统管理六页 + 通用组件（前端）')

block('用户管理 / 角色管理 / 菜单管理 / 数据字典 / 操作日志 / 通知，六页全部真实可用；'
      '另外提供表格、查询区、字典下拉、节点选择器四个通用组件。',
      'UserList：密码可选（新建默认 123456，编辑留空不改），'
      '部门/岗位/角色三个下拉，重写序列化器的 create/update 以正确 set_password 与 m2m set。'
      'RoleList：「分配菜单」抽屉用 el-tree，提交时**连半选的父节点一起提交**'
      '（否则子菜单会父级缺失）。'
      'MenuList：树表，展示编码/类型/路由/权限码。'
      'DictList / LogList / NotificationList：只读查询。',
      '平台类页面必须「零培训可用」，因为它要给厂长和系统管理员用，'
      '不能要求他们懂技术。所以这里花的时间不在功能，在细节：'
      '密码留空表示不改、半选父节点自动带上、字典下拉自动加载。',
      '这些页面是「给不懂技术的人用的」。所以能少让他们填一个字段就少一个，'
      '能自动带出来的就别让他们选。',
      '实测：建用户返回 201、密码可校验、角色正确挂上；'
      '角色改菜单后重新登录侧边栏即变。')

para('')
para('一条设计判断（答辩可能被问）：', 9.5, TEAL, True)
para('「操作日志」和「通知」两页都做成**只读**。'
     '日志一旦可改就失去追溯意义；通知如果允许手工新建，就会变成留言板，'
     '失去「系统提醒」的语义。')

# ============================================================ 七 员工技能
h1('七、员工技能矩阵（为什么放在我这里）')

block('一张「人 × 工序」的技能表，支持「按工序找合格的人」与「人员×工序热力矩阵」。',
      'planning.EmployeeSkill：user × step_type 唯一约束（一人一工序一条，'
      '改等级就改这条，不叠加）；level 三档（junior/mid/senior）；'
      'step_type **直接复用 apps/equipment/constants.StepType**，不另定义。'
      '接口三个：qualified/（按工序+最低等级+是否持证找合格人）、'
      'matrix/（矩阵）、step-types/（11 个工序下拉）。',
      '技能矩阵本质是「人员主数据」，和产品、工位属同一类（全系统共用的字典）。'
      'B 的排产要按工序找合格的人，只需只读引用，不必自己再建一套人员表。'
      '工序类型必须复用同一份枚举，否则 B 说 rough_turning、我说 rough-turn，'
      '派工时查不到人。',
      '「谁能干哪道工序」是全公司都要知道的事，不是排产模块的私事。'
      '所以放在公共档案里，排产只是来查。',
      '实测：11 种工序、qualified 过滤正确、非法工序类型返回 11003、'
      '矩阵返回 11 列；3 名操作工共 42 条技能可演示。')

# ============================================================ 八 任务3
h1('八、课程任务 3：路径规划（算法 + 可视化 + 对照实验）')
para('这是七项任务里唯一「完全由我独立交付」的一项，也是答辩时最该讲深的一项。')

h2('8.1 算法层')
block('路网建模、单源最短路、全对全距离矩阵、连通性检查、多停靠点巡回。',
      'apps/algorithms/scheduling/path/graph.py：'
      'build_adjacency（邻接表，一条双向边展开成两条）、'
      'dijkstra（heapq 优先队列 + prev 回溯还原路径）、'
      'build_distance_matrix（29 源 → 841 格）、check_connected、'
      'NodeNotFound / UnreachableError。'
      'planner.py：最近邻构造 + 2-opt 改良。',
      '全部实现为纯函数：入参是节点与边的列表，不认识数据库、不认识 Django。'
      '这样算法可以脱离 Web 框架单测，也能被实验脚本直接喂合成数据。'
      '不可达一律返回 None 而不是填一个大数 —— 填大数会让调度把「到不了」'
      '当成「绕得远但能干」，方案到现场执行不了。',
      '算法就是一台计算器：给它数字，它给答案。它不需要知道数据是从数据库来的'
      '还是从 Excel 来的。这样换个数据来源、或者拿假数据试，都不用改它。',
      '14 个测试跑在 SimpleTestCase 上（不建库），全部通过；'
      '全对全 841 格 0.45 ms。')

code(['def dijkstra(adj, start):',
      '    dist = {c: None for c in adj}; dist[start] = 0',
      '    prev = {c: None for c in adj}',
      '    heap = [(0, start)]',
      '    while heap:',
      '        d, u = heapq.heappop(heap)',
      '        if dist[u] is not None and d > dist[u]:',
      '            continue                      # 跳过堆里的过期记录',
      '        for v, w in adj[u]:',
      '            nd = d + w',
      '            if dist[v] is None or nd < dist[v]:',
      '                dist[v] = nd; prev[v] = u',
      '                heapq.heappush(heap, (nd, v))',
      '    return dist, prev'])

h2('8.2 可视化层（PathPlanner.vue，665 行）')
block('用真实路网坐标画 SVG，画出最短路径，并且可以交互选点。',
      '从后端取 29 个节点的真实 x/y，按 viewBox 等比映射；'
      '注意路网的 y 轴向北为正、SVG 向下为正，所以做了翻转。'
      '交互三条：①鼠标移到节点 → 放大 1.6 倍 + 弹出「编号 名称」标签'
      '（用 SVG text 而不是浏览器 title，因为 title 要等 1 秒）；'
      '②直接点节点选起终点（先起点、再终点、第三次重来，顶部提示条实时告诉你下次点会设成什么）；'
      '③右下角靠边的节点，标签**自动左翻**，避免被画布裁掉。',
      '答辩时「能看能点」比「能跑」更有说服力。'
      '而原生 title 的延迟会让演示很别扭，所以宁可自己画标签。'
      '另外「选点器与图双向联动」是特意做的：鼠标悬停在下拉项上，'
      '图上对应节点也放大 —— 因为 el-select 的选项拿不到稳定的 hover 事件，'
      '所以自己写了 NodePicker 组件。',
      '图上每个点都能点、能悬停看名字，跟看地图 App 一样。'
      '不然只有一条线，别人不知道这条线是从哪到哪。',
      '实测 N004→N029 = 46.00 米；N006→N026 = 39.0 米 / 7 节点。')

h2('8.3 实验层（三组对照）')
table(['实验', '怎么做的', '结果', '这一步证明了什么'],
      [['正确性', '暴力枚举所有不超过 7 跳的简单路径，取最短', '5 对起终点 **5/5 完全一致**',
        'Dijkstra 取到的确实是最优解，不是近似'],
       ['口径代价', '对比「按跳数最少（BFS）」与「按距离最短」',
        '406 个点对中 **122 个（30%）会绕远**，最坏 N013→N017 多走 **30,640 mm（+134.2%）**',
        '量化了「按跳数规划」这个常见错误口径的代价'],
       ['一致性', '读队友 D 交付的 29×29 矩阵，逐格比对', '**841 格零误差**',
        '两个人各自独立实现，算的是同一个东西']],
      widths=[2.2, 6.2, 5.4, 3.2])
para('')
para('必须如实说明的一点（讲了更加分）：', 9.5, RED, True)
para('29 节点规模下，暴力枚举也不慢（5 对共 1.0 ms）。所以**不能说「比暴力快几个数量级」**。'
     '选 Dijkstra 的理由是复杂度可扩展：换到 200 节点的车间，暴力枚举直接跑不出来。'
     '把这一点讲清楚，比虚报一个加速比更可信。', 9.5)

# ============================================================ 九 看板
h1('九、看板聚合接口（analytics）')

block('一个接口返回首页需要的全部数字：10 项 KPI + 路网体检 + 七项任务进度 + 待办 + 当前账号可见范围。',
      'GET /api/v1/analytics/dashboard/。'
      'KPI 用 count 聚合；路网体检用**单次 BFS** 判连通（不算距离矩阵）；'
      '任务进度读常量表；当前账号可见范围调 build_menu_tree。',
      '首页是答辩第一眼。原来前端并发发 5~6 个请求，任何一个慢或失败，'
      '页面就残一块。聚合接口要么全成要么全失败，状态明确、好排查；'
      '而且 count 在服务端可以合并优化，前端拿不到这个能力。',
      '与其让前台跑六趟去问六个部门要数字，不如一个人跑一趟全问回来。'
      '少一趟出错的机会。',
      '稳态 8 ms（首次 422 ms 是 Python 模块加载）。')

para('')
para('这里有一次真实的性能修复：', 9.5, ORANGE, True)
para('初版我在首页顺带算了 29×29 距离矩阵，接口 **430 ms**。'
     '但首页只需要「是否全连通」一个布尔值，不需要矩阵；'
     '改成单次 BFS 后降到 **8 ms**。'
     '教训：**不要在聚合接口里做重计算，那是另一个接口的职责。**')

# ============================================================ 十 规范
h1('十、数据规范与可执行检查（check_schema）')

block('定九条字段规范，并做成一条命令自动检查 88 张表；违规时退出码非 0。',
      'R1 表名前缀 / R2 code / R3 name / R4 is_active / R5 created_at / '
      'R6 金额 decimal(12,2) / R7 数量 decimal(12,3) / R8 主键 id / R9 __str__。'
      'check_schema 读 Django 的 _meta（不是读源码文本），'
      '对不适用规范的表要求在模型上显式声明 schema_exempt 并写理由。',
      '规范写在文档里不会自己生效 —— 一周就会松掉。'
      '做成检查后，违规是「构建失败」而不是「下次注意」。'
      '读 _meta 而不是读代码文本，是因为这里要检查的是**实际建出来的表**，'
      '改错了照样查得出来（读文本容易被绕开）。',
      '不靠人眼看代码，而是「造好了拿卡尺量」。量的是真实建出来的东西，'
      '不是「看起来像样的代码」。',
      '首轮查出 **28 项违规**（全在自己代码里），修完 **28 模型 0 违规**。')

para('')
para('一个容易被追问的细节：为什么例外要写在模型上？', 9.5, TEAL, True)
para('因为「例外」必须留下痕迹和理由。如果允许悄悄不遵守，'
     '规范三个月就形同虚设。写进模型后，任何例外都能被 grep 出来，'
     '而且必须在代码里说明为什么这类表不需要 code/name（比如「人×工序」关联表）。')

# ============================================================ 十一 工程
h1('十一、工程脚本与集成合并（这部分最不显眼，但最省大家时间）')

block('8 个双击式脚本 + 11 个 Python 脚本，覆盖「装环境 → 建库 → 启动 → 停止 → '
      '提交推送 → 装视觉依赖 → 重载菜单」。',
      '0-环境自检 / 1-安装依赖（建 venv + 按 requirements 装 + npm install）/ '
      '2-初始化数据库（5 步幂等：建表 → 基础数据 → 11 个 seed → 业务数据）/ '
      '3-启动系统（起后端 8000 + 前端 5173）/ 4-提交并推送（询问式拉取）/ '
      '5-停止系统（按端口 kill）/ 6-安装视觉与预测依赖（清华源优先）/ '
      '7-重载菜单与字典。',
      '四人都是新手，任何「请打开命令行执行某命令」都会出错'
      '（实测有人把 pip 命令粘进资源管理器地址栏）。'
      '双击脚本把「命令 + 路径 + 编码 + 顺序」都固化下来，'
      '把出错概率降到最低。而且换机器重来时不靠记忆。',
      '把「要敲的命令」变成「能点的按钮」。'
      '新手不会打错按钮，但一定会打错命令。',
      'db_init 完整跑通一次约 3 分钟，可重复执行不产生重复数据；'
      'stop_system 实测能按端口停干净。')

block('把人代码合进主干，并修合并后暴露的 7 类共 30 多个问题。',
      '合并 origin/feature/process-w1-model（该分支已先行合并 main、D 的 dw3、'
      'C 的 apps），一次合并集齐四人的工作，零冲突；'
      '之后逐项验证并修复。',
      '四人的分支各自引入不同假设（旧版 requirements、自己那份工位列表、'
      '自己那套菜单），单看每个人都是对的，合到一起才出问题。'
      '集成阶段的价值就是把这些「局部正确」变成「全局正确」。',
      '四个人各交一块拼图，每块单看都挺好看，但拼起来发现边框对不上。'
      '我的活是把边框修齐。',
      '合并后 88 张表、249 条接口、152 个测试、14 个页面可点；详见下一章。')

# ============================================================ 十二 坑
h1('十二、我踩过的坑与修法（这部分最容易被问「你们遇到过什么问题」）')
table(['#', '现象', '根因', '修法'],
      [['1', 'migrate 报 Dependency on app with no migrations: core',
        '只有 migrations/__init__.py 没有迁移文件，而 admin 依赖 core.User',
        '初始化脚本补第 1 步 makemigrations'],
       ['2', 'pip 安装 0.1 秒失败且无输出',
        '用相对路径 .venv\\Scripts\\python 启动，父进程 cwd 是 scripts，路径解析错',
        '改绝对路径并截获子进程输出'],
       ['3', '浏览器打不开 127.0.0.1:5173', 'Vite 只监听 IPv6 的 ::1',
        '统一用 localhost；启动脚本打印提示'],
       ['4', '一键推送说「没有改动」就退出，代码没推上去', '「无改动」分支直接 return',
        '改为无论有无改动都继续推送'],
       ['5', '产品页状态列全空白', 'BaseTable 的 v-if 与 v-slot 写在同一 template 上',
        '判断移入插槽内部'],
       ['6', '边一条都画不出来', '边序列化返回 from_code/to_code，前端按 from_node_code 取',
        '字段名对齐，并加端到端取数验证'],
       ['7', '计划员登录后侧边栏全空',
        'build_menu_tree 只按已分配菜单建树，父目录缺失则无根',
        '**自动补齐祖先目录**（这条影响所有人）'],
       ['8', '看板接口 430 ms', '在首页顺带算了 29×29 距离矩阵',
        '改单次 BFS 判连通，降到 8 ms'],
       ['9', 'demo_w5_schedule 直接崩：UnicodeEncodeError',
        '命令里用了 −（U+2212）等字符，Windows 中文控制台 GBK 编不出来',
        '全仓库扫描并批量替换 64 个文件，复核为零'],
       ['10', '队友能看到的页面我看不到 / 看不到的页面他有',
        'C 的 17 个页面文件在仓库里，但路由与菜单都没注册（孤儿页面）',
        '补 17 条路由 + 生产执行/质量管理两个目录，菜单 39 → 58'],
       ['11', '视觉（任务 4/5）与预测（任务 7）返回空结果但不报错',
        '缺 numpy / opencv / statsmodels，属「静默失效」',
        '写脚本扫描全部第三方 import 逐个试导入 → 补进 requirements + 一键安装脚本'],
       ['12', '新机器一键初始化第 1 步就失败',
        'sh() 用 [cmd.exe,/c,cmdline] 传参，内层引号被 list2cmdline 转义',
        '改用 shell=True；并修子进程输出 GBK 编码崩、业务数据不幂等'],
       ['13', '乐观锁返回体是 10409 但 HTTP 是 400',
        '只在子类写 status_code=409 无效，父类默认参数覆盖回 400',
        '通过 super().__init__(status_code=...) 传'],
       ['14', '乐观锁每次都误报「已被修改」',
        '接口时间只到秒、库里到微秒，按 1 毫秒容差永远不等',
        '容差改为 1 秒（并在注释里写清原因）'],
       ['15', '自动拉取把仓库卡在 rebase 冲突里，工作区看着像文件被删',
        '仓库有合并提交，pull --rebase 会把合并摊平后重放，必冲突',
        '改成 pull --no-rebase（merge）+ 拉取前先询问'],
       ['16', '8 MB 的数据库备份被提交进仓库', 'db.sqlite3.bak 未加忽略规则',
        '从 git 撤出 + 补 .gitignore 规则']],
      widths=[0.8, 4.6, 6.0, 5.6], size=8)

# ============================================================ 十三 选型
h1('十三、我的技术选型理由（一句话版）')
table(['选择', '替代方案', '我为什么这么选'],
      [['统一响应体 {code,message,data}', '每个接口自定义结构',
        '四人并行，形态不一致会在合并时反复对齐'],
       ['业务码 + HTTP 码双轨', '只用其中一种',
        'HTTP 码给运维看，业务码给用户看，缺一个都不够'],
       ['Token 认证', 'Session + Cookie', '前后端分离部署，Token 无状态最省事'],
       ['权限码挂在菜单上', '权限码挂在角色上',
        '一处配置两处生效，菜单能看见就一定能调用'],
       ['粗粒度权限码', '读写分码', '30 多个码漏配就莫名 403，排查成本高于收益'],
       ['算法纯函数', '算法写在视图里', '能脱离 Web 框架单测，也能被实验脚本复用'],
       ['不可达返回 None', '填 999999', '填大数会让调度把「到不了」当成「绕得远」'],
       ['聚合接口', '前端并发多请求', '首页任一请求失败页面就残一块；8 ms 够快'],
       ['单次 BFS 判连通', '算全对全矩阵', '首页只要一个布尔值，不该做重计算'],
       ['可执行规范检查', '文档约定 + 人肉 review', '文档不会自己生效；检查读真实表结构'],
       ['双击 bat', '命令行说明 / Docker', '新手打错命令的概率远高于点错按钮'],
       ['幂等初始化', '手工灌数据', '换机器、重跑、给队友部署都要靠它']],
      widths=[4.4, 4.2, 8.4])

# ============================================================ 十四 话术
h1('十四、答辩时怎么讲我的部分')

h2('30 秒版（时间紧时用这个）')
para('「我是组长，负责平台与集成。具体三件事：'
     '一是地基——统一响应体、统一异常、权限框架、主数据 7 张表和 88 张表的字段规范；'
     '二是课程任务 3 路径规划，算法加可视化页面；'
     '三是集成——把四个人的代码合进主干并修掉合并暴露的问题。'
     '代码约 1 万行，测试 65 个。」', 9.5, NAVY)

h2('90 秒版（正常汇报用这个）')
para('「我的部分可以分四层说。'
     '**最底层是规范**：九条字段规范 + check_schema 一条命令检查 88 张表，'
     '首轮查出 28 项违规，现在 0 违规。'
     '**往上是接口层**：统一响应体、统一异常、错误码按号段分工，'
     '前端只判断 code===0 —— 这让四个人并行开发不用反复对齐接口形态。'
     '**再往上是权限**：角色→菜单→权限码三层，超管放行、对照账号受限，'
     '实测 admin 11 个根菜单、质检员 2 个。'
     '**最上面是业务与算法**：主数据 7 张表、员工技能矩阵、'
     '以及任务 3 路径规划 —— Dijkstra 全对全 841 格 0.45 毫秒，'
     '与队友的矩阵逐格比对零误差，与暴力枚举 5 对全部一致。'
     '另外我做了 8 个双击脚本，让四个人换机器都能一次装好。」', 9.5, NAVY)

h2('被追问时的标准答法')
table(['老师可能问', '怎么答'],
      [['你为什么做权限，不直接都用超管？',
        '需求里明确要求「超管看全部、岗位只看自己的」。'
        '而且工厂落地时，操作工不能看到成本和订单金额。'
        '我们实测了：质检员登录只看到质量管理 2 个根菜单。'],
       ['841 格零误差怎么证明不是自测自过？',
        '矩阵是队友 D 独立实现并交付的 JSON，我读他的文件、'
        '用我的算法重算 29×29 逐格比对。两个人的实现相互独立，'
        '结果一致才能说明口径统一。这条测试是常驻测试，以后谁改坏了立刻红。'],
       ['为什么只深入讲一个算法？',
        '七项算法都已经实现并出指标（AGV 调度 −62.8%、预测 MAPE 2.49%），'
        '但任务 3 是我独立交付、且有「与独立实现逐格比对」这种硬证据，'
        '所以拿它做深度案例。其余六项由队友负责，我讲的是集成视角。'],
       ['1 万行代码里有多少是你真正理解的？',
        '凡是我列的这些：异常处理、权限、菜单树、主数据、'
        '乐观锁、路径算法、聚合接口、脚本，每一行我都能解释为什么这么写。'
        '团队代码合并进来的部分，我按「能解释才允许合入」的原则 review 过，'
        '合并后修了 16 类问题（GBK 崩溃、孤儿页面、静默失效的依赖等），'
        '这些修不了就说明没读懂。'],
       ['你们的数据是真的吗？',
        '图像和订单是老师提供的真实数据，直接跑通；'
        '设备时序老师没有提供，用自研模拟器生成，并在文档里明确标注了哪部分是模拟的。'
        '没有把模拟数据说成真实数据。']],
      widths=[5.0, 12.0], size=8.5)

# ============================================================ 十五 没做
h1('十五、我还没做的（诚实清单）')
table(['#', '没做的', '为什么', '打算怎么办'],
      [['1', '前端自动化测试', '人力有限，优先保证算法与权限的测试',
        '中期后补 Playwright 冒烟用例，覆盖 6 个主流程'],
       ['2', '8 个基础台账页仍是占位', '纯 CRUD，优先级低于算法页面',
        '按标准页模板批量补，单页约 1.5 小时'],
       ['3', '角色专属首页（我的待办）', '13 个定制首页投入产出比太低',
        '合并成「一个工作台按角色显示待办卡片」，约 1 小时'],
       ['4', '细粒度权限（读写分码）', '维护成本高于收益',
        '需要时把 required_perm 改成 dict 按方法取值，框架已支持'],
       ['5', '生产部署（nginx + PostgreSQL）', '第一代是演示版',
        '中期后做 8 步部署清单，前端代码几乎不用改'],
       ['6', '多用户并发压测', '演示规模无压力场景',
        '切 PostgreSQL 后补并发测试']],
      widths=[0.8, 4.6, 5.4, 6.2])

para('')
para('最后一句（如果老师问「你觉得你的部分最大的价值是什么」）：', 9.5, ORANGE, True)
para('「最大的价值不是写了多少行，而是让四个人能在同一套规范下并行干活还不返工。'
     '统一响应体、可执行的数据规范、权限框架、双击脚本，'
     '这些东西本身不产出功能，但它们决定了四个人能不能拼成一栋楼。」', 9.5, NAVY, True)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print('已生成：%s' % OUT)
print('  大小：%.1f KB' % (os.path.getsize(OUT) / 1024))
