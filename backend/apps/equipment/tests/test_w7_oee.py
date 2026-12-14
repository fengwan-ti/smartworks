"""OEE 与刀具寿命的测试（W7）。

这组用例盯的是**口径**，不是覆盖率：
    · 计划时间只含 run/setup/down/idle，off 不算 —— 算错这一条，A 会被人为抬低
    · 跨天的状态段要按交集切分 —— 不切，次日的 A 会凭空多一块
    · P 超过 1 不截断 —— 截断会把「产能定额填错」藏起来
    · 换刀完工后计时必须归零 —— 不归零，下次扫描立刻又开一张单

跑法：python -m pytest apps/equipment/tests/test_w7_oee.py -q
"""
from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.equipment import services
from apps.equipment.constants import EquipmentRunStatus, MaintenanceStatus, StopReason
from apps.equipment.models import (
    Equipment,
    EquipmentCapability,
    EquipmentStatusLog,
    MaintenanceOrder,
    OeeRecord,
)
from apps.masterdata.models import Workshop


@pytest.fixture
def workshop(db):
    return Workshop.objects.create(code='WS-W7', name='OEE 测试车间')


@pytest.fixture
def machine(workshop):
    eq = Equipment.objects.create(
        code='EQ-CNC-90', name='9#数控车床', workshop=workshop,
        tool_life_hours=Decimal('10'),
    )
    EquipmentCapability.objects.create(
        equipment=eq, step_type='turning',
        capacity_per_hour=Decimal('20'), precision_level='normal',
    )
    return eq


def mk_log(eq, status, start_offset, end_offset, base=None, reason=''):
    """造一段流水。

    基准默认取**昨天** 08:00：任何用到时间上界的计算（OEE 的 until=now、
    刀具寿命的累计）都会把未来时段截掉，测试里造今天下午的数据会算出 0，
    看起来像功能坏了，其实是数据在未来。
    """
    base = base or timezone.make_aware(
        datetime.combine(timezone.localdate() - timedelta(days=1), time(8, 0)))
    return EquipmentStatusLog.objects.create(
        equipment=eq, run_status=status, stop_reason=reason,
        started_at=base + timedelta(minutes=start_offset),
        ended_at=base + timedelta(minutes=end_offset),
        duration_minutes=end_offset - start_offset,
        source='sensor',
    )


# ══════════════════════════════════════════════════════════════════════════
# 纯函数：三率与边界
# ══════════════════════════════════════════════════════════════════════════

def test_oee_three_rates_match_hand_calc():
    r = services.compute_oee(
        run_minutes=360, setup_minutes=30, down_minutes=60, idle_minutes=30,
        output_qty=100, good_qty=95, ideal_capacity_per_hour=20,
    )
    assert r['planned_minutes'] == 480
    assert r['availability'] == pytest.approx(0.75)
    assert r['theoretical_output'] == pytest.approx(120.0)
    assert r['performance'] == pytest.approx(0.8333, abs=1e-4)
    assert r['quality'] == pytest.approx(0.95)
    assert r['oee'] == pytest.approx(0.5938, abs=1e-4)
    assert r['warnings'] == []


def test_off_status_is_not_in_planned_time():
    """off 不计入计划时间：没排产的时段不该拉低可用率。"""
    r = services.compute_oee(
        run_minutes=60, setup_minutes=0, down_minutes=0, idle_minutes=0,
        output_qty=20, good_qty=20, ideal_capacity_per_hour=20,
    )
    assert r['planned_minutes'] == 60
    assert r['availability'] == pytest.approx(1.0)
    assert r['oee'] == pytest.approx(1.0)


def test_no_plan_gives_zero_not_one():
    """没排产是「没数据」，不是「100% 可用」。"""
    r = services.compute_oee(run_minutes=0, output_qty=0, good_qty=0)
    assert r['availability'] == 0
    assert r['performance'] == 0
    assert r['quality'] == 0
    assert r['oee'] == 0
    assert 'NO_PLAN' in r['warnings']


def test_performance_over_one_is_flagged_not_clipped():
    """产能定额填低了要显形，不能悄悄截断到 1。"""
    r = services.compute_oee(
        run_minutes=60, output_qty=100, good_qty=100,
        ideal_capacity_per_hour=20,      # 理论只能做 20 件，实际做了 100 件
    )
    assert r['performance'] == pytest.approx(5.0)
    assert 'PERFORMANCE_OVER_1' in r['warnings']


def test_good_greater_than_output_is_flagged():
    r = services.compute_oee(run_minutes=60, output_qty=10, good_qty=12,
                             ideal_capacity_per_hour=20)
    assert 'GOOD_EXCEEDS_OUTPUT' in r['warnings']


# ══════════════════════════════════════════════════════════════════════════
# 时间聚合：跨天切割
# ══════════════════════════════════════════════════════════════════════════

