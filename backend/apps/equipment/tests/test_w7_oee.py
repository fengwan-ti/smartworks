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


# ══════════════════════════════════════════════════════════════════════════
# D-3 / D-4：产量按「报工 → 工序设备」实测归集；P>1 在汇总与接口里显形
# ══════════════════════════════════════════════════════════════════════════

@pytest.fixture
def product(db):
    from apps.masterdata.models import Product
    return Product.objects.create(code='P-D3', name='D3 试件')


@pytest.fixture
def two_turners(workshop):
    """两台同工序能力的车床：近似口径下分不清活是谁干的，正是 D-3 要修的场景。"""
    eqs = []
    for code, name in (('EQ-T1', '1#车床'), ('EQ-T2', '2#车床')):
        eq = Equipment.objects.create(code=code, name=name, workshop=workshop)
        EquipmentCapability.objects.create(
            equipment=eq, step_type='turning',
            capacity_per_hour=Decimal('20'), precision_level='normal',
        )
        eqs.append(eq)
    return eqs


@pytest.fixture
def work_order(product):
    from apps.planning.models import WorkOrder
    return WorkOrder.objects.create(
        code='WO-D3-01', product=product,
        qty=Decimal('10'), due_date=timezone.localdate(),
    )


def mk_report(work_order, seq, good, bad, day=None):
    """当天的报工行。(工单, 工序序号) 是 D-3 归集的唯一线索。"""
    from apps.production.models import WorkReport
    day = day or (timezone.localdate() - timedelta(days=1))
    end = timezone.make_aware(datetime.combine(day, time(15, 0)))
    return WorkReport.objects.create(
        code=f'WR-{work_order.pk}-{seq}-{str(good)}-{str(bad)}',
        work_order_id=work_order.pk, operation_seq=seq, step_type='turning',
        good_qty=Decimal(str(good)), defect_qty=Decimal(str(bad)),
        end_time=end, status='normal',
    )


def test_output_follows_operation_equipment(two_turners, work_order):
    """活明确排给 1# 车床，2# 就一分不能分 —— 不再按运行时间摊。"""
    from apps.planning.models import WorkOrderOperation

    eq1, eq2 = two_turners
    day = timezone.localdate() - timedelta(days=1)
    WorkOrderOperation.objects.create(
        work_order=work_order, seq=10, step_type='turning', equipment=eq1)
    mk_report(work_order, 10, 100, 5, day)
    mk_log(eq1, EquipmentRunStatus.RUN, 0, 60)
    mk_log(eq2, EquipmentRunStatus.RUN, 0, 240)     # 2# 跑得更久也不该分到

    out1, good1, src1 = services.allocate_day_output(eq1, day)
    assert (out1, good1) == (Decimal('105'), Decimal('100'))
    assert src1 == 'MEASURED_BY_OPERATION'

    out2, good2, src2 = services.allocate_day_output(eq2, day)
    assert (out2, good2) == (Decimal('0'), Decimal('0'))
    assert src2 == 'NO_OUTPUT'


def test_report_without_work_order_falls_back_to_step_type(machine):
    """没工单的手工报工没有工序可对，才退回老口径（这台只有它能做 turning，全给它）。"""
    from apps.production.models import WorkReport

    day = timezone.localdate() - timedelta(days=1)
    end = timezone.make_aware(datetime.combine(day, time(15, 0)))
    WorkReport.objects.create(
        code='WR-NO-WO-1', work_order_id=None, operation_seq=1,
        step_type='turning', good_qty=Decimal('30'), defect_qty=Decimal('2'),
        end_time=end, status='normal',
    )
    out, good, src = services.allocate_day_output(machine, day)
    assert (out, good) == (Decimal('32'), Decimal('30'))
    assert src == 'ALLOCATED_BY_STEP_TYPE'


def test_build_record_persists_qty_source(two_turners, work_order):
    """产量来源要留痕，否则看板上分不清哪天的数是实测、哪天是摊的。"""
    from apps.planning.models import WorkOrderOperation

    eq1, _ = two_turners
    day = timezone.localdate() - timedelta(days=1)
    WorkOrderOperation.objects.create(
        work_order=work_order, seq=10, step_type='turning', equipment=eq1)
    mk_report(work_order, 10, 100, 5, day)
    mk_log(eq1, EquipmentRunStatus.RUN, 0, 60)

    r = services.build_oee_record(eq1, day)
    assert r['qty_source'] == 'MEASURED_BY_OPERATION'
    rec = OeeRecord.objects.get(equipment=eq1, stat_date=day)
    assert rec.qty_source == 'MEASURED_BY_OPERATION'
    assert rec.output_qty == Decimal('105.000')


def test_summary_exposes_performance_over_1(workshop):
    """P>1 不能只留在后端：汇总行要带标记，页面才有东西可显示。"""
    day = timezone.localdate()
    eq = Equipment.objects.create(code='EQ-OVER', name='定额偏低', workshop=workshop)
    OeeRecord.objects.create(
        equipment=eq, stat_date=day, planned_minutes=60, run_minutes=60,
        output_qty=Decimal('100'), good_qty=Decimal('100'),
        ideal_capacity_per_hour=Decimal('20'),
        availability=Decimal('1'), performance=Decimal('5'),
        quality=Decimal('1'), oee=Decimal('5'),
        qty_source='MEASURED_BY_OPERATION',
    )
    s = services.oee_summary(day)
    row = s['rows'][0]
    assert row['performance_over_1'] is True
    assert 'PERFORMANCE_OVER_1' in row['warnings']
    assert s['performance_over_1_count'] == 1


