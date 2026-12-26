"""设备管理模型（负责人 D）。

本文件按周次加表：
    W2  eq_equipment 设备台账、eq_equipment_capability 设备能力        [完成] 已入库
    W3  eq_sensor_reading 传感器读数                                    [完成] 已入库
    W4  eq_alarm 告警、eq_maintenance_order 维修工单、
        eq_inspection_plan / eq_inspection_record 点检                  [完成] 本次
    W7  eq_equipment_status_log 状态、eq_oee_record OEE

字段口径以 docs/er-v1.md 第 3.7 节为准（那份是 A 的 ER 图，已含 D 的字段清单）。
"""
from django.db import models
from simple_history.models import HistoricalRecords

from apps.equipment.constants import (
    AlarmLevel,
    AlarmSource,
    AlarmStatus,
    EquipmentRunStatus,
    EquipmentStatus,
    InspectionCycle,
    InspectionResult,
    MaintenanceStatus,
    MaintenanceType,
    PrecisionLevel,
    SensorChannel,
    SensorSource,
    StepType,
    StopReason,
)


class Equipment(models.Model):
    """设备台账。

    code 规则：EQ-<类型缩写>-<2 位序号>，例如 EQ-CNC-01、EQ-GRIND-01。
    """
    code = models.CharField(max_length=32, unique=True, verbose_name='设备编码')
    name = models.CharField(max_length=64, verbose_name='设备名称')
    model = models.CharField(max_length=64, blank=True, verbose_name='型号')
    manufacturer = models.CharField(max_length=64, blank=True, verbose_name='厂商')
    workshop = models.ForeignKey(
        'masterdata.Workshop', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='equipments', verbose_name='所属车间',
    )
    workstation = models.ForeignKey(
        'masterdata.Workstation', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='equipments', verbose_name='所属工位',
        help_text='工位上的 agv_load_point 就是这台设备的 AGV 装卸节点，派生转序搬运任务时用',
    )
    status = models.CharField(
        max_length=16, choices=EquipmentStatus.choices,
        default=EquipmentStatus.NORMAL, verbose_name='当前状态',
        help_text='当前值，由最近一条状态记录同步；前端只读，不许直接写',
    )
    install_date = models.DateField(null=True, blank=True, verbose_name='安装日期')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    oee_excluded = models.BooleanField(
        default=False, verbose_name='不计入 OEE',
        help_text='第一代 30 道工序基线里没用上的设备置 true（8# 去毛刺台），'
                  '否则 OEE 页面会把它算成"零产出设备"。W6 把去毛刺插进路线后改回 false',
    )
    tool_life_hours = models.DecimalField(
        max_digits=8, decimal_places=2, default=0,
        verbose_name='刀具额定寿命（小时）',
        help_text='0 表示不跟踪。到点自动开预防性换刀工单，'
                  '累计口径是「上次换刀以来的运行小时」，不是日历小时',
    )
    last_tool_change_at = models.DateTimeField(
        null=True, blank=True, verbose_name='上次换刀时间',
        help_text='换刀工单完工时自动回填；为空则从最早一条运行流水开始累计',
    )
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    history = HistoricalRecords()

    class Meta:
        db_table = 'eq_equipment'
        verbose_name = '设备'
        verbose_name_plural = verbose_name
        ordering = ['code']
        indexes = [
            models.Index(fields=['status', 'is_active'], name='ix_eq_status_active'),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'


class EquipmentCapability(models.Model):
    # 规范例外（A 补，2026-11-13）：能力是设备的下挂明细，
    # 天然没有业务编码与名称；唯一约束 (equipment, step_type) 已足够标识一条。
    schema_exempt = ('code', 'name')

    """设备能力：这台设备能干哪种工序、精度多少、每小时能干几件。

    [注意] 排产匹配**只读 step_type / precision_level / capacity_per_hour 三列**。
    params 仅供详情页展示，不许参与匹配 -- 否则以后加设备就要改排产代码，
    正好撞上创新点「元数据驱动、零改代码」。

    唯一约束 (equipment, step_type)：一台设备对同一种工序只保留一条能力记录。
    """
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='capabilities', verbose_name='设备',
    )
    step_type = models.CharField(
        max_length=32, choices=StepType.choices, verbose_name='工序类型',
    )
    precision_level = models.CharField(
        max_length=16, choices=PrecisionLevel.choices,
        default=PrecisionLevel.NORMAL, verbose_name='精度等级',
    )
    capacity_per_hour = models.DecimalField(
        max_digits=12, decimal_places=3, default=0, verbose_name='每小时产能（件/小时）',
    )
    setup_minutes = models.IntegerField(default=0, verbose_name='换型准备时间（分钟）')
    params = models.JSONField(
        default=dict, blank=True, verbose_name='动态参数',
        help_text='只做展示，不参与排产匹配',
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'eq_equipment_capability'
        verbose_name = '设备能力'
        verbose_name_plural = verbose_name
        ordering = ['equipment__code', 'step_type']
        constraints = [
            models.UniqueConstraint(
                fields=['equipment', 'step_type'],
                name='uk_capability_equipment_step',
            ),
        ]
        indexes = [
            models.Index(fields=['step_type', 'is_active'], name='ix_cap_step_active'),
        ]

    def __str__(self):
        return f'{self.equipment.code} 能做 {self.get_step_type_display()}'


class SensorReading(models.Model):
    """设备传感器读数（长表：一行 = 一台设备 x 一个通道 x 一个时刻）。

    为什么不照着 CSV 的宽表存（一行四个通道）：
        宽表要画「某台设备的振动曲线」，得先知道列名；要加第 5 个通道，得改表结构。
        长表加通道只是多几行数据，前端/算法都按 channel 过滤，代码不用动。
        代价是行数变成 4 倍（1.2 万行宽表 -> 4.8 万行长表），对数据库完全不算事。

    state 是**仿真时的真实标签**（normal / wearing / abnormal）。
        它不是预测结果。W7 的故障预测就是拿前一段读数去预测这个值，
        预测对了算准，所以这一列必须保留--没有它就没法算准确率。
        真实产线上没有这一列（没人提前知道答案），所以允许为空。

    unit 不出现在模型里：单位由 channel 决定（写在常量标签里），
        存一份在每行上是冗余，早晚会和常量不一致。
    """
    # 规范例外（A 于 2026-11-30 声明）：传感器读数是时序数据（4.9 万条），每行是一个采样点，没有业务编码
    schema_exempt = ('code', 'name', 'is_active')
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='sensor_readings', verbose_name='设备',
    )
    channel = models.CharField(
        max_length=16, choices=SensorChannel.choices, verbose_name='通道',
    )
    value = models.DecimalField(
        max_digits=12, decimal_places=4, verbose_name='读数',
    )
    recorded_at = models.DateTimeField(verbose_name='采集时间')
    state = models.CharField(
        max_length=16, choices=EquipmentStatus.choices, blank=True,
        verbose_name='真实状态标签',
        help_text='仿真数据的已知答案，W7 拿它算预测准确率；真实数据留空',
    )
    source = models.CharField(
        max_length=16, choices=SensorSource.choices,
        default=SensorSource.SIMULATED, verbose_name='数据来源',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='入库时间')

    class Meta:
        db_table = 'eq_sensor_reading'
        verbose_name = '传感器读数'
        verbose_name_plural = verbose_name
        ordering = ['-recorded_at']
        constraints = [
            # 同一台设备、同一通道、同一时刻只能有一条 -- 重复导入不会翻倍
            models.UniqueConstraint(
                fields=['equipment', 'channel', 'recorded_at'],
                name='uk_reading_point',
            ),
        ]
        # 唯一约束自带的索引就是 (equipment, channel, recorded_at)，
        # 正好是「按设备+通道取一段时序」的查询形状，不用另建索引。

    def __str__(self):
        return f'{self.equipment_id}/{self.channel}@{self.recorded_at}={self.value}'