def test_status_minutes_sum_by_status(machine):
    day = timezone.localdate() - timedelta(days=1)
    mk_log(machine, EquipmentRunStatus.RUN, 0, 180)
    mk_log(machine, EquipmentRunStatus.SETUP, 180, 210, reason=StopReason.CHANGEOVER)
    mk_log(machine, EquipmentRunStatus.DOWN, 210, 240, reason=StopReason.FAULT)

    b = services.status_minutes_in_day(machine, day)
    assert b[EquipmentRunStatus.RUN] == 180
    assert b[EquipmentRunStatus.SETUP] == 30
    assert b[EquipmentRunStatus.DOWN] == 30
    assert b[EquipmentRunStatus.IDLE] == 0


def test_cross_day_segment_is_split_not_dumped(machine):
    """夜班 20:00 → 次日 04:00 的一段，两天各算各的，不能整段归起始日。"""
    yesterday = timezone.localdate() - timedelta(days=1)
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(yesterday, time(20, 0)), tz)
    log = EquipmentStatusLog.objects.create(
        equipment=machine, run_status=EquipmentRunStatus.RUN,
        started_at=start, ended_at=start + timedelta(hours=8),
        duration_minutes=480, source='sensor',
    )
    assert log.duration_minutes == 480

    day1 = services.status_minutes_in_day(machine, yesterday)
    day2 = services.status_minutes_in_day(machine, yesterday + timedelta(days=1))
    assert day1[EquipmentRunStatus.RUN] == 240      # 20:00-24:00
    assert day2[EquipmentRunStatus.RUN] == 240      # 00:00-04:00
    assert (day1[EquipmentRunStatus.RUN]
            + day2[EquipmentRunStatus.RUN]) == log.duration_minutes


def test_switch_status_closes_previous_segment(machine):
    """切换状态必须首尾相接，不能留空隙，也不能两段并存。"""
    tz = timezone.get_current_timezone()
    t0 = timezone.make_aware(
        datetime.combine(timezone.localdate() - timedelta(days=1), time(9, 0)), tz)

    first = services.switch_status(machine, EquipmentRunStatus.RUN, at=t0)
    t1 = t0 + timedelta(minutes=90)
    second = services.switch_status(
        machine, EquipmentRunStatus.DOWN,
        stop_reason=StopReason.FAULT, at=t1)

    first.refresh_from_db()
    assert first.ended_at == t1
    assert first.duration_minutes == 90
    assert second.started_at == t1
    assert EquipmentStatusLog.objects.filter(
        equipment=machine, ended_at__isnull=True).count() == 1


def test_unknown_status_rejected(machine):
    from apps.core.exceptions import BizError
    with pytest.raises(BizError):
        services.open_status_log(machine, 'flying')


# ══════════════════════════════════════════════════════════════════════════
# 落库与汇总
# ══════════════════════════════════════════════════════════════════════════

def test_build_record_is_idempotent(machine):
    day = timezone.localdate() - timedelta(days=1)
    mk_log(machine, EquipmentRunStatus.RUN, 0, 300)
    mk_log(machine, EquipmentRunStatus.DOWN, 300, 360, reason=StopReason.FAULT)

    a = services.build_oee_record(machine, day, output_qty=100, good_qty=95)
    b = services.build_oee_record(machine, day, output_qty=100, good_qty=95)
    assert OeeRecord.objects.filter(equipment=machine, stat_date=day).count() == 1
    assert a['record_id'] == b['record_id']
    assert a['planned_minutes'] == 360
    assert a['run_minutes'] == 300


def test_summary_weights_by_planned_minutes(workshop):
    """整体 OEE 必须按计划分钟加权：只排 1 小时的设备不能和排满 8 小时的等权。"""
    day = timezone.localdate()
    big = Equipment.objects.create(code='EQ-BIG', name='大设备', workshop=workshop)
    small = Equipment.objects.create(code='EQ-SML', name='小设备', workshop=workshop)

    OeeRecord.objects.create(
        equipment=big, stat_date=day, planned_minutes=480, run_minutes=480,
        oee=Decimal('0.8000'), availability=Decimal('1'), performance=Decimal('1'),
        quality=Decimal('0.8'), output_qty=Decimal('100'), good_qty=Decimal('80'),
    )
    OeeRecord.objects.create(
        equipment=small, stat_date=day, planned_minutes=60, run_minutes=60,
        oee=Decimal('0.2000'), availability=Decimal('1'), performance=Decimal('1'),
        quality=Decimal('0.2'), output_qty=Decimal('10'), good_qty=Decimal('2'),
    )

    s = services.oee_summary(day)
    expected = (0.8 * 480 + 0.2 * 60) / 540
    assert s['overall_oee'] == pytest.approx(expected, abs=1e-4)
    # 算术平均会是 0.5，加权后是 0.7333 —— 两者差很多，这正是这个测试要钉住的点
    assert s['overall_oee'] != pytest.approx(0.5)


def test_summary_skips_oee_excluded(workshop):
    day = timezone.localdate()
    counted = Equipment.objects.create(code='EQ-YES', name='计入', workshop=workshop)
    excluded = Equipment.objects.create(
        code='EQ-NO', name='不计入', workshop=workshop, oee_excluded=True)
    for eq in (counted, excluded):
        OeeRecord.objects.create(
            equipment=eq, stat_date=day, planned_minutes=100, run_minutes=100,
            oee=Decimal('0.5'), availability=Decimal('1'),
            performance=Decimal('1'), quality=Decimal('0.5'),
        )
    s = services.oee_summary(day)
    assert s['equipment_count'] == 1
    assert {r['equipment_code'] for r in s['rows']} == {'EQ-YES'}


