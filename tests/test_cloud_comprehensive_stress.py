"""Fast tests of cloud stress fixtures and assertions; no Docker needed."""
import copy
import json
import unittest
from unittest.mock import patch

from algorithms.greedy import generate
from algorithms.diagnosis import diagnose
from core.data_loader import load_city
from core.trip_context import TripContext
from core.validator import validate
from services.routing import build_matrices
from scripts import cloud_comprehensive_stress as probe


def fixture_result(payload):
    t = TripContext.model_validate(payload)
    cat = load_city(t.city)
    matrix = build_matrices(cat[0], t.mode)
    result = generate(t, cat, matrix)
    report = validate(t, result['visits'], cat, matrix)
    result.update(status='HEURISTIC_FEASIBLE',validation=report)
    diagnosis = diagnose(t, result)
    return dict(status=diagnosis['outcome'], diagnosis=diagnosis,
                itinerary=[v.model_dump(mode='json') for v in result['visits']],
                validation=report, routing_source=matrix['source'],
                weather_status='offline_requested')


class CloudStressTests(unittest.TestCase):
    def test_all_city_fixtures_feasible(self):
        cases = list(probe.city_cases())
        self.assertEqual(8,len(cases))
        self.assertEqual(set(probe.CITIES),{t['city'] for _,t in cases})
        for name,payload in cases:
            with self.subTest(case=name):
                result = fixture_result(payload)
                self.assertEqual(probe.check_plan(payload,result)['covered'],len(payload['selected']))

    def test_mixed_fixtures_cover_food_and_events(self):
        for name,payload in probe.city_cases():
            if not name.endswith('_walking_mixed'):
                continue
            cat = load_city(payload['city'])[1]
            kinds = {cat[a].kind for a in payload['selected']}
            self.assertEqual(payload['mode'],'walking')
            self.assertTrue({'food','sightseeing'} <= kinds)
            self.assertEqual('event' in kinds,payload['city'] != 'agra')

    def test_false_validator_success_is_rejected(self):
        payload = probe.trip()
        result = fixture_result(payload)
        result['itinerary'] = [v for v in result['itinerary'] if v['activity_id'] != 'V01']
        with self.assertRaisesRegex(AssertionError,'Independent validator'):
            probe.check_plan(payload,result)

    def test_wrong_diagnosis_is_rejected(self):
        payload = probe.trip()
        result = fixture_result(payload)
        result['diagnosis']['coverage_fraction'] = 0
        with self.assertRaisesRegex(AssertionError,'Coverage fraction'):
            probe.check_plan(payload,result)

    def test_wrong_workload_is_rejected(self):
        payload = probe.trip()
        result = fixture_result(payload)
        result['validation']['daily_active_minutes'] = {}
        with self.assertRaisesRegex(AssertionError,'Workload'):
            probe.check_plan(payload,result)

    def test_limits_and_oom_evidence(self):
        state = {'State':{'Running':True,'OOMKilled':False},'RestartCount':0,
                 'HostConfig':{'Memory':512*probe.MIB,'MemorySwap':512*probe.MIB,'NanoCpus':500000000}}
        counters = f'{50*probe.MIB}\n{300*probe.MIB}\n{512*probe.MIB}\n0\noom 0\noom_kill 0\n'
        with patch.object(probe,'docker',side_effect=[json.dumps([state]),counters]):
            self.assertEqual(probe.memory()['cumulative_peak_mib'],300)
        with patch.object(probe,'docker',side_effect=[json.dumps([state]),counters.replace('oom_kill 0','oom_kill 1')]):
            with self.assertRaisesRegex(AssertionError,'OOM event'):
                probe.memory()
        bad = copy.deepcopy(state)
        bad['HostConfig']['MemorySwap'] *= 2
        with patch.object(probe,'docker',return_value=json.dumps([bad])):
            with self.assertRaisesRegex(AssertionError,'resource limits'):
                probe.memory()

    def test_structured_errors_are_required(self):
        with patch.object(probe,'request',return_value=(422,{'detail':'bad'}, {}, 0.1)):
            with self.assertRaisesRegex(AssertionError,'structured error'):
                probe.expected_error('/example',{},422)
        with patch.object(probe,'request',return_value=(422,{'detail':'bad','error':{'status':422,'code':'invalid_request'}},{},0.1)):
            self.assertEqual(probe.expected_error('/example',{},422)['http_status'],422)

    def test_seven_day_fixture(self):
        t = TripContext.model_validate(probe.complex_trip())
        self.assertEqual(len(t.days()),7)
        self.assertEqual(len(t.selected),15)
        self.assertTrue(t.comfort.enabled and t.comfort.enforce_rest and t.comfort.enforce_workload)


if __name__ == '__main__':
    unittest.main()