# ══════════════════════════════════════════════════════════════════════════
# W4：告警 / 维修工单 / 点检
# ══════════════════════════════════════════════════════════════════════════

class Alarm(models.Model):
    """设备告警。**一条告警 = 一次「某个量越过了某条线」的事实**。

    为什么要存 metric_value 和 threshold 两个数，而不是只存一句话：
        三个月后有人问「为什么报这条」，只存「振动超标」是答不出来的；
        存了 4.62 和 4.50，就能看出它只超了 2.7%，属于边缘告警、可以先观察。
        这两列是告警的**证据**，不是展示字段。

    为什么规则名单独一列 rule：
        W7 会加模型识别（source=model），到时要能回答「哪条规则误报最多」。
        规则名进列，才能 group by；塞进 message 里就永远统计不出来。
    """
    # 规范例外（A 于 2026-11-30 声明）：告警用 code 标识、用 status 表达 open/closed，不设 is_active
    schema_exempt = ('name', 'is_active')
    code = models.CharField(max_length=32, unique=True, verbose_name='告警编号')
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='alarms', verbose_name='设备',
    )
    level = models.CharField(
        max_length=16, choices=AlarmLevel.choices,
        default=AlarmLevel.WARNING, verbose_name='等级',
    )
    status = models.CharField(
        max_length=16, choices=AlarmStatus.choices,
        default=AlarmStatus.OPEN, verbose_name='状态',
    )
    source = models.CharField(
        max_length=16, choices=AlarmSource.choices,
        default=AlarmSource.THRESHOLD, verbose_name='来源',
    )
    channel = models.CharField(
        max_length=16, choices=SensorChannel.choices, blank=True, verbose_name='触发通道',
        help_text='人工上报的告警没有通道，留空',
    )
    rule = models.CharField(
        max_length=64, blank=True, verbose_name='规则名',
        help_text='例如 vibration_over_limit / temperature_over_limit / manual_report',
    )
    metric_value = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True, verbose_name='触发值',
    )
    threshold = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True, verbose_name='阈值',
    )
    message = models.CharField(max_length=255, verbose_name='告警描述')
    occurred_at = models.DateTimeField(verbose_name='发生时间')
    acked_by = models.ForeignKey(
        'core.User', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='acked_alarms', verbose_name='确认人',
    )
    acked_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'eq_alarm'
        verbose_name = '设备告警'
        verbose_name_plural = verbose_name
        ordering = ['-occurred_at', '-id']
        indexes = [
            models.Index(fields=['status', 'level'], name='ix_alarm_status_level'),
            models.Index(fields=['equipment', '-occurred_at'], name='ix_alarm_eq_time'),
        ]

    def __str__(self):
        return f'{self.code} {self.equipment_id} {self.message}'


