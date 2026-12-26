"""演示重建不能破坏业务流水、快照或报工，也不能改变真实报工的分摊。"""
from datetime import timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.equipment import services
from apps.equipment.models import Equipment, EquipmentCapability, EquipmentStatusLog, OeeRecord
from apps.production.models import WorkReport


@pytest.fixture
def sample(db):
    eq = Equipment.objects.create(code='EQ-OEE-LONG-NAME-001', name='演示设备')
    EquipmentCapability.objects.create(
        equipment=eq, step_type='turning', capacity_per_hour=Decimal('20'))
    day = timezone.localdate() - timedelta(days=1)
    return eq, day, services._day_window(day)[0]


def seed(eq, reset):
    out = StringIO()
    call_command('seed_w7_oee', equipment=eq.code, days=2, seed=20261214,
                 reset=reset, stdout=out)
    return out.getvalue()


@pytest.mark.parametrize('reset', [False, True])
@pytest.mark.parametrize('kind', ['sensor', 'cross_day', 'snapshot', 'code_collision', 'report'])
def test_seed_skips_business_data(sample, reset, kind):
    eq, day, start = sample
    if kind == 'snapshot':
        obj = OeeRecord.objects.create(equipment=eq, stat_date=day,
                                       output_qty=72, qty_source='MANUAL')
    elif kind in ('report', 'code_collision'):
        obj = WorkReport.objects.create(
            code=services.oee_demo_code(eq, day) if kind == 'code_collision' else 'BG0001',
            end_time=start, good_qty=72, step_type='turning')
    else:
        obj = EquipmentStatusLog.objects.create(
            equipment=eq, source='sensor', run_status='run',
            started_at=start - timedelta(hours=int(kind == 'cross_day')),
            ended_at=start + timedelta(hours=1))

    before = obj.__class__.objects.values().get(pk=obj.pk)
    assert f'跳过 {eq.code} {day}' in seed(eq, reset)
    assert obj.__class__.objects.values().get(pk=obj.pk) == before
    if kind != 'snapshot':
        assert not OeeRecord.objects.filter(equipment=eq, stat_date=day).exists()


def test_reseed_and_recompute_match_stored_quantities(sample):
    eq, day, start = sample
    for reset in (False, False, True):
        seed(eq, reset)
        report = WorkReport.objects.get(code=services.oee_demo_code(eq, day))
        record = OeeRecord.objects.get(equipment=eq, stat_date=day)
        assert record.qty_source == 'DEMO_SEED'
        assert record.output_qty == report.good_qty + report.defect_qty
        assert record.good_qty == report.good_qty
        assert record.planned_minutes == 720
        recomputed = services.build_oee_record(eq, day)
        assert recomputed['qty_source'] == 'DEMO_SEED'
        assert Decimal(str(recomputed['output_qty'])) == record.output_qty
        assert Decimal(str(recomputed['oee'])) == record.oee
