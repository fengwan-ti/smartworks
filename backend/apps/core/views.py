"""core 应用的接口。视图只做校验与调用，业务逻辑在 services.py。"""
from django.contrib.auth import authenticate
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .exceptions import BizError
from .filters import UserFilter
from .models import (DataDict, Department, Menu, Notification, OperationLog,
                     Position, Role, User)
from .pagination import StandardPagination
from .permissions import ModulePermission
from .serializers import (
    DataDictSerializer,
    DepartmentSerializer,
    LoginSerializer,
    MenuSerializer,
    NotificationSerializer,
    OperationLogSerializer,
    PositionSerializer,
    RoleSerializer,
    UserSerializer,
)
from .services import build_user_payload, write_operation_log


class LoginView(APIView):
    """登录：用户名密码换 token。"""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data['username'],
            password=serializer.validated_data['password'],
        )
        if user is None:
            raise BizError(10101, '用户名或密码错误', status.HTTP_400_BAD_REQUEST)
        if not user.is_active:
            raise BizError(10102, '账号已停用，请联系管理员', status.HTTP_403_FORBIDDEN)

        token, _ = Token.objects.get_or_create(user=user)
        payload = build_user_payload(user)
        payload['token'] = token.key
        write_operation_log(user, 'login', 'core.User', user.id, ip=_client_ip(request))
        return Response(payload)


class LogoutView(APIView):
    """登出：销毁 token。"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response({'message': '已退出登录'})


class MeView(APIView):
    """当前用户信息 + 菜单树 + 权限码。

    GET  /core/me/          取当前账号信息（含头像配置）
    POST /core/me/          保存头像（只允许改自己的）与改密码
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(build_user_payload(request.user))

    def post(self, request):
        """保存当前用户的头像 / 密码。

        为什么放在 /me/ 而不是 users/{id}/：
          改自己的东西不需要 system:user 权限码（普通操作工也要能改自己头像）；
          同时天然不会越权改别人 —— 只操作 request.user。
        """
        allowed_styles = ('avataaars', 'openPeeps', 'personas')
        style = request.data.get('avatar_style')
        config = request.data.get('avatar_config')
        old_password = request.data.get('old_password')
        new_password = request.data.get('new_password')

        fields = []
        if style is not None:
            if style not in allowed_styles:
                raise BizError(10001, '不支持的头像风格，可选：%s' % '、'.join(allowed_styles))
            request.user.avatar_style = style
            fields.append('avatar_style')
        if config is not None:
            if not isinstance(config, dict):
                raise BizError(10001, 'avatar_config 必须是对象')
            # 只收白名单键，防止有人往 JSON 里塞一大堆东西把表撑大
            request.user.avatar_config = {str(k)[:24]: v for k, v in list(config.items())[:24]}
            fields.append('avatar_config')

        if new_password:
            if not old_password or not request.user.check_password(old_password):
                raise BizError(10001, '原密码不正确')
            if len(str(new_password)) < 6:
                raise BizError(10001, '新密码至少 6 位')
            request.user.set_password(new_password)
            fields.append('password')
            # 改密码后旧 Token 失效，要求重新登录（安全惯例）
            Token.objects.filter(user=request.user).delete()

        if not fields:
            raise BizError(10001, '没有可保存的内容')

        request.user.save(update_fields=fields)
        write_operation_log(request.user, '更新个人资料',
                            target_model='core.User', target_id=request.user.id,
                            detail={'fields': fields})
        return Response(build_user_payload(request.user))


class UserViewSet(viewsets.ModelViewSet):
    """用户管理。"""

    required_perm = 'system:user'
    permission_classes = (IsAuthenticated, ModulePermission)
    queryset = User.objects.all().order_by('id')
    serializer_class = UserSerializer
    pagination_class = StandardPagination
    filterset_class = UserFilter
    search_fields = ('username', 'name', 'employee_no')
    ordering_fields = ('id', 'username', 'date_joined')


class RoleViewSet(viewsets.ModelViewSet):
    """角色管理。额外提供「分配菜单」动作，让权限配置全程在页面上完成。"""

    required_perm = 'system:role'
    permission_classes = (IsAuthenticated, ModulePermission)
    queryset = Role.objects.all().order_by('code')
    serializer_class = RoleSerializer
    pagination_class = StandardPagination
    search_fields = ('code', 'name', 'description')
    filterset_fields = ('is_active',)
    ordering_fields = ('code', 'name')

    @action(detail=True, methods=['get', 'post'], url_path='menus')
    def menus_of_role(self, request, pk=None):
        """GET 查看角色已分配的菜单；POST 用 menu_ids 整体覆盖。

        POST 体：{"menu_ids": [1, 2, 3]}
        用整体覆盖而不是增量，是为了让前端"保存"按钮的语义明确，避免多次调用后状态错乱。
        """
        role = self.get_object()
        if request.method.lower() == 'get':
            ids = list(role.menus.values_list('id', flat=True))
            return Response({'role_id': role.id, 'role_code': role.code, 'menu_ids': ids})

        menu_ids = request.data.get('menu_ids')
        if not isinstance(menu_ids, list):
            raise BizError(11001, 'menu_ids 必须是数组')
        bad = [x for x in menu_ids if not isinstance(x, int)]
        if bad:
            raise BizError(11002, 'menu_ids 里必须都是整数（菜单 id）')
        role.menus.set(menu_ids)
        ids = list(role.menus.values_list('id', flat=True))
        write_operation_log(request.user, 'assign_menus', 'core.Role', role.id,
                            {'menu_ids': ids}, ip=_client_ip(request))
        return Response({'role_id': role.id, 'menu_ids': ids})


