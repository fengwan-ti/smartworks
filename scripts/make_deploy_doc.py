# -*- coding: utf-8 -*-
"""生成《部署与形态说明 v1.0》—— 生产部署说明（目标③要求之一）。"""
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
       r'\部署与形态说明-v1.0.docx')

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


def step(num, text, size=9.5):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.9)
    p.paragraph_format.first_line_indent = Cm(-0.9)
    p.paragraph_format.space_after = Pt(3)
    r1 = p.add_run('%s ' % num)
    r1.font.size = Pt(size)
    r1.font.bold = True
    r1.font.color.rgb = TEAL
    r2 = p.add_run(text)
    r2.font.size = Pt(size)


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
title('部署与形态说明', 15)
center('版本 v1.0　｜　2026-11-30　｜　回答两个问题：现在怎么跑、给公司怎么用')
para('')
center('重要前提：本文第 2~5 章的步骤未在真实服务器上执行过（我们没有服务器）。'
       '已在配置层面逐项核对，并写清每一步的验证点与回退方式。', 9.5)

# ============================================================ 1
h1('一、两种形态：现在这样 vs 给公司用')

table(['维度', '开发形态（当前交付）', '生产形态（给公司用）'],
      [['谁在用', '自己、同学、答辩评委', '厂里多个岗位，5×8 小时'],
       ['访问方式', '本机浏览器 localhost:5173', '内网 IP 或域名，多台电脑'],
       ['前端', 'Vite 开发服务器（实时编译）', 'npm run build 出静态文件，nginx 托管'],
       ['后端', 'Django runserver（单进程、带自动重载）', 'waitress / gunicorn（多进程）'],
       ['数据库', 'SQLite 单文件（随工程走）', 'PostgreSQL（独立服务、可并发）'],
       ['调试开关', 'DEBUG=True（报错页带堆栈）', 'DEBUG=False（对外不露堆栈）'],
       ['启动方式', '双击 scripts\\3-启动系统.bat', '注册为系统服务，开机自启'],
       ['备份', '手动拷 db.sqlite3', 'pg_dump 定时备份 + 异地保存'],
       ['HTTPS', '无', '建议加（内网也建议）']],
      widths=[2.4, 7.0, 6.6])

para('')
para('一句话：开发形态是「一台笔记本当服务器」，生产形态是「一台固定的机器当服务器，'
     '其他电脑都用浏览器访问」。前后端代码基本不用改，改的是运行方式和配置。', 9.5)

# ============================================================ 2
h1('二、生产部署步骤（8 步）')

para('目标环境假设：Windows Server 或 Windows 10/11 专业版一台，内网固定 IP。'
     'Linux 只需把「服务注册」换成 systemd，其余一致。')

h2('第 1 步：准备机器与目录')
step('1.', '建目录 C:\\SmartWorks，把 backend / frontend / scripts / data 拷进去。')
step('2.', '安装 Python 3.13（勾选 Add to PATH）与 Node.js 20 LTS。')
step('3.', '记录本机内网 IP（ipconfig），后面 ALLOWED_HOSTS 要用。')
para('')
para('验证点：命令行执行 python --version 与 node -v 都能出版本号。', 9.5, GREY)

h2('第 2 步：建虚拟环境并装依赖')
code(['cd C:\\SmartWorks',
      'python -m venv .venv',
      '.venv\\Scripts\\python -m pip install -U pip',
      '.venv\\Scripts\\pip install -r backend\\requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple',
      'cd frontend && npm install && cd ..'])
para('')
para('验证点：.venv\\Scripts\\python -c "import django,rest_framework,cv2,statsmodels" 不报错。', 9.5, GREY)

h2('第 3 步：装并初始化 PostgreSQL')
code(['-- 用 psql 执行',
      'CREATE DATABASE smartworks ENCODING \'UTF8\';',
      'CREATE USER sw WITH PASSWORD \'强密码放这里\';',
      'GRANT ALL PRIVILEGES ON DATABASE smartworks TO sw;'])
para('')
para('驱动也要装：pip install psycopg[binary]（写进 requirements 更稳）。', 9.5)

h2('第 4 步：改 .env（唯一的配置入口）')
table(['配置项', '开发值', '生产值', '说明'],
      [['DJANGO_DEBUG', 'True', 'False', 'False 时出错不返回堆栈'],
       ['DJANGO_SECRET_KEY', '随机串', '重新生成的长随机串', '泄露等于会话可被伪造'],
       ['DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1', '内网IP,域名', '不填会 400 Bad Request'],
       ['DB_ENGINE', 'sqlite', 'postgres', '—'],
       ['DB_NAME / DB_USER / DB_PASSWORD / DB_HOST / DB_PORT', '—',
        'smartworks / sw / 强密码 / 127.0.0.1 / 5432', '—'],
       ['CORS_ALLOWED_ORIGINS', 'http://localhost:5173', 'http://内网IP', '前后端同域可去掉']],
      widths=[5.0, 3.4, 4.4, 3.2], size=8.5)