# ══════════════════════════════════════════════════════════════════════════
# 刀具寿命 → 换刀工单
# ══════════════════════════════════════════════════════════════════════════

def test_tool_hours_only_count_running(machine):
    """只有 run 计入刀具磨损，待机和故障不该磨刀。"""
    mk_log(machine, EquipmentRunStatus.RUN, 0, 120)
    mk_log(machine, EquipmentRunStatus.IDLE, 120, 300, reason=StopReason.MATERIAL)
    mk_log(machine, EquipmentRunStatus.DOWN, 300, 480, reason=StopReason.FAULT)
    assert services.tool_running_hours(machine) == pytest.approx(2.0)


def test_overdue_creates_one_preventive_order(machine):
    mk_log(machine, EquipmentRunStatus.RUN, 0, 600)      # 10 小时 = 额定寿命
    result = services.check_tool_life(machine)
    assert result['overdue'] is True
    assert result['created'] is True

    order = MaintenanceOrder.objects.get(equipment=machine, is_tool_change=True)
    assert order.order_type == 'preventive'
    assert MaintenanceStatus.CREATED == order.status


def test_check_tool_life_is_idempotent(machine):
    """已有未完成工单时不再开第二张，否则定时任务会把维修班刷屏。"""
    mk_log(machine, EquipmentRunStatus.RUN, 0, 900)
    first = services.check_tool_life(machine)
    second = services.check_tool_life(machine)
    assert first['created'] is True
    assert second['created'] is False
    assert second['order_code'] == first['order_code']
    assert MaintenanceOrder.objects.filter(
        equipment=machine, is_tool_change=True).count() == 1


def test_finish_tool_change_resets_clock(machine):
    """完工必须回填 last_tool_change_at，否则计时不归零、立刻又开单。"""
    mk_log(machine, EquipmentRunStatus.RUN, 0, 900)
    result = services.check_tool_life(machine)
    order = MaintenanceOrder.objects.get(code=result['order_code'])

    services.assign_maintenance(order)
    services.start_maintenance(order)
    services.finish_maintenance(order, downtime_minutes=20, action='更换车刀')

    machine.refresh_from_db()
    assert machine.last_tool_change_at is not None
    assert services.tool_running_hours(machine) == pytest.approx(0.0, abs=0.02)

    again = services.check_tool_life(machine)
    assert again['overdue'] is False
    assert again['created'] is False


def test_untracked_equipment_is_skipped(workshop):
    eq = Equipment.objects.create(
        code='EQ-NOLIFE', name='不跟踪设备', workshop=workshop, tool_life_hours=0)
    result = services.check_tool_life(eq)
    assert result['tracked'] is False
    assert result['overdue'] is False
    assert MaintenanceOrder.objects.filter(equipment=eq).count() == 0


# ══════════════════════════════════════════════════════════════════════════
# 接口
# ══════════════════════════════════════════════════════════════════════════

@pytest.fixture
def api(db):
    from apps.core.models import User
    user = User.objects.filter(is_superuser=True).first()
    if user is None:
        user = User.objects.create_superuser(
            username='w7_test', password='x', email='w7@test.local')
    client = APIClient()
    client.force_authenticate(user=user)
    return client


from rest_framework.test import APIClient  # noqa: E402


def test_oee_summary_endpoint(api, machine):
    day = timezone.localdate() - timedelta(days=1)
    mk_log(machine, EquipmentRunStatus.RUN, 0, 300)
    services.build_oee_record(machine, day, output_qty=80, good_qty=76, save=True)

    r = api.get(f'/api/v1/equipment/oee/summary/?stat_date={day.isoformat()}')
    assert r.status_code == 200
    body = r.json()
    assert body['code'] == 0
    assert body['data']['rows']
    assert 0 <= body['data']['overall_oee'] <= 1


def test_status_log_post_switches(api, machine):
    payload = {'equipment': machine.id, 'run_status': 'run'}
    r = api.post('/api/v1/equipment/status-logs/', payload, format='json')
    assert r.status_code == 201

    payload2 = {'equipment': machine.id, 'run_status': 'idle',
                'stop_reason': 'material'}
    r2 = api.post('/api/v1/equipment/status-logs/', payload2, format='json')
    assert r2.status_code == 201
    assert EquipmentStatusLog.objects.filter(
        equipment=machine, ended_at__isnull=True).count() == 1


def test_tool_life_scan_endpoint_dry_run(api, machine):
    mk_log(machine, EquipmentRunStatus.RUN, 0, 900)
    r = api.post('/api/v1/equipment/equipments/tool-life-scan/',
                 {'equipment_code': machine.code, 'auto_ticket': False},
                 format='json')
    assert r.status_code == 200
    assert r.json()['data']['created'] == 0
    assert MaintenanceOrder.objects.filter(is_tool_change=True).count() == 0