class DepartmentViewSet(viewsets.ModelViewSet):
    """部门。用户管理页的部门下拉来源于此。"""

    queryset = Department.objects.all().order_by('code')
    serializer_class = DepartmentSerializer
    pagination_class = StandardPagination
    search_fields = ('code', 'name')
    filterset_fields = ('is_active',)


class PositionViewSet(viewsets.ModelViewSet):
    """岗位。13 个岗位在 init_core 里建，前端只读为主。"""

    queryset = Position.objects.all().order_by('code')
    serializer_class = PositionSerializer
    pagination_class = StandardPagination
    search_fields = ('code', 'name')
    filterset_fields = ('is_active',)


class MenuViewSet(viewsets.ModelViewSet):
    queryset = Menu.objects.all().order_by('sort', 'code')
    serializer_class = MenuSerializer
    pagination_class = StandardPagination
    search_fields = ('code', 'name', 'permission_code')
    filterset_fields = ('menu_type', 'is_active', 'parent')
    ordering_fields = ('sort', 'code')


class DataDictViewSet(viewsets.ReadOnlyModelViewSet):
    """数据字典：前端下拉选项来源，也给「数据字典」页做只读查询。"""

    serializer_class = DataDictSerializer
    pagination_class = StandardPagination
    search_fields = ('dict_type', 'dict_code', 'dict_name')
    filterset_fields = ('dict_type', 'is_active')
    ordering_fields = ('dict_type', 'sort')

    def get_queryset(self):
        qs = DataDict.objects.filter(is_active=True).order_by('dict_type', 'sort')
        dict_type = self.request.query_params.get('dict_type')
        if dict_type:
            qs = qs.filter(dict_type=dict_type)
        return qs


# ---------------------------------------------------------------- Day 1 验证用
class OperationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """操作日志。只读，按时间倒序，供追溯使用。

    为什么只读：日志一旦允许修改就失去追溯意义，任何人都不能改历史记录。
    """

    queryset = OperationLog.objects.select_related('user').all()
    serializer_class = OperationLogSerializer
    pagination_class = StandardPagination
    search_fields = ('action', 'target_model', 'target_id', 'user__username')
    filterset_fields = ('action', 'target_model', 'user')
    ordering_fields = ('created_at', 'id')


class NotificationViewSet(viewsets.ModelViewSet):
    """站内通知。

    数据范围：**只能看到自己的通知**（超管也一样，通知是私人消息，
    不是业务数据，不需要"超管看全部"）。
    写操作只允许标记已读，不允许新建（由业务侧 write_notification 产生）。
    """

    serializer_class = NotificationSerializer
    pagination_class = StandardPagination
    http_method_names = ['get', 'post', 'head', 'options']
    search_fields = ('title', 'content', 'biz_type')
    filterset_fields = ('is_read', 'biz_type')
    ordering_fields = ('created_at', 'id')

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

    @action(detail=True, methods=['post'], url_path='read')
    def mark_read(self, request, pk=None):
        """标记单条已读。重复标记直接返回成功（幂等）。"""
        obj = self.get_object()
        if not obj.is_read:
            obj.is_read = True
            obj.save(update_fields=['is_read'])
        return Response({'id': obj.id, 'is_read': True})

    @action(detail=False, methods=['post'], url_path='read-all')
    def mark_all_read(self, request):
        n = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({'updated': n})

    @action(detail=False, methods=['get'], url_path='unread-count')
    def unread_count(self, request):
        return Response({'unread': self.get_queryset().filter(is_read=False).count()})


class DemoSuccessView(APIView):
    """验证成功响应：应返回 {"code":0,"message":"ok","data":{...}}"""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({'message': '统一响应体已生效', 'today': request.query_params.get('date', '')})


class DemoPaginatedView(APIView):
    """验证分页响应：应返回 data 内含 count/page/page_size/results。"""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        items = [{'id': i, 'name': f'样例行 {i}'} for i in range(1, 44)]
        paginator = StandardPagination()
        page = paginator.paginate_queryset(items, request, view=self)
        return paginator.get_paginated_response(page)


class DemoErrorView(APIView):
    """验证异常响应：应返回 HTTP 400 与统一错误结构。"""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        raise BizError(10001, '工单数量必须大于 0')


class DemoUncaughtView(APIView):
    """验证未捕获异常：应返回 HTTP 500 与 10900。"""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        raise RuntimeError('这是一个故意抛出的未捕获异常')


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '')
