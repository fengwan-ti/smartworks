# -*- coding: utf-8 -*-
"""按岗位补角色与菜单授权。

为什么需要这个命令：
  菜单与权限码的框架早就有（用户→角色→菜单→权限码），但**角色只建了 3 个**，
  而且 INSPECTOR 一条菜单都没有、操作工用户根本没挂角色。
  后果：用 op_zhang 登录，侧边栏是**空的**——老师一登就以为系统坏了。

本命令定义 7 个核心岗位的可见范围（对应七项任务的岗位视角），可反复执行：
  计划员 / 操作工 / 质检员 / 仓管员 / 设备维护员 / 调度员 / 管理员
"""
import sys

from django.core.management.base import BaseCommand

from apps.core.models import Menu, Role, User

# 角色编码 -> (中文名, 允许的目录 code 或 'ALL', 说明)
ROLES = [
    ('ADMIN', '系统管理员', 'ALL', '全部菜单，等价于超管'),
    ('PLANNER', '计划员', ('md', 'process', 'order', 'planning'),
     '接单 → 工艺 → 排产 → 工单，对应任务 7 与排产'),
    ('OPERATOR', '操作工', ('production',),
     '只看到自己该做的工序与报工，对应加工执行'),
    ('INSPECTOR', '质检员', ('quality',),
     '检验单、缺陷、SPC、视觉检测，对应任务 4/5'),
    ('WAREHOUSE', '仓管员', ('inventory', 'md'),
     '收发货、库位、批次、盘点'),
    ('MAINTAINER', '设备维护员', ('equipment',),
     '设备台账、状态监测、告警、维修，对应任务 6'),
    ('SCHEDULER', '调度员', ('logistics',),
     '路网、AGV、搬运任务、调度方案，对应任务 1/2/3'),
]

# 演示账号的密码（seed_roles 会把这些账号的密码重置成固定值）
# 为什么必须显式重置：c1 是 C 的 init_demo_c 建的、worker1-3 是别的命令建的，
# 密码谁都不知道，导致「c1 / demo123 登录失败」。统一成一张表才可复现。
PASSWORDS = {
    'planner': 'planner123',
    'op_zhang': 'op123456', 'op_li': 'op123456', 'op_wang': 'op123456',
    'worker1': 'op123456', 'worker2': 'op123456', 'worker3': 'op123456',
    'c1': 'demo123',
    'wh1': 'demo123', 'mt1': 'demo123', 'sc1': 'demo123',
}

# 用户 -> 角色（把没挂角色的演示用户挂上，登录后才有东西看）
USER_ROLES = {
    'op_zhang': 'OPERATOR',
    'op_li': 'OPERATOR',
    'op_wang': 'OPERATOR',
    'worker1': 'OPERATOR',
    'worker2': 'OPERATOR',
    'worker3': 'OPERATOR',
    'c1': 'INSPECTOR',
    'planner': 'PLANNER',
    'wh1': 'WAREHOUSE',
    'mt1': 'MAINTAINER',
    'sc1': 'SCHEDULER',
}


class Command(BaseCommand):
    help = '按岗位补齐角色与菜单授权（幂等，可重复执行）'

    def handle(self, *args, **options):
        all_menus = list(Menu.objects.filter(is_active=True))
        dash = [m for m in all_menus if m.code == 'dashboard']
        dirs = {m.code: m for m in all_menus if m.menu_type == 'dir'}

        self.stdout.write(self.style.MIGRATE_HEADING('  补齐岗位角色'))
        self.stdout.write('')

        for code, name, scope, desc in ROLES:
            role, created = Role.objects.get_or_create(
                code=code, defaults={'name': name})

            if scope == 'ALL':
                wanted = all_menus
            else:
                wanted = list(dash)
                for dcode in scope:
                    d = dirs.get(dcode)
                    if d is None:
                        continue
                    wanted.append(d)
                    wanted.extend(d.children.filter(is_active=True))

            # 去重（dashboard 可能被重复加入）
            seen, uniq = set(), []
            for m in wanted:
                if m.id not in seen:
                    seen.add(m.id)
                    uniq.append(m)
            role.menus.set(uniq)

            flag = '新建' if created else '更新'
            scope_txt = '全部' if scope == 'ALL' else '/'.join(scope)
            self.stdout.write('  [%s] %-12s %-8s 菜单 %2d 条  范围: %s'
                              % (flag, code, name, len(uniq), scope_txt))

        # 仓管 / 设备维护 / 调度 三个岗位原来没有演示账号，
        # 建出来是为了答辩时能「切账号看不同岗位的菜单」。
        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING('  补齐岗位演示账号'))
        for username, role_code, display in (
                ('wh1', 'WAREHOUSE', '演示仓管员'),
                ('mt1', 'MAINTAINER', '演示设备维护员'),
                ('sc1', 'SCHEDULER', '演示调度员')):
            u, created = User.objects.get_or_create(
                username=username,
                defaults={'name': display, 'is_active': True})
            if created:
                u.set_password('demo123')
                u.save()
            self.stdout.write('  %-10s %s（密码 demo123）' % (username, display))

        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING('  给演示用户挂角色'))
        for username, role_code in USER_ROLES.items():
            user = User.objects.filter(username=username).first()
            if user is None:
                self.stdout.write('  [跳过] 用户 %s 不存在' % username)
                continue
            role = Role.objects.filter(code=role_code).first()
            if role is None:
                continue
            user.roles.set([role])
            pwd = PASSWORDS.get(username)
            if pwd:
                user.set_password(pwd)
                user.is_active = True
                user.save()
                self.stdout.write('  %-10s -> %-12s 密码重置为 %s'
                                  % (username, role_code, pwd))
            else:
                self.stdout.write('  %-10s -> %s' % (username, role_code))

        # 汇报每个角色最终能看到几个目录
        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING('  验证：各角色可见范围'))
        for code, name, scope, desc in ROLES:
            role = Role.objects.filter(code=code).first()
            menu_dirs = sorted({m.parent.name for m in role.menus.all()
                                if m.parent_id} |
                               {m.name for m in role.menus.filter(menu_type='dir')})
            users = list(role.users.values_list('username', flat=True))
            self.stdout.write('  %-12s 目录 %d 个  %s'
                              % (code, len(menu_dirs), '、'.join(menu_dirs) or '（空）'))
            self.stdout.write('               用户: %s'
                              % (', '.join(users) if users else '（无）'))
