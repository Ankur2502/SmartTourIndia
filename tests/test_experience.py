import pytest
pytest.importorskip('ortools')
from algorithms.optimizer import generate
from test_greedy import trip
from core.data_loader import load_city
from core.temporal import preference_score

def test_v2_valid():
    r=generate(trip(),experience=True)
    assert r['status'] in ('OPTIMAL','FEASIBLE') and r['validation']['valid']

def test_v2_score():
    r=generate(trip(),experience=True)
    _, acts, *_=load_city()
    assert r['experience_points']==sum(round(100*preference_score(acts[v.activity_id],v.start,v.end-v.start)) for v in r['visits'])

def test_v2_coverage_and_preference():
    t=trip(selected={'V03':'must'})
    a=generate(t); b=generate(t,experience=True)
    assert a['status']==b['status']=='OPTIMAL'
    assert a['weighted_coverage']==b['weighted_coverage']
    assert b['experience_points']>=a['experience_points']

def test_v2_budget():
    assert 'F01' in generate(trip(food_budget=0),experience=True)['omitted']

def test_v2_infeasible():
    assert generate(trip(departure_minute=370),experience=True)['status']=='INFEASIBLE'
