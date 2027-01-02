# -*- coding: utf-8 -*-
"""AGV 时间窗与充电排队的纯函数测试（不碰数据库）。"""
from apps.logistics import scheduling

SPEED = 1000.0          # mm/s
HANDLING = 120          # 秒

DIST = {
    'A': {'A': 0, 'B': 10000, 'CHG': 2000},
    'B': {'A': 10000, 'B': 0, 'CHG': 2000},
    'CHG': {'A': 2000, 'B': 2000, 'CHG': 0},
}


def _agv(code='AGV-01', node='A', battery=80.0):
    return {'code': code, 'name': code, 'node': node, 'speed': SPEED,
            'capacity_kg': 500, 'battery': battery}


def _task(code='T1', src='A', dst='B'):
    return {'code': code, 'from': src, 'to': dst, 'priority': 3, 'weight': 10}


def test_baseline_no_window_no_charge():
    res = scheduling.plan_multi_agv(
        agvs=[_agv()], tasks=[_task()], dist=DIST, handling_seconds=HANDLING)
    plan = res['plans'][0]
    # 10000/1000 + 120 = 130 秒
    assert plan['elapsed_s'] == 130.0
    assert plan['wait_s'] == 0.0
    assert plan['late_s'] == 0.0
    assert plan['charge_events'] == []
    assert res['time_windows'] is False
    assert res['charging'] is None


def test_time_window_wait_and_late():
    # earliest=1000：到 0 秒就等，等到 1000 再走 → 130 + 1000 = 1130
    res = scheduling.plan_multi_agv(
        agvs=[_agv()], tasks=[_task()], dist=DIST, handling_seconds=HANDLING,
        windows={'T1': {'earliest': 1000, 'latest': 5000}})
    plan = res['plans'][0]
    assert plan['wait_s'] == 1000.0
    assert plan['elapsed_s'] == 1130.0
    assert plan['late_s'] == 0.0
    assert res['time_windows'] is True

    # latest=100：完工 1130 > 100 → late 1030
    res2 = scheduling.plan_multi_agv(
        agvs=[_agv()], tasks=[_task()], dist=DIST, handling_seconds=HANDLING,
        windows={'T1': {'earliest': 1000, 'latest': 100}})
    assert res2['plans'][0]['late_s'] == 1030.0
    assert res2['time_windows'] is True


def test_charge_triggered_when_low_battery():
    charge = {'threshold': 29.5, 'seconds': 1800, 'node': 'CHG',
              'full_range_mm': 500000, 'start_battery': 80.0}
    res = scheduling.plan_multi_agv(
        agvs=[_agv(battery=30.0)], tasks=[_task()], dist=DIST,
        handling_seconds=HANDLING, charge={k: v for k, v in charge.items()
                                           if k != 'start_battery'})
    plan = res['plans'][0]
    assert len(plan['charge_events']) == 1
    ev = plan['charge_events'][0]
    # 先去桩：2000/1000=2 秒到达；充电 1800 秒；再走（空驶 2000+载货 10000）/1000=12 秒 + 装卸 120
    assert ev['arrive_s'] == 2.0
    assert ev['end_s'] == 1802.0
    assert plan['elapsed_s'] == 1934.0
    assert plan['battery_end'] == round(100 - 12000 / 500000 * 100, 1)
    assert res['charging']['node'] == 'CHG'


def test_no_charge_when_battery_enough():
    charge = {'threshold': 10.0, 'seconds': 1800, 'node': 'CHG',
              'full_range_mm': 500000}
    res = scheduling.plan_multi_agv(
        agvs=[_agv(battery=80.0)], tasks=[_task()], dist=DIST,
        handling_seconds=HANDLING, charge=charge)
    plan = res['plans'][0]
    assert plan['charge_events'] == []
    assert plan['elapsed_s'] == 130.0
    assert res['charging']['charger_queue_wait_s'] == 0.0


def test_charge_queue_two_agvs():
    # 两台车同时低电、同时到桩：第二台要等 1800 秒
    charge = {'threshold': 29.5, 'seconds': 1800, 'node': 'CHG',
              'full_range_mm': 500000}
    res = scheduling.plan_multi_agv(
        agvs=[_agv('AGV-01', battery=30.0), _agv('AGV-02', battery=30.0)],
        tasks=[_task('T1'), _task('T2')], dist=DIST,
        handling_seconds=HANDLING, charge=charge, max_iterations=0)
    events = []
    for p in res['plans']:
        for ev in p['charge_events']:
            events.append((p['agv_code'], ev))
    assert len(events) >= 2, '两台车都应触发充电'
    waits = [ev['queue_wait_s'] for _, ev in events]
    assert max(waits) == 1800.0, waits
    assert res['charging']['charger_queue_wait_s'] == 1800.0
    # 排队等待计入了第二台车的工期
    delayed = [p for p in res['plans'] if p['charge_events']
               and p['charge_events'][0]['queue_wait_s'] == 1800.0]
    assert delayed and delayed[0]['elapsed_s'] > 1900.0


def test_cpsat_is_skipped_when_windows_or_charge():
    # 带时间窗时不走 CP-SAT 分支，结果里应登记 time_windows=True
    res = scheduling.plan_multi_agv(
        agvs=[_agv()], tasks=[_task()], dist=DIST, handling_seconds=HANDLING,
        solver='cpsat', windows={'T1': {'earliest': 500}})
    assert res['time_windows'] is True
    assert res['plans'][0]['wait_s'] == 500.0
