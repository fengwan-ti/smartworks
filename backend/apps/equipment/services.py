"""设备应用的业务逻辑。视图只做参数校验与调用，规则都在这里。

为什么要单独一层：
  · B 的排产要「按工序找能干活的设备」，这属于业务规则，不属于 HTTP 层
  · W7 的状态识别要改设备当前状态，也要复用这里的同步逻辑
  · W3 的传感器导入/模拟也放这里，管理命令与接口共用同一段，避免两条路两种行为
"""
import random
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.core.exceptions import BizError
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
    SensorChannel,
    SensorSource,
    StepType,
    StopReason,
)
from apps.equipment.models import (
    Alarm,
    Equipment,
    EquipmentCapability,
    EquipmentStatusLog,
    InspectionPlan,
    InspectionRecord,
    MaintenanceOrder,
    OeeRecord,
)


def get_equipment(equipment_id):
    """取设备，不存在报 10101（A 的公共码）。"""
    equipment = Equipment.objects.filter(pk=equipment_id).first()
    if equipment is None:
        raise BizError(10101, '设备不存在')
    return equipment


def generate_equipment_code(type_abbr='GEN'):
    """生成下一个设备编码：EQ-CNC-01 -> EQ-CNC-02。

    只在页面「新增设备」时给个建议值，用户可以改。不参与唯一性校验（由数据库兜底）。
    """
    prefix = f'EQ-{type_abbr.upper()}-'
    exists = (
        Equipment.objects.filter(code__startswith=prefix)
        .values_list('code', flat=True)
    )
    used = []
    for code in exists:
        tail = code[len(prefix):]
        if tail.isdigit():
            used.append(int(tail))
    next_no = (max(used) + 1) if used else 1
    return f'{prefix}{next_no:02d}'


def validate_step_type(step_type):
    """工序类型必须是 11 个值之一，否则报 14203。"""
    if step_type not in StepType.values:
        raise BizError(
            14203,
            f'工序类型不在数据字典内：{step_type}。'
            f'允许的值：{" / ".join(StepType.values)}',
        )


def match_capabilities(step_type, min_capacity=None, precision_level=None,
                       only_available=False):
    """**B 的排产入口**：按工序类型找能干活的设备。

    参数
      step_type        必填，11 个工序类型之一
      min_capacity     可选，最低产能（件/小时）
      precision_level  可选，'high' / 'medium' / 'normal'，按「至少达到该精度」筛选
      only_available   是否排除当前状态为 abnormal 的设备

    返回 EquipmentCapability 查询集（含 equipment、workstation 预取），
    按产能从高到低排序 -- 产能高的排前面，排产贪心时先挑它。

    [注意] 只比 step_type / capacity_per_hour / precision_level 三列，**不读 params**。
    """
    validate_step_type(step_type)

    qs = (
        EquipmentCapability.objects
        .filter(is_active=True, equipment__is_active=True, step_type=step_type)
        .select_related('equipment', 'equipment__workstation')
        .order_by('-capacity_per_hour', 'equipment__code')
    )

    if min_capacity is not None:
        qs = qs.filter(capacity_per_hour__gte=Decimal(str(min_capacity)))

    if precision_level:
        # 精度是等级不是数值，只能列出可接受的等级
        allowed = {
            'high': ['high'],
            'medium': ['high', 'medium'],
            'normal': ['high', 'medium', 'normal'],
        }.get(precision_level)
        if allowed is None:
            raise BizError(10001, f'精度等级不合法：{precision_level}')
        qs = qs.filter(precision_level__in=allowed)

    if only_available:
        qs = qs.exclude(equipment__status=EquipmentStatus.ABNORMAL)

    return qs


def available_equipments(step_type=None, exclude_status=(EquipmentStatus.ABNORMAL,)):
    """可用设备清单（给 C 的派工用：I-11「设备可用状态与当前负荷」）。

    step_type 为空时返回全部可用设备。
    """
    qs = Equipment.objects.filter(is_active=True)
    if exclude_status:
        qs = qs.exclude(status__in=exclude_status)
    if step_type:
        validate_step_type(step_type)
        qs = qs.filter(capabilities__step_type=step_type,
                       capabilities__is_active=True).distinct()
    return qs.select_related('workshop', 'workstation').order_by('code')


@transaction.atomic
def upsert_capability(equipment, step_type, **fields):
    """新增或更新一条设备能力。

    同设备同工序只允许一条（数据库有唯一约束），这里先查再改，
    避免前端重复提交时抛 500。

    返回 (capability, created)：created=True 表示新建，视图据此返回 201 或 200。
    """
    validate_step_type(step_type)
    capability = EquipmentCapability.objects.filter(
        equipment=equipment, step_type=step_type,
    ).first()

    if capability is None:
        return EquipmentCapability.objects.create(
            equipment=equipment, step_type=step_type, **fields,
        ), True

    for key, value in fields.items():
        setattr(capability, key, value)
    capability.save()
    return capability, False


def search_equipments(keyword=None, workshop_id=None, status=None, is_active=True):
    """台账列表的通用筛选（页面搜索框用）。"""
    qs = Equipment.objects.all()
    if keyword:
        qs = qs.filter(Q(code__icontains=keyword) | Q(name__icontains=keyword))
    if workshop_id:
        qs = qs.filter(workshop_id=workshop_id)
    if status:
        qs = qs.filter(status=status)
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    return qs.prefetch_related('capabilities').select_related('workshop', 'workstation')


def capability_matrix():
    """设备 x 工序 的能力矩阵，给前端画「哪台设备能干哪些工序」热力图用。

    返回 {'step_types': [...11 个...], 'rows': [{'equipment': ..., 'cells': {...}}]}
    """
    caps = (
        EquipmentCapability.objects
        .filter(is_active=True)
        .select_related('equipment')
        .order_by('equipment__code', 'step_type')
    )
    rows = {}
    for cap in caps:
        row = rows.setdefault(cap.equipment.code, {
            'equipment_id': cap.equipment_id,
            'equipment_code': cap.equipment.code,
            'equipment_name': cap.equipment.name,
            'cells': {},
        })
        row['cells'][cap.step_type] = {
            'capability_id': cap.id,
            'capacity_per_hour': float(cap.capacity_per_hour),
            'precision_level': cap.precision_level,
            'setup_minutes': cap.setup_minutes,
        }
    return {
        'step_types': [
            {'value': value, 'label': label} for value, label in StepType.choices
        ],
        'rows': list(rows.values()),
    }


# ══════════════════════════════════════════════════════════════════════════
# W3：传感器读数（导入、查询、模拟）
# ══════════════════════════════════════════════════════════════════════════

# CSV 的宽表列名 -> 我们的长表通道。改这里一处，导入逻辑不用动。
SENSOR_COLUMNS = {
    SensorChannel.VIBRATION.value: 'vibration',
    SensorChannel.TEMPERATURE.value: 'temperature',
    SensorChannel.CURRENT.value: 'current',
    SensorChannel.SPEED.value: 'speed',
}

# 四个通道的"正常"基准值，只在没有任何历史读数时用来起个头。
# 数值取自 data/equipment_sensor.csv 的正常段中位数。
SENSOR_BASELINE = {
    SensorChannel.VIBRATION.value: 1.25,
    SensorChannel.TEMPERATURE.value: 42.0,
    SensorChannel.CURRENT.value: 8.5,
    SensorChannel.SPEED.value: 1450.0,
}