class MaintenanceOrder(models.Model):
    """维修工单。**告警是「发现了问题」，维修工单是「派人去解决」** -- 两张表，不合并。

    为什么不把告警状态直接当维修进度用：
        一条告警可能对应 0 张工单（误报，直接关掉），
        一张工单也可能不对应告警（计划保养）。硬塞进一张表，
        就会出现「没有异常却有待处理告警」这种自相矛盾的记录。

    downtime_minutes 是停机时长，MTTR 就是它的平均值。
        不拿开始/结束时间让报表自己减：中间等备件、等班次的时间不算维修时间，
        现场填的这个数才是真实的。
    """
    # 规范例外（A 于 2026-11-30 声明）：维修工单用 code 标识、用 status 表达状态
    schema_exempt = ('name', 'is_active')
    code = models.CharField(max_length=32, unique=True, verbose_name='工单编号')
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='maintenance_orders', verbose_name='设备',
    )
    alarm = models.ForeignKey(
        Alarm, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='maintenance_orders', verbose_name='来源告警',
    )
    order_type = models.CharField(
        max_length=16, choices=MaintenanceType.choices,
        default=MaintenanceType.CORRECTIVE, verbose_name='类型',
    )
    is_tool_change = models.BooleanField(
        default=False, verbose_name='是否换刀工单',
        help_text='刀具寿命到点自动开的那张。完工时会回填设备的 last_tool_change_at，'
                  '换刀周期从此重新计时',
    )
    status = models.CharField(
        max_length=16, choices=MaintenanceStatus.choices,
        default=MaintenanceStatus.CREATED, verbose_name='状态',
    )
    priority = models.PositiveSmallIntegerField(
        default=3, verbose_name='优先级', help_text='1 最高、5 最低',
    )
    fault_desc = models.TextField(blank=True, verbose_name='故障现象')
    cause = models.TextField(blank=True, verbose_name='原因分析')
    action = models.TextField(blank=True, verbose_name='处理措施')
    spare_parts = models.CharField(max_length=255, blank=True, verbose_name='更换备件')
    assignee = models.ForeignKey(
        'core.User', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='maintenance_orders', verbose_name='维修人',
    )
    planned_start = models.DateTimeField(null=True, blank=True, verbose_name='计划开始')
    planned_end = models.DateTimeField(null=True, blank=True, verbose_name='计划完成')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='实际开始')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='实际完成')
    downtime_minutes = models.PositiveIntegerField(default=0, verbose_name='停机分钟')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    history = HistoricalRecords()

    class Meta:
        db_table = 'eq_maintenance_order'
        verbose_name = '维修工单'
        verbose_name_plural = verbose_name
        ordering = ['priority', '-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(priority__gte=1) & models.Q(priority__lte=5),
                name='ck_mo_priority_range',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'priority'], name='ix_mo_status_priority'),
            models.Index(fields=['equipment', 'status'], name='ix_mo_eq_status'),
        ]

    def __str__(self):
        return f'{self.code} {self.equipment_id}'


