from test_greedy import trip
from algorithms.greedy import generate

def test_meals():
    t=trip(selected={},comfort={'enabled':True},food_budget=500)
    r=generate(t); assert r['validation']['valid']; assert len(r['visits'])==3

def test_budget():
    r=generate(trip(selected={},comfort={'enabled':True},food_budget=0)); assert r['status']=='heuristic_incomplete_or_invalid'

def test_workload():
    r=generate(trip(selected={'V01':'must'},comfort={'enabled':True,'enforce_workload':True,'max_active_minutes':1,'meals':{}})); assert not r['validation']['valid']; assert not r['visits']

def test_local_meal():
    r=generate(trip(selected={'F01':'preferred'},comfort={'enabled':True},food_budget=500)); assert r['validation']['valid']; assert 'F01' in {v.activity_id for v in r['visits']}; assert not any(v.activity_id.endswith(':breakfast') for v in r['visits'])

def test_rest_limit():
    r=generate(trip(selected={'V01':'must'},comfort={'enabled':True,'enforce_rest':True,'max_continuous_minutes':1,'meals':{}})); assert not r['validation']['valid']; assert not r['visits']

def test_determinism():
    t=trip(selected={},comfort={'enabled':True}); assert generate(t)==generate(t)