# 模拟时每个通道的正常波动幅度（+/-）
SENSOR_NOISE = {
    SensorChannel.VIBRATION.value: 0.05,
    SensorChannel.TEMPERATURE.value: 0.8,
    SensorChannel.CURRENT.value: 0.4,
    SensorChannel.SPEED.value: 3.0,
}


def import_sensor_rows(rows, source=SensorSource.IMPORTED):
    """把宽表行（一行四通道）展开成长表并批量入库。

    入参 rows：形如 [{'equipment_code','ts','vibration','temperature','current','speed','state'}, ...]
    返回统计：读了几行、写了几个点、跳过哪些设备、哪些行格式不对。

    为什么用 ignore_conflicts：
        唯一约束是（设备, 通道, 时间），重复导入同一份 CSV 时数据库直接跳过，
        不用先查一遍再逐条比 -- 4.8 万个点那样查会很慢。
        代价是返回值里分不出"新增"和"已存在"，所以用前后计数差来算。
    """
    from apps.equipment.models import SensorReading

    code_to_equipment = {
        e.code: e for e in Equipment.objects.all()
    }

    before = SensorReading.objects.count()
    buffer = []
    stats = {'read_rows': 0, 'bad_rows': 0, 'unknown_equipment': set(), 'points': 0}

    for row in rows:
        stats['read_rows'] += 1
        code = (row.get('equipment_code') or '').strip()
        equipment = code_to_equipment.get(code)
        if equipment is None:
            stats['unknown_equipment'].add(code)
            continue
        timestamp = _parse_ts(row.get('ts'))
        if timestamp is None:
            stats['bad_rows'] += 1
            continue
        state = (row.get('state') or '').strip()

        for channel, column in SENSOR_COLUMNS.items():
            raw = row.get(column)
            if raw in (None, ''):
                continue
            try:
                value = Decimal(str(raw))
            except (TypeError, ValueError):
                stats['bad_rows'] += 1
                continue
            buffer.append(SensorReading(
                equipment=equipment, channel=channel, value=value,
                recorded_at=timestamp, state=state, source=source,
            ))

        if len(buffer) >= 5000:
            SensorReading.objects.bulk_create(buffer, batch_size=1000,
                                              ignore_conflicts=True)
            buffer = []

    if buffer:
        SensorReading.objects.bulk_create(buffer, batch_size=1000, ignore_conflicts=True)

    after = SensorReading.objects.count()
    stats['points'] = after - before
    stats['unknown_equipment'] = sorted(x for x in stats['unknown_equipment'] if x)
    return stats