class InspectionPlan(models.Model):
    """点检计划（「多久、查哪几项、标准是什么」）。标准写进 items，不写死在代码里。

    items 的形状（JSON 数组）：
        [{"item": "主轴振动", "method": "测振仪", "standard": "<= 4.5 mm/s"}, ...]
    为什么不建子表：点检项是**随设备型号变**的配置，只整组读写、
    从不按单项查询。建子表要多一张表、多一套 CRUD，换不来任何查询能力。

    next_due_at 是**算出来的到期时间**，不是手填：
        由 last_done_at + cycle 推，避免「改了周期忘了改到期日」这种脏数据。
    """
    code = models.CharField(max_length=32, unique=True, verbose_name='计划编号')
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='inspection_plans', verbose_name='设备',
    )
    name = models.CharField(max_length=64, verbose_name='计划名称')
    cycle = models.CharField(
        max_length=16, choices=InspectionCycle.choices,
        default=InspectionCycle.DAILY, verbose_name='周期',
    )
    items = models.JSONField(default=list, blank=True, verbose_name='点检项')
    last_done_at = models.DateTimeField(null=True, blank=True, verbose_name='上次点检')
    next_due_at = models.DateTimeField(null=True, blank=True, verbose_name='下次到期')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'eq_inspection_plan'
        verbose_name = '点检计划'
        verbose_name_plural = verbose_name
        ordering = ['equipment__code', 'code']
        indexes = [
            models.Index(fields=['is_active', 'next_due_at'], name='ix_ip_active_due'),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'


class InspectionRecord(models.Model):
    """点检记录。一条记录对应一次「按计划去看了」。

    结论 abnormal 时会自动生成一条 source=manual 的告警（见 services.record_inspection），
    这样「点检发现问题 -> 告警 -> 维修工单」是一条连续可追的链，
    而不是三张互不相干的表。
    """
    # 规范例外（A 于 2026-11-30 声明）：点检记录明细，挂在点检计划上
    schema_exempt = ('code', 'name', 'is_active', 'created_at')
    plan = models.ForeignKey(
        InspectionPlan, on_delete=models.CASCADE,
        related_name='records', verbose_name='点检计划',
    )
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='inspection_records', verbose_name='设备',
        help_text='冗余一列：计划可以停用/删除，但记录要能独立查',
    )
    inspector = models.ForeignKey(
        'core.User', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inspection_records', verbose_name='点检人',
    )
    checked_at = models.DateTimeField(verbose_name='点检时间')
    result = models.CharField(
        max_length=16, choices=InspectionResult.choices,
        default=InspectionResult.OK, verbose_name='结论',
    )
    items = models.JSONField(
        default=list, blank=True, verbose_name='逐项结果',
        help_text='[{"item": "主轴振动", "value": "4.1", "ok": true}, ...]',
    )
    alarm = models.ForeignKey(
        Alarm, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inspection_records', verbose_name='关联告警',
    )
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'eq_inspection_record'
        verbose_name = '点检记录'
        verbose_name_plural = verbose_name
        ordering = ['-checked_at']
        indexes = [
            models.Index(fields=['equipment', '-checked_at'], name='ix_ir_eq_time'),
        ]

    def __str__(self):
        return f'{self.plan_id}@{self.checked_at:%Y-%m-%d %H:%M}'


