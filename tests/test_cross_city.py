from experiments.cross_city import scenarios, run, CITIES
from core.data_loader import load_city

def test_scope():
    cases=list(scenarios()); assert len(cases)==24
    assert {c for c,n,t in cases}==set(CITIES)
    assert len({(c,n) for c,n,t in cases})==24

def test_catalogue_isolation():
    for c,n,t in scenarios():
        locations,activities,*_=load_city(c)
        assert t.city==c and t.hotel_id in locations and set(t.selected)<=set(activities)

def test_mixed():
    for c,n,t in scenarios():
        if n=='mixed':
            activities=load_city(c)[1]; kinds={activities[a].kind for a in t.selected}
            assert {'food','sightseeing'}<=kinds
            assert ('event' in kinds)==(c!='agra')

def test_greedy_runs():
    rows=run(('greedy',),1,1)
    assert len(rows)==24
    assert all(r['violations']==0 for r in rows if r['valid'])
    assert all(r['coverage_pct'] is None for r in rows if not r['valid'])