def _parse_ts(raw):
    """解析 CSV 的时间。兼容 '2026-03-02T00:00:00' 与 '2026-03-02 00:00:00'。"""
    if not raw:
        return None
    text = str(raw).strip().replace('Z', '+00:00')
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def import_sensor_csv(path, source=SensorSource.IMPORTED):
    """读 CSV 文件并入库。表头带 BOM 也能读（Excel 存的 CSV 常带）。"""
    import csv

    with open(path, 'r', encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    return import_sensor_rows(rows, source=source)


def latest_readings(equipment_code=None, channels=None):
    """每台设备 x 每个通道的**最新一条**读数（监测页的"当前值"用）。

    为什么不写成一条 SQL：SQLite 不支持 DISTINCT ON，而那些写法在 MySQL 上也不通用。
    这里逐对查一次，走的是（设备, 通道, 时间）唯一索引，8 台 x 4 通道 = 32 次索引查询，
    实测个位数毫秒。可读性和可移植性都比一段绕来绕去的 SQL 值。
    """
    from apps.equipment.models import SensorReading

    equipment_qs = Equipment.objects.filter(is_active=True).order_by('code')
    if equipment_code:
        equipment_qs = equipment_qs.filter(code=equipment_code)
    channel_list = list(channels) if channels else list(SensorChannel.values)

    results = []
    for equipment in equipment_qs:
        row = {'equipment_code': equipment.code, 'equipment_name': equipment.name,
               'status': equipment.status, 'channels': {}}
        for channel in channel_list:
            reading = (
                SensorReading.objects
                .filter(equipment=equipment, channel=channel)
                .only('value', 'recorded_at', 'state')
                .order_by('-recorded_at')
                .first()
            )
            if reading is None:
                row['channels'][channel] = None
                continue
            row['channels'][channel] = {
                'value': float(reading.value),
                'recorded_at': reading.recorded_at.strftime('%Y-%m-%dT%H:%M:%S'),
                'state': reading.state,
            }
        results.append(row)
    return results


def sensor_series(equipment_code, channel, start=None, end=None, limit=500):
    """取一段时序，给监测页画曲线（W4 直接用）。

    默认返回**最近** limit 个点，并且按时间正序输出 --
    前端画图要的是从左到右的时间，倒序传过去它会画反。
    """
    from apps.equipment.models import SensorReading

    if channel not in SensorChannel.values:
        raise BizError(14301, f'通道只能是：{SensorChannel.values}')

    qs = SensorReading.objects.filter(
        equipment__code=equipment_code, channel=channel,
    )
    if start:
        qs = qs.filter(recorded_at__gte=start)
    if end:
        qs = qs.filter(recorded_at__lte=end)
    points = list(qs.order_by('-recorded_at')[:int(limit)])
    points.reverse()
    return {
        'equipment_code': equipment_code,
        'channel': channel,
        'channel_label': SensorChannel(channel).label,
        'count': len(points),
        'points': [
            {'t': p.recorded_at.strftime('%Y-%m-%dT%H:%M:%S'), 'v': float(p.value)}
            for p in points
        ],
    }


def simulate_readings(minutes=10, step_minutes=5, equipment_codes=None,
                      state=None, base_time=None, faults=None, reset_baseline=False):
    """往库里追加一段模拟读数（"现在这一刻传感器在报数"）。

    从每台设备**最后一条读数的时间**往后接着写，而不是从当前时钟写：
        否则导入的历史数据（2026-03）和模拟数据（今天）之间会空出几个月，
        曲线上是一个断崖，看起来像数据丢了。

    base_time 显式给定时以它为准 —— 演示要用 `--from-now` 让告警落在"今天"，
        否则告警的时间会继承 3 月那批历史读数，页面上像穿越。

    faults: {(设备编号, 通道): 目标值}，把指定通道的读数**直接压到某个值**。
        为什么需要它：`state='abnormal'` 只改 `state` 标签，数值仍是 baseline±噪声，
        根本不会越过阈值 —— 想演示"真的报警"，必须真造一条超限读数。

    reset_baseline=True 时从 `SENSOR_BASELINE` 起算，而不是接着上一条读数漂移。
        导入的历史数据里有已经超限的点（3 月那批），不重置基线的话，
        "现在"生成的数据会一直挂在超限值附近，一扫描就是一片告警 + 一堆工单。
        演示要的是"干净起点 + 我指定的那几条告警"。
    """
    from apps.equipment.models import SensorReading

    faults = faults or {}
    equipment_qs = Equipment.objects.filter(is_active=True).order_by('code')
    if equipment_codes:
        equipment_qs = equipment_qs.filter(code__in=equipment_codes)

    rows = []
    hit_faults = set()
    for equipment in equipment_qs:
        last = (
            SensorReading.objects
            .filter(equipment=equipment)
            .order_by('-recorded_at')
            .values_list('recorded_at', flat=True)
            .first()
        )
        cursor = base_time or last or timezone.now()
        for channel in SensorChannel.values:
            previous = (
                SensorReading.objects
                .filter(equipment=equipment, channel=channel)
                .order_by('-recorded_at')
                .first()
            )
            value = float(previous.value) if previous else SENSOR_BASELINE[channel]
            if reset_baseline:
                value = SENSOR_BASELINE[channel]
            forced = faults.get((equipment.code, channel))
            if forced is not None:
                hit_faults.add((equipment.code, channel))
            steps = max(1, int(minutes) // max(1, int(step_minutes)))
            for index in range(steps):
                cursor_channel = cursor + timedelta(minutes=step_minutes * (index + 1))
                if forced is not None:
                    value = float(forced)
                else:
                    value = max(0.0, value + random.uniform(
                        -SENSOR_NOISE[channel], SENSOR_NOISE[channel],
                    ))
                rows.append(SensorReading(
                    equipment=equipment, channel=channel,
                    value=Decimal(f'{value:.4f}'),
                    recorded_at=cursor_channel,
                    state=state or EquipmentStatus.NORMAL,
                    source=SensorSource.SIMULATED,
                ))

    SensorReading.objects.bulk_create(rows, batch_size=1000, ignore_conflicts=True)
    return {
        'equipment_count': equipment_qs.count(),
        'channels': len(SensorChannel.values),
        'points': len(rows),
        'minutes': minutes,
        'step_minutes': step_minutes,
        'faults_applied': len(hit_faults),
        'faults_ignored': sorted(
            f'{code}:{channel}' for code, channel in set(faults) - hit_faults
        ),
    }


def sensor_state_distribution(equipment_code=None):
    """各状态的点数分布。W7 做故障预测前先看这个，确认数据到底偏不偏。"""
    from apps.equipment.models import SensorReading

    qs = SensorReading.objects.all()
    if equipment_code:
        qs = qs.filter(equipment__code=equipment_code)
    rows = (
        qs.exclude(state='')
        .values('state')
        .annotate(n=Count('id'))
        .order_by('state')
    )
    total = sum(row['n'] for row in rows) or 1
    return [
        {'state': row['state'], 'count': row['n'],
         'ratio': round(row['n'] / total, 3)}
        for row in rows
    ]


# ══════════════════════════════════════════════════════════════════════════
# W4：告警（阈值规则）、维修工单、点检
# ══════════════════════════════════════════════════════════════════════════

# 告警阈值表。**故意用绝对阈值，不用 3σ 之类的统计阈值。**
#
#   理由：答辩时"为什么这条线是 4.5 而不是 4.3"必须答得出来。绝对阈值能落到
#   设备手册/工艺文件上（振动烈度 ISO 10816 的 B/C 区边界就落在这个量级），
#   统计阈值只能说"因为它偏离了自己的均值"--碰上刚换刀的设备就会误报。
#   W7 的模型识别是另一条来源（source=model），两条并存、互不覆盖。
#
# 结构：通道 -> [(阈值, 等级, 规则名), ...]，按阈值从低到高，取**命中的最高档**。
ALARM_RULES = {
    SensorChannel.VIBRATION.value: [
        (1.80, AlarmLevel.WARNING, 'vibration_over_limit'),
        (2.40, AlarmLevel.CRITICAL, 'vibration_over_limit'),
    ],
    SensorChannel.TEMPERATURE.value: [
        (55.0, AlarmLevel.WARNING, 'temperature_over_limit'),
        (65.0, AlarmLevel.CRITICAL, 'temperature_over_limit'),
    ],
    SensorChannel.CURRENT.value: [
        (11.0, AlarmLevel.WARNING, 'current_over_limit'),
        (13.0, AlarmLevel.CRITICAL, 'current_over_limit'),
    ],
    SensorChannel.SPEED.value: [
        (1600.0, AlarmLevel.WARNING, 'speed_over_limit'),
        (1750.0, AlarmLevel.CRITICAL, 'speed_over_limit'),
    ],
}

CHANNEL_UNITS = {
    SensorChannel.VIBRATION.value: 'mm/s',
    SensorChannel.TEMPERATURE.value: '℃',
    SensorChannel.CURRENT.value: 'A',
    SensorChannel.SPEED.value: 'rpm',
}


def next_alarm_code():
    """告警编号 AL-20261114-0001（按天流水，和搬运任务一个规则）。"""
    today = timezone.localdate()
    head = f'AL-{today:%Y%m%d}-'
    last = (
        Alarm.objects.filter(code__startswith=head)
        .order_by('-code').values_list('code', flat=True).first()
    )
    seq = int(last.rsplit('-', 1)[1]) + 1 if last else 1
    return f'{head}{seq:04d}'


def create_alarm(equipment, *, level, message, source=AlarmSource.THRESHOLD,
                 channel='', rule='', metric_value=None, threshold=None,
                 occurred_at=None, dedupe_minutes=60, remark=''):
    """建一条告警，**同一设备同一规则在 dedupe_minutes 内不重复建**。

    为什么必须去重：扫描是按「最新一条读数」做的，如果每分钟扫一次，
    同一段超标数据会生成几百条一模一样的告警，页面一打开全是噪音，
    现场就会养成"告警不用看"的习惯--这比没有告警更糟。

    返回 (alarm, created)。created=False 说明被去重挡住，拿到的是已有那条。
    """
    occurred_at = occurred_at or timezone.now()

    if rule:
        window_start = occurred_at - timedelta(minutes=dedupe_minutes)
        existing = (
            Alarm.objects
            .filter(equipment=equipment, rule=rule, channel=channel,
                    status__in=[AlarmStatus.OPEN, AlarmStatus.ACKED],
                    occurred_at__gte=window_start)
            .order_by('-occurred_at')
            .first()
        )
        if existing is not None:
            return existing, False

    alarm = Alarm.objects.create(
        code=next_alarm_code(),
        equipment=equipment,
        level=level,
        source=source,
        channel=channel,
        rule=rule,
        metric_value=Decimal(str(metric_value)) if metric_value is not None else None,
        threshold=Decimal(str(threshold)) if threshold is not None else None,
        message=message[:255],
        occurred_at=occurred_at,
        remark=remark or '',
    )
    return alarm, True


def evaluate_channel(equipment, channel, value):
    """判一个读数该不该报警。返回 (level, rule, threshold) 或 None。

    取**命中的最高档**：温度 66℃ 同时超过 55 和 65 两条线，
    应该报 critical，而不是先报 warning 再报 critical 两条。
    """
    hit = None
    for limit, level, rule in ALARM_RULES.get(channel, []):
        if float(value) >= limit:
            hit = (level, rule, limit)
    return hit


@transaction.atomic
def scan_sensor_alarms(equipment_code=None, dedupe_minutes=60,
                       auto_ticket_for_critical=True):
    """扫一遍每台设备每个通道的**最新读数**，越线就建告警。

    为什么只看最新一条：历史读数是"已经发生过的事"，把它们全部扫一遍
    会在第一次运行时生成几千条告警。补历史告警是数据回放的事，不是监测的事。

    返回统计 + 明细，前端可以直接弹一个"本次触发 N 条"。
    """
    from apps.equipment.models import SensorReading

    equipment_qs = Equipment.objects.filter(is_active=True)
    if equipment_code:
        equipment_qs = equipment_qs.filter(code=equipment_code)

    triggered, skipped = [], []
    for equipment in equipment_qs:
        for channel in SensorChannel.values:
            reading = (
                SensorReading.objects
                .filter(equipment=equipment, channel=channel)
                .order_by('-recorded_at')
                .first()
            )
            if reading is None:
                continue
            hit = evaluate_channel(equipment, channel, reading.value)
            if hit is None:
                continue

            level, rule, limit = hit
            unit = CHANNEL_UNITS.get(channel, '')
            message = (
                f'{equipment.name} {SensorChannel(channel).label} 实测 '
                f'{float(reading.value):.2f}{unit}，超阈值 {limit}{unit}'
            )
            alarm, created = create_alarm(
                equipment, level=level, message=message, channel=channel,
                rule=rule, metric_value=reading.value, threshold=limit,
                occurred_at=reading.recorded_at, dedupe_minutes=dedupe_minutes,
            )
            row = {
                'code': alarm.code,
                'equipment_code': equipment.code,
                'channel': channel,
                'level': alarm.level,
                'value': float(reading.value),
                'threshold': limit,
            }
            if created:
                triggered.append(row)
                # 严重告警顺手开维修工单：现场不会有人盯着两个页面等
                if level == AlarmLevel.CRITICAL and auto_ticket_for_critical:
                    order, order_created = create_maintenance_order(
                        equipment, alarm=alarm,
                        order_type=MaintenanceType.CORRECTIVE,
                        priority=1,
                        fault_desc=message,
                    )
                    row['maintenance_code'] = order.code if order_created else None
            else:
                skipped.append(row)

    return {
        'scanned_equipments': equipment_qs.count(),
        'triggered': triggered,
        'triggered_count': len(triggered),
        'deduped_count': len(skipped),
    }


def ack_alarm(alarm, user=None):
    """确认告警：open -> acked。已关闭的不能再确认（否则关闭时间会早于确认时间）。"""
    if alarm.status == AlarmStatus.CLOSED:
        raise BizError(14504, f'告警 {alarm.code} 已关闭，不能再确认')
    if alarm.status == AlarmStatus.ACKED:
        return alarm
    alarm.status = AlarmStatus.ACKED
    alarm.acked_by = user
    alarm.acked_at = timezone.now()
    alarm.save(update_fields=['status', 'acked_by', 'acked_at'])
    return alarm


def close_alarm(alarm, remark='', user=None):
    """关闭告警。取消确认也可以直接关（误报），所以不强制先 ack。"""
    if alarm.status == AlarmStatus.CLOSED:
        return alarm
    alarm.status = AlarmStatus.CLOSED
    alarm.closed_at = timezone.now()
    if remark:
        alarm.remark = f'{alarm.remark}｜关闭：{remark}'.strip('｜')[:255]
    alarm.save(update_fields=['status', 'closed_at', 'remark'])
    return alarm


def next_maintenance_code():
    today = timezone.localdate()
    head = f'MO-{today:%Y%m%d}-'
    last = (
        MaintenanceOrder.objects.filter(code__startswith=head)
        .order_by('-code').values_list('code', flat=True).first()
    )
    seq = int(last.rsplit('-', 1)[1]) + 1 if last else 1
    return f'{head}{seq:04d}'


@transaction.atomic
def create_maintenance_order(equipment, *, alarm=None,
                             order_type=MaintenanceType.CORRECTIVE, priority=3,
                             fault_desc='', assignee=None, planned_start=None,
                             planned_end=None, remark='', is_tool_change=False):
    """开维修工单。**同一告警只开一张**（先查后建，和搬运任务同一套幂等思路）。"""
    if alarm is not None:
        existing = alarm.maintenance_orders.exclude(
            status=MaintenanceStatus.CANCELLED,
        ).first()
        if existing is not None:
            return existing, False

    order = MaintenanceOrder.objects.create(
        code=next_maintenance_code(),
        equipment=equipment,
        alarm=alarm,
        order_type=order_type,
        priority=int(priority),
        fault_desc=fault_desc or (alarm.message if alarm else ''),
        assignee=assignee,
        planned_start=planned_start,
        planned_end=planned_end,
        remark=remark or '',
        is_tool_change=bool(is_tool_change),
    )
    return order, True


def _assert_maintenance_transition(order, to_status):
    allowed = {
        MaintenanceStatus.CREATED: {MaintenanceStatus.ASSIGNED,
                                    MaintenanceStatus.CANCELLED},
        MaintenanceStatus.ASSIGNED: {MaintenanceStatus.REPAIRING,
                                     MaintenanceStatus.CANCELLED},
        MaintenanceStatus.REPAIRING: {MaintenanceStatus.DONE,
                                      MaintenanceStatus.CANCELLED},
        MaintenanceStatus.DONE: set(),
        MaintenanceStatus.CANCELLED: set(),
    }
    if to_status not in allowed[order.status]:
        raise BizError(
            14504,
            f'工单 {order.code} 不能从「{order.get_status_display()}」'
            f'变到「{MaintenanceStatus(to_status).label}」',
        )


@transaction.atomic
def assign_maintenance(order, user=None):
    """指派维修人：created -> assigned。"""
    _assert_maintenance_transition(order, MaintenanceStatus.ASSIGNED)
    order.status = MaintenanceStatus.ASSIGNED
    if user is not None:
        order.assignee = user
    order.save(update_fields=['status', 'assignee', 'updated_at'])
    return order


@transaction.atomic
def start_maintenance(order):
    """开工：assigned -> repairing，设备状态同步成 abnormal。

    为什么要同步设备状态：维修中这台设备不能被排产选中，
    状态放在两处不一致（工单在修、设备显示正常）会让排产派出根本干不了的活。
    """
    _assert_maintenance_transition(order, MaintenanceStatus.REPAIRING)
    order.status = MaintenanceStatus.REPAIRING
    order.started_at = timezone.now()
    order.save(update_fields=['status', 'started_at', 'updated_at'])
    Equipment.objects.filter(id=order.equipment_id).update(
        status=EquipmentStatus.ABNORMAL, updated_at=timezone.now(),
    )
    return order


@transaction.atomic
def finish_maintenance(order, *, downtime_minutes=0, cause='', action='',
                       spare_parts=''):
    """完工：repairing -> done，设备状态恢复 normal，关联告警自动关闭。

    自动恢复 normal 是刻意的：修完了设备就该能用。
    如果修完还是不能用，应该**再开一张工单**，而不是让它挂着 repairing。
    """
    _assert_maintenance_transition(order, MaintenanceStatus.DONE)
    order.status = MaintenanceStatus.DONE
    order.finished_at = timezone.now()
    order.downtime_minutes = int(downtime_minutes or 0)
    if cause:
        order.cause = cause
    if action:
        order.action = action
    if spare_parts:
        order.spare_parts = spare_parts
    order.save(update_fields=[
        'status', 'finished_at', 'downtime_minutes', 'cause', 'action',
        'spare_parts', 'updated_at',
    ])

    Equipment.objects.filter(id=order.equipment_id).update(
        status=EquipmentStatus.NORMAL, updated_at=timezone.now(),
    )
    if order.alarm_id and order.alarm.status != AlarmStatus.CLOSED:
        close_alarm(order.alarm, remark=f'维修完成 {order.code}')

    # 换刀工单完工 → 换刀周期从头计时。不回填这一列，下次扫描会立刻又报一次超寿命
    if order.is_tool_change:
        Equipment.objects.filter(id=order.equipment_id).update(
            last_tool_change_at=order.finished_at or timezone.now(),
        )
    return order


def maintenance_metrics():
    """维修指标：待处理数、平均停机（MTTR）、按类型分布。

    MTTR 只统计**已完成**的工单：还在修的那张没有停机时长，
    把它按 0 算进去会把 MTTR 拉低成好看的数字。
    """
    done = MaintenanceOrder.objects.filter(status=MaintenanceStatus.DONE)
    agg = done.aggregate(total=Count('id'), downtime=Sum('downtime_minutes'))
    total = agg['total'] or 0
    downtime = agg['downtime'] or 0
    return {
        'open_orders': MaintenanceOrder.objects.exclude(
            status__in=[MaintenanceStatus.DONE, MaintenanceStatus.CANCELLED],
        ).count(),
        'done_orders': total,
        'total_downtime_minutes': downtime,
        'mttr_minutes': round(downtime / total, 1) if total else 0.0,
        'open_alarms': Alarm.objects.filter(
            status__in=[AlarmStatus.OPEN, AlarmStatus.ACKED]).count(),
        'critical_alarms': Alarm.objects.filter(
            level=AlarmLevel.CRITICAL,
            status__in=[AlarmStatus.OPEN, AlarmStatus.ACKED]).count(),
        'by_type': [
            {'type': row['order_type'], 'count': row['n']}
            for row in MaintenanceOrder.objects.values('order_type')
            .annotate(n=Count('id')).order_by('order_type')
        ],
    }


def _next_due(base, cycle):
    """按周期推下次到期时间。"""
    if base is None:
        return None
    delta = {
        InspectionCycle.SHIFT: timedelta(hours=8),
        InspectionCycle.DAILY: timedelta(days=1),
        InspectionCycle.WEEKLY: timedelta(days=7),
        InspectionCycle.MONTHLY: timedelta(days=30),
    }[cycle]
    return base + delta


def next_inspection_code():
    today = timezone.localdate()
    head = f'IP-{today:%Y%m%d}-'
    last = (
        InspectionPlan.objects.filter(code__startswith=head)
        .order_by('-code').values_list('code', flat=True).first()
    )
    seq = int(last.rsplit('-', 1)[1]) + 1 if last else 1
    return f'{head}{seq:04d}'


def monitor_overview():
    """设备监测页的**一次拉全**接口。

    为什么不让前端分别调 5 个接口再拼：
        监测页是"一屏看清全车间"，5 个请求会各自触发一次查询、还可能出现
        中间态（设备列表已更新、告警数还是旧的）。合成一个接口，
        数据同源同一秒，前端只负责画。
    """
    from apps.equipment.models import SensorReading

    equipments = []
    for equipment in (Equipment.objects
                      .select_related('workstation')
                      .filter(is_active=True).order_by('code')):
        latest = {}
        for channel in SensorChannel.values:
            reading = (
                SensorReading.objects.filter(equipment=equipment, channel=channel)
                .order_by('-recorded_at').only('value', 'recorded_at').first()
            )
            latest[channel] = (
                {'value': float(reading.value),
                 'recorded_at': reading.recorded_at.strftime('%Y-%m-%dT%H:%M:%S')}
                if reading else None
            )
        ml_prediction = None
        if all(latest.get(ch) for ch in ('vibration', 'temperature', 'current', 'speed')):
            try:
                from .ml_monitor import predict_state
                ml_prediction = predict_state(
                    vibration=latest['vibration']['value'],
                    temperature=latest['temperature']['value'],
                    current=latest['current']['value'],
                    speed=latest['speed']['value'],
                )
            except Exception:  # noqa: BLE001 - 模型不可用时看板仍可用
                ml_prediction = None
        equipments.append({
            'equipment_id': equipment.id,
            'code': equipment.code,
            'name': equipment.name,
            'status': equipment.status,
            'status_label': equipment.get_status_display(),
            'workstation': equipment.workstation.name if equipment.workstation else '',
            'oee_excluded': equipment.oee_excluded,
            'latest': latest,
            'ml_prediction': ml_prediction,
            'open_alarms': equipment.alarms.filter(
                status__in=[AlarmStatus.OPEN, AlarmStatus.ACKED]).count(),
            'readings_total': equipment.sensor_readings.count(),
            'last_seen_at': (
                SensorReading.objects.filter(equipment=equipment)
                .order_by('-recorded_at')
                .values_list('recorded_at', flat=True).first()
            ),
        })

    return {
        'channels': [
            {'value': value, 'label': label, 'unit': CHANNEL_UNITS.get(value, '')}
            for value, label in SensorChannel.choices
        ],
        'equipments': equipments,
        'summary': {
            'equipment_total': len(equipments),
            'alarm_open': Alarm.objects.filter(
                status__in=[AlarmStatus.OPEN, AlarmStatus.ACKED]).count(),
            'alarm_critical': Alarm.objects.filter(
                level=AlarmLevel.CRITICAL,
                status__in=[AlarmStatus.OPEN, AlarmStatus.ACKED]).count(),
            'maintenance_open': MaintenanceOrder.objects.exclude(
                status__in=[MaintenanceStatus.DONE, MaintenanceStatus.CANCELLED],
            ).count(),
            'inspection_due': len(inspection_due()),
        },
    }


def inspection_due(only_overdue=False):
    """到期/超期的点检计划。

    「到期」= next_due_at 已过。没设 next_due_at 的新计划按"今天到期"处理，
    否则新建的计划永远不会出现在待检列表里。
    """
    now = timezone.now()
    rows = []
    for plan in (InspectionPlan.objects
                 .select_related('equipment')
                 .filter(is_active=True)
                 .order_by('next_due_at')):
        due = plan.next_due_at or now
        if due > now:
            continue
        days = (now - due).days
        if only_overdue and days < 1:
            continue
        rows.append({
            'plan_code': plan.code,
            'plan_name': plan.name,
            'equipment_code': plan.equipment.code,
            'equipment_name': plan.equipment.name,
            'cycle': plan.cycle,
            'cycle_label': plan.get_cycle_display(),
            'next_due_at': due.strftime('%Y-%m-%dT%H:%M:%S'),
            'overdue_days': days,
            'items': plan.items,
        })
    return rows


@transaction.atomic
def record_inspection(plan, *, result=InspectionResult.OK, items=None,
                      inspector=None, checked_at=None, remark=''):
    """录一次点检。**异常时自动生成告警**，把「点检 -> 告警 -> 维修」串成一条链。

    同时把计划的 last_done_at / next_due_at 往后推，否则它会一直躺在待检列表里。
    """
    checked_at = checked_at or timezone.now()
    items = items or []

    record = InspectionRecord.objects.create(
        plan=plan,
        equipment=plan.equipment,
        inspector=inspector,
        checked_at=checked_at,
        result=result,
        items=items,
        remark=remark or '',
    )

    plan.last_done_at = checked_at
    plan.next_due_at = _next_due(checked_at, plan.cycle)
    plan.save(update_fields=['last_done_at', 'next_due_at', 'updated_at'])

    if result == InspectionResult.ABNORMAL:
        bad = [row.get('item', '') for row in items if not row.get('ok', True)]
        alarm, _ = create_alarm(
            plan.equipment,
            level=AlarmLevel.WARNING,
            message=f'{plan.equipment.name} 点检异常：'
                    f'{"、".join(bad) if bad else (remark or "见点检记录")}',
            source=AlarmSource.MANUAL,
            rule='inspection_abnormal',
            occurred_at=checked_at,
            remark=f'点检记录 {plan.code}',
        )
        record.alarm = alarm
        record.save(update_fields=['alarm'])

    return record


# ══════════════════════════════════════════════════════════════════════════
# W7：运行状态流水与 OEE
# ══════════════════════════════════════════════════════════════════════════

def _day_window(stat_date):
    """返回某一天的 [00:00, 次日 00:00) 两个带时区的时间点。"""
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(stat_date, datetime.min.time()), tz)
    return start, start + timedelta(days=1)


def open_status_log(equipment, run_status, *, stop_reason='', started_at=None,
                    source='manual', alarm=None, remark=''):
    """开启一段运行状态。**会先把该设备未结束的那段按同一时刻关掉**。

    不允许两段并存（数据库有部分唯一约束兜底）。参数校验放在这里，
    是为了让管理命令和接口走同一条路——两条路两种行为，最后一定对不上。
    """
    if run_status not in EquipmentRunStatus.values:
        raise BizError(14311, f'未知的运行状态：{run_status}')
    if run_status == EquipmentRunStatus.RUN:
        stop_reason = ''            # run 没有停机原因，传了就丢掉，避免脏数据
    elif stop_reason and stop_reason not in StopReason.values:
        raise BizError(14312, f'未知的停机原因：{stop_reason}')

    at = started_at or timezone.now()
    open_log = EquipmentStatusLog.objects.filter(
        equipment=equipment, ended_at__isnull=True, is_active=True,
    ).first()
    if open_log is not None:
        close_status_log(open_log, ended_at=at)

    return EquipmentStatusLog.objects.create(
        equipment=equipment, run_status=run_status, stop_reason=stop_reason,
        started_at=at, source=source, alarm=alarm, remark=remark,
    )


def close_status_log(log, *, ended_at=None):
    """结束一段状态，回填持续分钟。结束时间早于开始时间直接报错。"""
    end = ended_at or timezone.now()
    if end < log.started_at:
        raise BizError(14313, '结束时间早于开始时间')
    minutes = int(round((end - log.started_at).total_seconds() / 60.0))
    log.ended_at = end
    log.duration_minutes = max(minutes, 0)
    log.save(update_fields=['ended_at', 'duration_minutes'])
    return log


def switch_status(equipment, run_status, *, stop_reason='', at=None,
                  source='manual', alarm=None):
    """切换状态。**断点首尾相接**：新一段的开始时间 = 旧一段的结束时间。

    为什么要强制相接：如果让调用方各自写结束时间，中间会留出几十秒的空隙，
    一天累计下来能吃掉好几个百分点，OEE 会莫名其妙偏低且查不出原因。
    """
    return open_status_log(
        equipment, run_status, stop_reason=stop_reason,
        started_at=(at or timezone.now()), source=source, alarm=alarm,
    )


def status_minutes_in_day(equipment, stat_date):
    """某台设备某一天的状态时长分布（分钟）。

    跨天的段按**与当天窗口的交集**切分，不是按 started_at 归属整天：
    夜班 20:00 到次日 08:00 的一段，必须给两天各记 4 小时和 8 小时，
    整段算给起始那天会让次日 OEE 凭空多出一块运行时间。
    未结束的段按「现在」截断。
    """
    day_start, day_end = _day_window(stat_date)
    rows = EquipmentStatusLog.objects.filter(
        equipment=equipment, is_active=True, started_at__lt=day_end,
    ).filter(Q(ended_at__isnull=True) | Q(ended_at__gt=day_start))

    buckets = {value: 0 for value in EquipmentRunStatus.values}
    now = timezone.now()
    for log in rows:
        end = log.ended_at or now
        lo = max(log.started_at, day_start)
        hi = min(end, day_end)
        if hi <= lo:
            continue
        minutes = int(round((hi - lo).total_seconds() / 60.0))
        if minutes <= 0:
            continue
        buckets[log.run_status] = buckets.get(log.run_status, 0) + minutes
    return buckets


def _over_capacity(output, minutes, capacity):
    # 按原始件数比较，避免 P 四舍五入至 1.0000 时吞掉告警，也避免浮点误报。
    return (minutes > 0 and capacity > 0
            and Decimal(str(output)) * 60 > Decimal(str(capacity)) * minutes)


def compute_oee(*, run_minutes, setup_minutes=0, down_minutes=0, idle_minutes=0,
                output_qty=0, good_qty=0, ideal_capacity_per_hour=0):
    """OEE 三率计算。**纯函数：只吃数字，不碰 ORM，可脱离数据库单测**。

    公式与边界：
        plan = run + setup + down + idle          （off 未排产不计入）
        A = run / plan           plan=0 → 0（没排产不是 100%，是没数据）
        P = 产出 / (run/60 × 产能)   run=0 或产能=0 → 0
        Q = 良品 / 产出          产出=0 → 0
        OEE = A × P × Q

    P 故意**不截断到 1**：算出 P>1 说明产能定额填低了，这是数据错误，
    截断就把错误藏起来了。返回 warnings，让看板标黄、让人去改定额。
    """
    run_m = max(int(run_minutes or 0), 0)
    setup_m = max(int(setup_minutes or 0), 0)
    down_m = max(int(down_minutes or 0), 0)
    idle_m = max(int(idle_minutes or 0), 0)
    planned = run_m + setup_m + down_m + idle_m

    out = float(output_qty or 0)
    good = float(good_qty or 0)
    cap = float(ideal_capacity_per_hour or 0)

    availability = (run_m / planned) if planned > 0 else 0.0
    theoretical = (run_m / 60.0) * cap
    performance = (out / theoretical) if theoretical > 0 else 0.0
    quality = (good / out) if out > 0 else 0.0
    oee = availability * performance * quality

    warnings = []
    if planned == 0:
        warnings.append('NO_PLAN')
    if planned > 0 and run_m == 0:
        warnings.append('NO_RUN')
    if cap <= 0:
        warnings.append('NO_CAPACITY')
    if out > 0 and good > out:
        warnings.append('GOOD_EXCEEDS_OUTPUT')
    if _over_capacity(out, run_m, cap):
        warnings.append('PERFORMANCE_OVER_1')

    return {
        'planned_minutes': planned,
        'run_minutes': run_m,
        'setup_minutes': setup_m,
        'down_minutes': down_m,
        'idle_minutes': idle_m,
        'output_qty': round(out, 3),
        'good_qty': round(good, 3),
        'ideal_capacity_per_hour': round(cap, 3),
        'theoretical_output': round(theoretical, 3),
        'availability': round(availability, 4),
        'performance': round(performance, 4),
        'quality': round(quality, 4),
        'oee': round(oee, 4),
        'warnings': warnings,
    }


def _step_types_of(equipment):
    return list(
        EquipmentCapability.objects.filter(equipment=equipment, is_active=True)
        .values_list('step_type', flat=True)
    )


def oee_demo_code(equipment, stat_date):
    """保留历史演示单号。长设备编码改用主键，避免截断后两台设备共用一个单号。"""
    prefix = f'DEMO-OEE-{stat_date:%Y%m%d}-'
    code = prefix + equipment.code
    return code if len(code) <= 32 else f'{prefix}#{equipment.pk}'


def _day_reports(stat_date):
    """以本地完工日为准。主链和手机端可省略完工时间，此时只计入提交日。"""
    from apps.production.models import WorkReport

    day_start, day_end = _day_window(stat_date)
    return WorkReport.objects.filter(
        Q(end_time__gte=day_start, end_time__lt=day_end)
        | Q(end_time__isnull=True, created_at__gte=day_start, created_at__lt=day_end),
        is_active=True, status='normal',
    )


def _operation_equipment_map(reports):
    """报工 → 设备：用 (work_order_id, operation_seq) 去排产工序表取 equipment_id。

    这是 D-3 的关键一跳。报工表本身没有设备字段，但**排产工序表有**：
    排产时每道工序已经定好上哪台设备（`pl_work_order_operation.equipment_id`，
    B 2026-12-14 回执确认该字段早就在），报工的 (工单, 工序序号) 与它一一对应。
    所以产量不需要再按「工序类型 + 运行时间」猜，可以按实测归集。
    """
    from apps.planning.models import WorkOrderOperation

    keys = list(
        reports.filter(work_order_id__isnull=False)
        .values_list('work_order_id', 'operation_seq')
        .distinct()
    )
    if not keys:
        return {}
    ops = WorkOrderOperation.objects.filter(
        work_order_id__in={k[0] for k in keys},
        seq__in={k[1] for k in keys},
    ).values('work_order_id', 'seq', 'equipment_id', 'is_equipment_free')
    return {(o['work_order_id'], o['seq']): o for o in ops}


def _report_amounts(rep):
    good = Decimal(rep['good_qty'] or 0)
    bad = Decimal(rep['defect_qty'] or 0)
    return good + bad, good


def _allocate_unmatched(equipment, stat_date, report_rows):
    """没对上设备的报工，才按老的「工序类型 + 运行分钟占比」近似摊。

    只在两种情况下还有这类报工：
      ① 手工报工没带工单（work_order_id 为空）——没有工序可对；
      ② 工单还没排产 / 工序没定设备（equipment_id 为空）。
    有实测就不该再摊，这里只补缺口，避免同一笔报工被算两次。
    """
    step_types = _step_types_of(equipment)
    if not report_rows or not step_types:
        return Decimal('0'), Decimal('0')

    total_out = Decimal('0')
    total_good = Decimal('0')
    for step_type in step_types:
        rows = [r for r in report_rows if r['step_type'] == step_type]
        if not rows:
            continue
        step_good = sum((Decimal(r['good_qty'] or 0) for r in rows), Decimal('0'))
        step_bad = sum((Decimal(r['defect_qty'] or 0) for r in rows), Decimal('0'))
        step_out = step_good + step_bad

        peers = sorted(set(
            EquipmentCapability.objects.filter(step_type=step_type, is_active=True)
            .values_list('equipment_id', flat=True)
        ))
        if len(peers) <= 1:
            if peers and peers[0] == equipment.id:
                total_out += step_out
                total_good += step_good
            continue
        if equipment.id not in peers:
            continue

        peer_runs = {}
        for peer_id in peers:
            peer = Equipment.objects.filter(pk=peer_id).first()
            if peer is not None:
                peer_runs[peer_id] = status_minutes_in_day(peer, stat_date).get(
                    EquipmentRunStatus.RUN, 0)
        all_run = sum(peer_runs.values())
        if all_run <= 0:
            continue
        share = Decimal(peer_runs.get(equipment.id, 0)) / Decimal(all_run)
        total_out += step_out * share
        total_good += step_good * share

    return total_out, total_good


def allocate_day_output(equipment, stat_date):
    """当天这台设备的产出与良品：**优先实测，缺映射才回退近似**。

    实测（第一优先，D-3 起）
        报工 (work_order_id, operation_seq) → 排产工序 (work_order, seq) 的 equipment。
        排产时设备已定，报工量就是这台设备干的，不需要摊。
        来源标记 `MEASURED_BY_OPERATION`。

    近似（只补缺口）
        报工没带工单、或工序还没定设备时，退回第一代口径：
        设备能力表说「这台能干哪几种工序」→ 报工说「这种工序做了多少」→
        同一工序只有一台设备能做就全给它，多台能做就按当天运行分钟占比分摊。
        来源标记 `ALLOCATED_BY_STEP_TYPE`；两种混用时 `MIXED_MEASURED_AND_ALLOCATED`。

    为什么不能只用近似：两台同型号机床同时开工时分不清活是谁干的，单台 P 会失真
    （信息同步单「已知限制」第 4 条）。现在这跳打通，该限制可以删。
    """
    reports = _day_reports(stat_date)
    if not reports.exists():
        return Decimal('0'), Decimal('0'), 'NO_REPORT'

    op_map = _operation_equipment_map(reports)
    measured_out = Decimal('0')
    measured_good = Decimal('0')
    unmatched = []
    demo = None
    demo_code = oee_demo_code(equipment, stat_date)
    for rep in reports.values('code', 'work_order_id', 'operation_seq', 'step_type',
                              'good_qty', 'defect_qty'):
        if rep['work_order_id'] is None:
            # 种子已绑定单台设备，不能作为无工单报工再次在同类设备之间分摊。
            if rep['code'].startswith('DEMO-OEE-'):
                if rep['code'] == demo_code:
                    demo = _report_amounts(rep)
                continue
            unmatched.append(rep)
            continue
        operation = op_map.get((rep['work_order_id'], rep['operation_seq']))
        if operation and operation['is_equipment_free']:
            continue
        if not operation or operation['equipment_id'] is None:
            unmatched.append(rep)
            continue
        if operation['equipment_id'] == equipment.id:
            out, good = _report_amounts(rep)
            measured_out += out
            measured_good += good

    approx_out, approx_good = _allocate_unmatched(equipment, stat_date, unmatched)
    total_out = measured_out + approx_out
    total_good = measured_good + approx_good

    if total_out <= 0 and demo is not None:
        return *demo, 'DEMO_SEED'
    if total_out <= 0 and not _step_types_of(equipment):
        return Decimal('0'), Decimal('0'), 'NO_CAPABILITY'
    if total_out <= 0:
        return Decimal('0'), Decimal('0'), 'NO_OUTPUT'

    if measured_out > 0 and approx_out > 0:
        source = 'MIXED_MEASURED_AND_ALLOCATED'
    elif measured_out > 0:
        source = 'MEASURED_BY_OPERATION'
    else:
        source = 'ALLOCATED_BY_STEP_TYPE'
    return total_out, total_good, source


def build_oee_record(equipment, stat_date, *, output_qty=None, good_qty=None,
                     save=True, qty_source=None):
    """算一台设备一天的 OEE 并落库（幂等：同一天重复算覆盖旧值）。

    output_qty / good_qty 显式传入时以传入为准（手工补录/外部系统对接），
    否则走 allocate_day_output：先按报工→工序设备实测，缺映射才回退工序类型近似。
    演示种子等特殊来源可用 qty_source 覆盖留痕（如 DEMO_SEED），不要伪装成实测。
    """
    buckets = status_minutes_in_day(equipment, stat_date)
    if output_qty is None or good_qty is None:
        auto_out, auto_good, source = allocate_day_output(equipment, stat_date)
        output_qty = auto_out if output_qty is None else output_qty
        good_qty = auto_good if good_qty is None else good_qty
    else:
        source = 'MANUAL'
    if qty_source:
        source = qty_source

    cap = (EquipmentCapability.objects.filter(equipment=equipment, is_active=True)
           .order_by('-capacity_per_hour').values_list('capacity_per_hour', flat=True)
           .first()) or Decimal('0')

    result = compute_oee(
        run_minutes=buckets.get(EquipmentRunStatus.RUN, 0),
        setup_minutes=buckets.get(EquipmentRunStatus.SETUP, 0),
        down_minutes=buckets.get(EquipmentRunStatus.DOWN, 0),
        idle_minutes=buckets.get(EquipmentRunStatus.IDLE, 0),
        output_qty=output_qty, good_qty=good_qty,
        ideal_capacity_per_hour=cap,
    )
    result['qty_source'] = source

    if not save:
        return result

    defaults = {
        'planned_minutes': result['planned_minutes'],
        'run_minutes': result['run_minutes'],
        'setup_minutes': result['setup_minutes'],
        'down_minutes': result['down_minutes'],
        'idle_minutes': result['idle_minutes'],
        'output_qty': Decimal(str(result['output_qty'])),
        'good_qty': Decimal(str(result['good_qty'])),
        'ideal_capacity_per_hour': Decimal(str(result['ideal_capacity_per_hour'])),
        'availability': Decimal(str(result['availability'])),
        'performance': Decimal(str(result['performance'])),
        'quality': Decimal(str(result['quality'])),
        'oee': Decimal(str(result['oee'])),
        'qty_source': source,
    }
    record, _ = OeeRecord.objects.update_or_create(
        equipment=equipment, stat_date=stat_date, defaults=defaults,
    )
    result['record_id'] = record.id
    return result


def oee_record_warnings(rec):
    """明细和汇总使用同一份快照计算告警，不读取当前设备配置。"""
    return compute_oee(
        run_minutes=rec.run_minutes, setup_minutes=rec.setup_minutes,
        down_minutes=rec.down_minutes, idle_minutes=rec.idle_minutes,
        output_qty=rec.output_qty, good_qty=rec.good_qty,
        ideal_capacity_per_hour=rec.ideal_capacity_per_hour,
    )['warnings']


def oee_summary(stat_date, *, days=1, equipment_code=None, only_counted=True):
    """按日期区间汇总 OEE：返回逐设备行 + 整体加权平均。

    整体 OEE 用**时间加权**（ΣOEE×计划分钟 / Σ计划分钟），不是各行算术平均：
    一台只排了 1 小时的设备，不该和排满 8 小时的设备等权。
    """
    date_to = stat_date
    date_from = stat_date - timedelta(days=max(days - 1, 0))

    qs = OeeRecord.objects.filter(
        stat_date__gte=date_from, stat_date__lte=date_to, is_active=True,
    ).select_related('equipment')
    if equipment_code:
        qs = qs.filter(equipment__code=equipment_code)
    if only_counted:
        qs = qs.filter(equipment__oee_excluded=False)

    rows = []
    total_weight = Decimal('0')
    weighted = Decimal('0')
    for rec in qs.order_by('stat_date', 'equipment__code'):
        # 用落库的分钟/产量把告警重算一遍：不额外查库，也让「P>1」这类问题能被页面直接看到
        warnings = oee_record_warnings(rec)
        rows.append({
            'equipment_id': rec.equipment_id,
            'equipment_code': rec.equipment.code,
            'equipment_name': rec.equipment.name,
            'stat_date': rec.stat_date.isoformat(),
            'planned_minutes': rec.planned_minutes,
            'run_minutes': rec.run_minutes,
            'setup_minutes': rec.setup_minutes,
            'down_minutes': rec.down_minutes,
            'idle_minutes': rec.idle_minutes,
            'output_qty': float(rec.output_qty),
            'good_qty': float(rec.good_qty),
            'availability': float(rec.availability),
            'performance': float(rec.performance),
            'quality': float(rec.quality),
            'oee': float(rec.oee),
            'qty_source': rec.qty_source,
            'qty_source_label': rec.qty_source_label,
            'performance_over_1': 'PERFORMANCE_OVER_1' in warnings,
            'warnings': warnings,
        })
        total_weight += Decimal(rec.planned_minutes)
        weighted += Decimal(rec.oee) * Decimal(rec.planned_minutes)

    overall = float(weighted / total_weight) if total_weight > 0 else 0.0
    return {
        'date_from': date_from.isoformat(),
        'date_to': date_to.isoformat(),
        'rows': rows,
        'overall_oee': round(overall, 4),
        'equipment_count': len({r['equipment_id'] for r in rows}),
        'performance_over_1_count': sum(1 for r in rows if r['performance_over_1']),
    }


# ══════════════════════════════════════════════════════════════════════════
# W7：刀具寿命 → 换刀工单闭环
# ══════════════════════════════════════════════════════════════════════════

def tool_running_hours(equipment, *, since=None, until=None):
    """上次换刀以来的**累计运行小时**（只算 run，待机/故障不计）。

    为什么不用日历时间：刀具磨的是切削时长，不是墙上的钟。
    一台机器停了三天，日历过了 72 小时，但刀刃一点没磨；
    按日历算会在停机后凭空报一次换刀，维修工到了现场发现刀是新的。

    为什么不起点兜底到「最早一条运行流水」：
    last_tool_change_at 为空说明这刀装上后就没换过（或数据是导入的），
    从第一条运行记录开始累计，比从设备安装日期算更保守——
    安装到投产之间那段空转不该算进刀具寿命。
    """
    until = until or timezone.now()
    # 起点优先级：显式传入 > 上次换刀时间 > 最早一条运行流水
    if since is None:
        since = equipment.last_tool_change_at

    qs = EquipmentStatusLog.objects.filter(
        equipment=equipment, is_active=True,
        run_status=EquipmentRunStatus.RUN, started_at__lt=until,
    )
    if since is not None:
        qs = qs.filter(Q(ended_at__isnull=True) | Q(ended_at__gt=since))
    logs = list(qs.order_by('started_at'))
    if not logs:
        return 0.0

    if since is None:
        since = logs[0].started_at

    minutes = 0.0
    for log in logs:
        lo = max(log.started_at, since)
        hi = min(log.ended_at or until, until)
        if hi > lo:
            minutes += (hi - lo).total_seconds() / 60.0
    return round(minutes / 60.0, 2)


def check_tool_life(equipment, *, auto_ticket=True, now=None):
    """检查一台设备的刀具寿命，到点就开预防性换刀工单。

    幂等：同设备已有未完成的换刀工单时**不再开第二张**。
    没有这道检查，定时任务每跑一次就多一张工单，维修班会被刷屏。
    """
    life = float(equipment.tool_life_hours or 0)
    if life <= 0:
        return {
            'equipment_code': equipment.code, 'tracked': False,
            'life_hours': 0, 'used_hours': 0, 'remaining_hours': 0,
            'overdue': False, 'order_code': '', 'created': False,
        }

    used = tool_running_hours(equipment, until=now)
    overdue = used >= life

    open_order = MaintenanceOrder.objects.filter(
        equipment=equipment, is_tool_change=True,
    ).exclude(
        status__in=[MaintenanceStatus.DONE, MaintenanceStatus.CANCELLED],
    ).first()

    order = open_order
    created = False
    if overdue and auto_ticket and open_order is None:
        order, created = create_maintenance_order(
            equipment,
            order_type=MaintenanceType.PREVENTIVE,
            priority=2,
            fault_desc=(f'刀具寿命到点：额定 {life:.1f} h，'
                        f'已运行 {used:.1f} h，需更换'),
            remark='由刀具寿命检查自动生成',
            is_tool_change=True,
        )

    return {
        'equipment_code': equipment.code,
        'equipment_name': equipment.name,
        'tracked': True,
        'life_hours': round(life, 2),
        'used_hours': used,
        'remaining_hours': round(max(life - used, 0), 2),
        'usage_ratio': round(used / life, 4) if life else 0,
        'overdue': overdue,
        'order_code': order.code if order else '',
        'order_status': order.status if order else '',
        'created': created,
    }


def scan_tool_life(equipment_code=None, *, auto_ticket=True):
    """批量扫一遍（管理命令与接口共用）。只扫配了寿命的设备。"""
    qs = Equipment.objects.filter(is_active=True, tool_life_hours__gt=0)
    if equipment_code:
        qs = qs.filter(code=equipment_code)
    results = [check_tool_life(eq, auto_ticket=auto_ticket) for eq in qs]
    return {
        'checked': len(results),
        'overdue': sum(1 for r in results if r['overdue']),
        'created': sum(1 for r in results if r['created']),
        'rows': results,
    }