# ══════════════════════════════════════════════════════════════════════════
# W7：运行状态流水 / OEE
# ══════════════════════════════════════════════════════════════════════════

class EquipmentStatusLog(models.Model):
    """设备运行状态流水。**一行 = 一台设备在一段时间里处于同一种运行状态**。

    为什么存「区间」而不是「时刻」：
        OEE 的可用率是时间占比，必须知道每段持续多久。
        只存状态变化时刻，查一天的时间账要写窗口函数把相邻两行配对，
        口径一错（漏了当天最后一段）就整天才算错。
        这里直接把 ended_at 和 duration_minutes 写死，查起来是一次 group by。

    为什么允许多行同状态相邻：
        上午待料 10:00-10:30、下午又待料 15:00-15:20，是两次独立的损失事件，
        合并会把「几次」吃掉。要合计用 SUM，要归因用 GROUP BY stop_reason。

    开区间约束：一台设备同一时刻最多只能有一个未结束的状态（ended_at IS NULL）。
        没有这条约束，两次上报会叠在一起，时间账出现负数。
    """
    # 明细流水没有业务编码与中文名：(equipment, started_at) 已能唯一标识一段
    schema_exempt = ('code', 'name')

    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='status_logs', verbose_name='设备',
    )
    run_status = models.CharField(
        max_length=16, choices=EquipmentRunStatus.choices,
        verbose_name='运行状态',
        help_text='run 计入可用时间；setup/down/idle 是三类损失；off 不计入计划时间',
    )
    stop_reason = models.CharField(
        max_length=16, choices=StopReason.choices, blank=True,
        verbose_name='原因',
        help_text='run 时留空；其它状态填原因，OEE 低了靠这一列定位该修什么',
    )
    started_at = models.DateTimeField(verbose_name='开始时间')
    ended_at = models.DateTimeField(
        null=True, blank=True, verbose_name='结束时间',
        help_text='为空表示这一段还在进行中',
    )
    duration_minutes = models.IntegerField(
        default=0, verbose_name='持续分钟',
        help_text='结束时间写入时回填，未结束为 0',
    )
    source = models.CharField(
        max_length=16, default='manual', verbose_name='来源',
        help_text='manual 人工上报 / sensor 传感器推断 / system 系统自动（如告警停机）',
    )
    alarm = models.ForeignKey(
        Alarm, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='status_logs', verbose_name='关联告警',
        help_text='由 critical 告警触发的停机，指回那条告警；人工上报留空',
    )
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='是否有效')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'eq_equipment_status_log'
        verbose_name = '设备状态流水'
        verbose_name_plural = verbose_name
        ordering = ['-started_at']
        constraints = [
            models.UniqueConstraint(
                fields=['equipment'],
                condition=models.Q(ended_at__isnull=True),
                name='uk_statuslog_open_per_eq',
            ),
        ]
        indexes = [
            models.Index(fields=['equipment', '-started_at'], name='ix_slog_eq_time'),
            models.Index(fields=['run_status'], name='ix_slog_status'),
        ]

    def __str__(self):
        return f'{self.equipment_id}/{self.run_status}@{self.started_at:%m-%d %H:%M}'


