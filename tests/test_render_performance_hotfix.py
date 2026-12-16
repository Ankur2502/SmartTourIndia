"""Regression checks for the resource-safe generation hotfix."""
import json
import unittest
from unittest.mock import patch
from starlette.responses import JSONResponse

from algorithms.greedy import generate
from backend import isolation
from core.data_loader import load_city
from core.trip_context import TripContext
from core.validator import validate
from scripts.cloud_comprehensive_stress import complex_trip, trip, memory
from services.routing import build_matrices


def candidate(status='complete'):
    return JSONResponse({'status':status,'validation':{'valid':True},
                         'diagnosis':{'validated':True,'missing_mandatory':[]},
                         'metrics':{'weighted_coverage':41},'warnings':[],
                         'itinerary':[]})


class RenderPerformanceHotfixTests(unittest.TestCase):
    def test_large_budget_and_complete_result(self):
        body=json.dumps(complex_trip()).encode()
        with patch.object(isolation.time,'monotonic',return_value=100), patch.object(isolation,'_execute',return_value=candidate()) as worker:
            result=isolation.execute('/api/v1/itineraries/generate','',body)
        worker.assert_called_once()
        self.assertEqual(worker.call_args.kwargs['deadline'],160)
        self.assertEqual(worker.call_args.kwargs['mode'],'greedy')
        self.assertEqual(json.loads(result.body)['metrics']['optimization_method'],'adaptive_heuristic')

    def test_large_resource_rejection_does_not_start_solver(self):
        body=json.dumps(complex_trip()).encode()
        with patch.object(isolation,'_execute',return_value=isolation.unavailable('deadline')) as worker:
            response=isolation.execute('/api/v1/itineraries/generate','',body)
        worker.assert_called_once()
        self.assertEqual(response.status_code,503)
        self.assertEqual(json.loads(response.body)['detail'],'deadline')

    def test_invalid_input_preserved(self):
        with patch.object(isolation,'_execute',return_value=JSONResponse({'detail':'invalid'},status_code=422)) as worker:
            response=isolation.execute('/api/v1/itineraries/generate','',json.dumps(complex_trip()).encode())
        worker.assert_called_once()
        self.assertEqual(response.status_code,422)

    def test_normal_budget_and_fallback_retained(self):
        body=json.dumps(trip()).encode()
        with patch.object(isolation.time,'monotonic',return_value=100), patch.object(isolation,'_execute',side_effect=[candidate('partial'),isolation.unavailable('memory')]) as worker:
            response=isolation.execute('/api/v1/itineraries/generate','',body)
        self.assertEqual(worker.call_args_list[0].kwargs['deadline'],125)
        self.assertEqual(worker.call_count,2)
        self.assertEqual(json.loads(response.body)['metrics']['optimization_method'],'greedy_fallback')

    def test_large_partial_still_attempts_original_solver(self):
        body=json.dumps(complex_trip()).encode()
        with patch.object(isolation,'_execute',side_effect=[candidate('partial'),isolation.unavailable('memory')]) as worker:
            response=isolation.execute('/api/v1/itineraries/generate','',body)
        self.assertEqual(worker.call_count,2)
        self.assertEqual(json.loads(response.body)['status'],'partial')

    def test_seven_day_coverage_and_comfort_validity(self):
        ctx=TripContext.model_validate(complex_trip())
        catalogue=load_city(ctx.city)
        matrix=build_matrices(catalogue[0],ctx.mode)
        result=generate(ctx,catalogue,matrix)
        report=validate(ctx,result['visits'],catalogue,matrix)
        self.assertTrue(report['valid'],report)
        self.assertTrue(set(ctx.selected)<={v.activity_id for v in result['visits']})
        self.assertEqual(len(ctx.days()),7)
        self.assertEqual(report['food_cost_inr'],3500)
        self.assertEqual(result['validation'],report)
        # A different trip's configuration must not reuse cached meal/rest facts.
        changed=ctx.model_copy(update={'food_budget':100})
        self.assertIn('food_budget',{e['code'] for e in validate(changed,result['visits'],catalogue,matrix)['errors']})
        self.assertTrue(validate(ctx,result['visits'],catalogue,matrix)['valid'])

    def test_duplicate_and_missing_must_still_rejected(self):
        ctx=TripContext.model_validate(trip())
        cat=load_city(ctx.city); matrix=build_matrices(cat[0],ctx.mode)
        rows=generate(ctx,cat,matrix)['visits']
        damaged=[v for v in rows if v.activity_id!='V01']
        damaged.append(damaged[0])
        errors={e['code'] for e in validate(ctx,damaged,cat,matrix)['errors']}
        self.assertTrue({'duplicate','missing_must'}<=errors)

    def test_low_cpu_memory_check(self):
        from scripts import cloud_comprehensive_stress as probe
        mib=1024*1024
        state={'State':{'Running':True,'OOMKilled':False},'RestartCount':0,
               'HostConfig':{'Memory':512*mib,'MemorySwap':512*mib,'NanoCpus':100000000}}
        counters=f'{50*mib}\n{150*mib}\n{512*mib}\n0\noom 0\noom_kill 0\n'
        with patch.object(probe,'docker',side_effect=[json.dumps([state]),counters]):
            self.assertEqual(memory(100000000)['cumulative_peak_mib'],150)


if __name__=='__main__':
    unittest.main()