para('')
para('验证点：manage.py check 无报错；manage.py migrate --plan 能列出待执行迁移。', 9.5, GREY)

h2('第 5 步：迁移与初始化数据')
code(['cd C:\\SmartWorks\\backend',
      '..\\.venv\\Scripts\\python manage.py migrate',
      '..\\.venv\\Scripts\\python manage.py init_core',
      '..\\.venv\\Scripts\\python manage.py init_demo',
      '..\\.venv\\Scripts\\python manage.py seed_roles',
      '..\\.venv\\Scripts\\python manage.py seed_process',
      '..\\.venv\\Scripts\\python manage.py seed_routes',
      '..\\.venv\\Scripts\\python manage.py seed_orders',
      '..\\.venv\\Scripts\\python manage.py import_road_network',
      '..\\.venv\\Scripts\\python manage.py seed_agvs',
      '..\\.venv\\Scripts\\python manage.py seed_stock',
      '..\\.venv\\Scripts\\python manage.py check_schema'])
para('')
para('也可以直接双击 scripts\\2-初始化数据库.bat，它按顺序跑完这一串。全部幂等，可重复执行。', 9.5)
para('验证点：check_schema 输出「68 个模型，0 条违规」。', 9.5, GREY)

h2('第 6 步：前端打包')
code(['cd C:\\SmartWorks\\frontend',
      'npm run build            # 产物在 frontend\\dist'])
para('')
para('验证点：dist\\index.html 存在；dist\\assets 下有 js/css 文件。', 9.5, GREY)

h2('第 7 步：后端以后台服务方式运行')
code(['# 方案 A：waitress（Windows 上最省事）',
      'pip install waitress',
      'waitress-serve --listen=0.0.0.0:8000 config.wsgi:application',
      '',
      '# 注册成服务（nssm 示例）',
      'nssm install SmartWorksBackend C:\\SmartWorks\\.venv\\Scripts\\waitress-serve.exe \\',
      '     --listen=0.0.0.0:8000 config.wsgi:application',
      'nssm set SmartWorksBackend AppDirectory C:\\SmartWorks\\backend',
      'nssm start SmartWorksBackend'])
para('')
para('为什么不用 runserver：它是单进程 + 自动重载，为开发设计，官方明确不建议用于生产；'
     '并发一高就排队，而且重载会在文件变化时重启。', 9.5)

h2('第 8 步：nginx 托管前端并反代接口')
code(['server {',
      '    listen 80;',
      '    server_name 内网IP;',
      '',
      '    root C:/SmartWorks/frontend/dist;',
      '    index index.html;',
      '',
      '    location / {',
      '        try_files $uri $uri/ /index.html;    # 用 history 路由时才需要',
      '    }',
      '',
      '    location /api/ {',
      '        proxy_pass http://127.0.0.1:8000;',
      '        proxy_set_header Host $host;',
      '        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;',
      '    }',
      '}'])
para('')
para('说明：当前前端用 hash 路由（地址带 #），try_files 那行其实可以不配；'
     '保留它不影响，将来切 history 路由就不用再改。', 9.5)

# ============================================================ 3
h1('三、部署后的验收清单（逐条打勾）')
table(['#', '检查项', '怎么验', '期望'],
      [['1', '后端在跑', '浏览器打开 http://内网IP:8000/api/v1/core/me/', '401 或 200，不是连接失败'],
       ['2', '前端在跑', '浏览器打开 http://内网IP/', '出现登录页'],
       ['3', '接口连通', '用 admin 登录', '进入工作台，KPI 有数字'],
       ['4', '数据完整', '工作台 KPI', '产品/工位/设备/路网节点都非 0'],
       ['5', '规范合规', 'manage.py check_schema', '68 模型 0 违规'],
       ['6', '测试全绿', 'scripts\\8-跑全部测试.bat', '279 passed（2 个环境相关失败可忽略）'],
       ['7', '权限生效', '用 c1 登录', '只看到工作台 + 质量管理'],
       ['8', '主干闭环', 'scripts\\walk_main_chain.py', '26/26 步通过'],
       ['9', '开机自启', '重启机器后不手动启动', '直接能访问'],
       ['10', '备份可用', 'pg_dump 后恢复到测试库', '数据一致']],
      widths=[0.9, 3.4, 6.0, 6.1], size=8.5)

# ============================================================ 4
h1('四、常见问题与回退')