class OeeRecord(models.Model):
    """设备 OEE 日记录。**一行 = 一台设备一天**的 OEE 结论。

    为什么要落库而不是每次现算：
        ① 历史可追溯——三个月后翻出来看的是当天算完的值，不是用今天的能力参数重算的；
        ② 能力表改了（换了新机床、改了工时定额）不该让去年 12 月的 OEE 跟着变，
           所以 ideal_capacity_per_hour 在这里存一份**快照**；
        ③ 看板要按月按车间聚合，现算等于每次扫全量流水。

    公式（全部用分钟，全程整数，避免浮点误差进小数第三位）：
        A 可用率 = run / plan
        P 性能   = 实际产出 / (run/60 × 理论产能)
        Q 良品率 = 良品 / 产出
        OEE      = A × P × Q
    其中 plan = run + setup + down + idle（off 不计入）。

    P 的上限：理论产出算出来比实际小，说明产能定额填低了，
        此时 P 会被算成 >1。这里**不截断**，截断会掩盖数据错误；
        看板对 P>1 的设备标黄，让它显形。
    """
    # 按「设备 × 日期」唯一，没有单独的业务编码
    schema_exempt = ('code', 'name')

    QTY_SOURCE_LABELS = {
        'MEASURED_BY_OPERATION': '实测（报工→工序设备）',
        'ALLOCATED_BY_STEP_TYPE': '近似（按工序类型分摊）',
        'MIXED_MEASURED_AND_ALLOCATED': '实测 + 近似（部分补摊）',
        'NO_REPORT': '无报工',
        'NO_OUTPUT': '无产出',
        'NO_CAPABILITY': '无能力配置',
        'MANUAL': '手工录入',
        'DEMO_SEED': '演示数据（种子）',
    }

    @property
    def qty_source_label(self):
        return self.QTY_SOURCE_LABELS.get(self.qty_source, self.qty_source or '—')

    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE,
        related_name='oee_records', verbose_name='设备',
    )
    stat_date = models.DateField(verbose_name='统计日期')
    planned_minutes = models.IntegerField(default=0, verbose_name='计划生产分钟')
    run_minutes = models.IntegerField(default=0, verbose_name='运行分钟')
    setup_minutes = models.IntegerField(default=0, verbose_name='换型分钟')
    down_minutes = models.IntegerField(default=0, verbose_name='故障停机分钟')
    idle_minutes = models.IntegerField(default=0, verbose_name='待机分钟')
    output_qty = models.DecimalField(
        max_digits=12, decimal_places=3, default=0, verbose_name='总产出',
    )
    good_qty = models.DecimalField(
        max_digits=12, decimal_places=3, default=0, verbose_name='良品数',
    )
    ideal_capacity_per_hour = models.DecimalField(
        max_digits=12, decimal_places=3, default=0,
        verbose_name='理论产能（件/小时）',
        help_text='计算当天从设备能力表取的快照；能力表后改不影响历史',
    )
    availability = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='可用率 A',
    )
    performance = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='性能 P',
    )
    quality = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='良品率 Q',
    )
    oee = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='OEE',
    )
    qty_source = models.CharField(
        max_length=32, blank=True, default='', verbose_name='产量来源',
        help_text='MEASURED_BY_OPERATION=报工→工序设备实测；'
                  'ALLOCATED_BY_STEP_TYPE=按工序类型近似分摊；'
                  'MIXED_MEASURED_AND_ALLOCATED=两者都有',
    )
    is_active = models.BooleanField(default=True, verbose_name='是否有效')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'eq_oee_record'
        verbose_name = 'OEE 记录'
        verbose_name_plural = verbose_name
        ordering = ['-stat_date', 'equipment__code']
        constraints = [
            models.UniqueConstraint(
                fields=['equipment', 'stat_date'],
                name='uk_oee_equipment_date',
            ),
        ]
        indexes = [
            models.Index(fields=['stat_date'], name='ix_oee_date'),
        ]

    def __str__(self):
        return f'{self.equipment_id}@{self.stat_date}=OEE {float(self.oee):.2%}'