def test_serializer_exposes_warning_and_source(workshop):
    """接口层同样带上标记与来源，前端不用自己猜。"""
    from apps.equipment.serializers import OeeRecordSerializer

    day = timezone.localdate()
    eq = Equipment.objects.create(code='EQ-SER', name='序列化', workshop=workshop)
    rec = OeeRecord.objects.create(
        equipment=eq, stat_date=day, planned_minutes=60, run_minutes=60,
        output_qty=Decimal('100'), good_qty=Decimal('100'),
        ideal_capacity_per_hour=Decimal('20'),
        availability=Decimal('1'), performance=Decimal('5'),
        quality=Decimal('1'), oee=Decimal('5'),
        qty_source='MEASURED_BY_OPERATION',
    )
    data = OeeRecordSerializer(rec).data
    assert data['performance_over_1'] is True
    assert 'PERFORMANCE_OVER_1' in data['warnings']
    assert data['qty_source_label'].startswith('实测')


def test_api_report_without_end_time_counts_on_submission_day(api, two_turners, work_order):
    """主链和移动端不传完工时间。报工只归属派工设备，撤销后重算应清零。"""
    from apps.planning.models import WorkOrderOperation
    from apps.production.models import WorkReport

    eq1, eq2 = two_turners
    WorkOrderOperation.objects.create(
        work_order=work_order, seq=10, step_type='turning', equipment=eq1)
    response = api.post('/api/v1/production/reports/', {
        'work_order_id': work_order.pk, 'operation_seq': 10,
        'step_type': 'turning', 'good_qty': 10, 'defect_qty': 1,
    }, format='json')
    assert response.status_code == 201
    report = WorkReport.objects.get(work_order_id=work_order.pk)
    day = timezone.localdate(report.created_at)
    assert report.end_time is None
    assert services.allocate_day_output(eq1, day) == (11, 10, 'MEASURED_BY_OPERATION')
    assert services.allocate_day_output(eq2, day)[:2] == (0, 0)
    report.status = 'revoked'
    report.save(update_fields=['status'])
    assert services.allocate_day_output(eq1, day)[:2] == (0, 0)


def test_report_uses_completion_day_once_across_midnight(machine, work_order):
    from apps.planning.models import WorkOrderOperation
    from apps.production.models import WorkReport

    WorkOrderOperation.objects.create(
        work_order=work_order, seq=10, step_type='turning', equipment=machine)
    day = timezone.localdate() - timedelta(days=2)
    midnight = timezone.make_aware(datetime.combine(day + timedelta(days=1), time.min))
    late = mk_report(work_order, 10, 7, 2, day)
    missing = mk_report(work_order, 10, 4, 1, day)
    WorkReport.objects.filter(pk=late.pk).update(created_at=midnight)
    WorkReport.objects.filter(pk=missing.pk).update(created_at=midnight, end_time=None)
    assert services.allocate_day_output(machine, day)[:2] == (9, 7)
    assert services.allocate_day_output(machine, day + timedelta(days=1))[:2] == (5, 4)
    WorkReport.objects.filter(pk=missing.pk).update(is_active=False)
    assert services.allocate_day_output(machine, day + timedelta(days=1))[:2] == (0, 0)


def test_equipment_free_operation_never_allocates_to_machine(machine, work_order):
    from apps.planning.models import WorkOrderOperation

    WorkOrderOperation.objects.create(
        work_order=work_order, seq=10, step_type='turning', is_equipment_free=True)
    day = timezone.localdate() - timedelta(days=1)
    mk_report(work_order, 10, 4, 0, day)
    assert services.allocate_day_output(machine, day)[:2] == (0, 0)


def test_demo_report_keeps_its_own_device_and_yields_to_actual(two_turners, work_order):
    from apps.planning.models import WorkOrderOperation
    from apps.production.models import WorkReport

    eq1, eq2 = two_turners
    day = timezone.localdate() - timedelta(days=1)
    for eq in two_turners:
        mk_log(eq, EquipmentRunStatus.RUN, 0, 60)
    WorkReport.objects.create(
        code=f'DEMO-OEE-{day:%Y%m%d}-{eq1.code}', step_type='turning',
        good_qty=15, defect_qty=1, end_time=timezone.make_aware(datetime.combine(day, time(10))))
    assert services.allocate_day_output(eq1, day) == (16, 15, 'DEMO_SEED')
    assert services.allocate_day_output(eq2, day)[:2] == (0, 0)
    WorkOrderOperation.objects.create(
        work_order=work_order, seq=10, step_type='turning', equipment=eq1)
    mk_report(work_order, 10, 8, 0, day)
    assert services.allocate_day_output(eq1, day) == (8, 8, 'MEASURED_BY_OPERATION')


def test_summary_and_detail_agree_on_strict_threshold_and_source(machine):
    from apps.equipment.serializers import OeeRecordSerializer

    day = timezone.localdate()
    for offset, qty in enumerate(('20.002', '25.000', '20.000')):
        stat_date = day - timedelta(days=offset)
        mk_log(machine, EquipmentRunStatus.RUN, 0, 60,
               base=timezone.make_aware(datetime.combine(stat_date, time.min)))
        services.build_oee_record(machine, stat_date, output_qty=Decimal(qty), good_qty=20)
    summary = services.oee_summary(day, days=3)
    assert summary['performance_over_1_count'] == 2  # 两条超限日记录
    assert summary['equipment_count'] == 1
    for row in summary['rows']:
        rec = OeeRecord.objects.get(equipment=machine, stat_date=row['stat_date'])
        detail = OeeRecordSerializer(rec).data
        assert row['qty_source_label'] == detail['qty_source_label'] == '手工录入'
        assert row['performance_over_1'] == detail['performance_over_1'] == (rec.performance > 1)
        assert row['warnings'] == detail['warnings']
        assert ('PERFORMANCE_OVER_1' in row['warnings']) == (rec.performance > 1)
