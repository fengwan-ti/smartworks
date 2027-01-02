# -*- coding: utf-8 -*-
"""逐道工序选择说明接口测试。"""
from .test_schedule import PLANS, RUN, ScheduleFixture


class PlanExplainTests(ScheduleFixture):
    def _run(self):
        resp = self.client.post(RUN, {
            'mps_id': self.mps.id, 'start_at': '2026-11-16T08:00:00+08:00',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        return resp.data['id']

    def test_explanations_shape(self):
        plan_id = self._run()
        resp = self.client.get(f'{PLANS}{plan_id}/explanations/')
        self.assertEqual(resp.status_code, 200, resp.data)
        data = resp.data
        self.assertEqual(data['plan'], plan_id)
        self.assertIn('explanations', data)
        rows = data['explanations']
        self.assertEqual(len(rows), 2)

        free = [r for r in rows if r['is_equipment_free']][0]
        self.assertIn('不占用设备', free['reason'])
        self.assertEqual(free['equipment_code'], '')

        rough = [r for r in rows if not r['is_equipment_free']][0]
        self.assertEqual(rough['equipment_code'], 'EQ-CNC-01')
        self.assertGreaterEqual(rough['candidate_count'], 1)
        self.assertIn('唯一', rough['reason'])   # 只有一个候选设备
        self.assertEqual(len(rough['candidates']), rough['candidate_count'])
        self.assertTrue(rough['candidates'][0]['chosen'])
        # 解释字段齐全，前端表格直接可用
        for key in ('work_order', 'seq', 'step_label', 'start', 'end',
                    'changeover_minutes', 'notes'):
            self.assertIn(key, rough)

    def test_explanations_requires_plan(self):
        resp = self.client.get(f'{PLANS}999999/explanations/')
        self.assertEqual(resp.status_code, 404)
