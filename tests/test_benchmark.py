from experiments.benchmark import scenarios, run, measure
from core.data_loader import load_city
from services.routing import build_matrices

def test_scenarios():
    cases=scenarios(); assert len(cases)==6; assert len({n for n,t in cases})==6
    assert any(t.comfort.enabled for n,t in cases)

def test_greedy_benchmark():
    rows=run(('greedy',)); assert len(rows)==6
    assert any(r['valid'] for r in rows)
    assert all(r['runtime_seconds']>=0 for r in rows)
    assert all(0<=r['coverage_pct']<=100 for r in rows if r['valid'])

def test_unknown_not_success():
    _,t=scenarios()[0]; c=load_city(t.city); m=build_matrices(c[0],t.mode)
    r=measure(t,{'status':'UNKNOWN','visits':[],'validation':None},c,m)
    assert not r['valid'] and r['coverage_pct'] is None and r['travel_minutes'] is None