h2('4.1 部署期常见问题')
table(['现象', '原因', '处理'],
      [['400 Bad Request / DisallowedHost', 'ALLOWED_HOSTS 没加内网 IP', '改 .env 加 IP，重启后端'],
       ['页面能开但接口 404', 'nginx 的 /api/ 反代没配或路径少一段',
        '确认 proxy_pass 指向后端根，且 location 是 /api/'],
       ['静态资源 404（页面白屏）', 'nginx root 指错目录', '确认指向 frontend/dist'],
       ['接口 500 且日志有 psycopg 报错', '没装驱动或连接串写错', 'pip install psycopg[binary]；核对 .env'],
       ['中文变乱码', '数据库编码不是 UTF8 或控制台 GBK',
        '建库时指定 ENCODING UTF8；脚本已做 GBK 兜底'],
       ['后端起来了但操作很慢', '还在用 runserver 单进程', '换 waitress/gunicorn 多进程'],
       ['时区差 8 小时', '服务器时区不是 Asia/Shanghai',
        'settings 已设 USE_TZ=True + TIME_ZONE，需重启生效']],
      widths=[4.2, 5.4, 6.4], size=8.5)

h2('4.2 回退方式')
para('部署出问题时按这个顺序回退，每一步都能独立验证：')
step('1.', '服务层：nssm stop / nssm start 重启后端，不改代码。')
step('2.', '配置层：把 .env 改回上一版（保留 .env.bak），重启。')
step('3.', '代码层：git reset --hard 上一个 tag；前端重新 npm run build。')
step('4.', '数据层：pg_restore 上一个备份（这是最后手段，会有数据丢失）。')
para('')
para('建议：上线前先打一个 git tag（如 v1.0-rc1），回退时只需切回这个 tag。', 9.5)

# ============================================================ 5
h1('五、成本与方案选择')

h2('5.1 三种部署方案对比')
table(['方案', '一次性成本', '年成本', '适合谁', '缺点'],
      [['自建服务器（内网一台机）', '3000~6000 元（普通商用机）', '电费 + 维护人力',
        '数据敏感、不想上云的中小厂', '要自己维护、断电断网即停'],
       ['云服务器 IaaS', '0（按量）', '约 2000~6000 元', '需要外网访问、多人远程',
        '要运维（安全组、备份、监控）'],
       ['PaaS（托管平台）', '0', '约 3000~10000 元', '只有后端、不介意平台限制',
        '本系统需要装 OpenCV/NumPy 等，平台常有限制']],
      widths=[3.6, 4.4, 3.0, 3.4, 4.6], size=8.5)

para('')
para('我们的判断：这个系统有完整的后端 + 数据库 + 需要装科学计算与视觉库，'
     '属于「需要一台能自由装环境的机器」，对应上面第一或第二档。'
     'PaaS 因为依赖限制不合适。', 9.5)

h2('5.2 上生产前必须补的三件事')
table(['#', '事项', '为什么必须有', '工时'],
      [['1', 'PostgreSQL + 定时备份', 'SQLite 写入会锁全库，多岗位同时用会卡；没有备份等于数据无保障', '1 天'],
       ['2', 'DEBUG=False + SECRET_KEY 更换', 'DEBUG=True 会把堆栈、SQL、配置暴露给任何访问者', '半小时'],
       ['3', '账号密码全部改掉', '文档里的 demo123/op123456 是演示口令，上线绝不能沿用', '1 小时']],
      widths=[0.9, 4.4, 7.6, 2.1], size=8.5)

para('')
para('还有一条不算技术但很关键：上线前要和车间确认「谁用哪个账号、'
     '哪些数据不许外传」，并把操作日志的保留期限定下来。', 9.5, ORANGE)

# ============================================================ 6
h1('六、形态演进建议')
table(['阶段', '形态', '要做什么', '收益'],
      [['现在（v1.0）', '单机网页版', '已完成', '可演示、可答辩、功能完整'],
       ['第一步', '内网网页版', '本文第 2 章的 8 步', '多个岗位同时用'],
       ['第二步', '内网 + 手机 H5', '前端加一套移动布局，扫码报工',
        '操作工不用跑到办公室；这是车间最痛的点'],
       ['第三步', '接入真实设备', 'PLC/传感器网关替代模拟器', '数据变真，监测与告警才有意义'],
       ['第四步', '与 ERP/MES 互通', 'integration 应用落地、接口对接', '避免重复录单']],
      widths=[3.2, 4.0, 5.4, 3.4], size=8.5)

para('')
para('顺序很关键：先让「人」用起来（内网 + 手机），再让「设备」连进来。'
     '反过来做会出现「数据很多但没人看」的系统。', 9.5)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print('已生成：%s' % OUT)
print('  大小：%.1f KB' % (os.path.getsize(OUT) / 1024))
