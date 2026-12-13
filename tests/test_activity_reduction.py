from datetime import date
from types import SimpleNamespace
import pytest
from core.trip_context import TripContext
from algorithms import activity_reduction as ar

@pytest.fixture
def trip():
    d=date(2026,12,5)
    return TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'A':'must','B':'preferred','C':'optional'},food_budget=500)

@pytest.fixture
def fake(monkeypatch):
    calls=[]
    def solve(t,**kw):
        calls.append(t)
        ids=list(t.selected)
        if len(ids)==3: ids.remove('C')
        return dict(status='OPTIMAL',visits=[SimpleNamespace(activity_id=a) for a in ids],validation={'valid':True})
    monkeypatch.setattr(ar,'generate',solve)
    monkeypatch.setattr(ar,'validate',lambda *a,**kw:{'valid':True})
    return calls

def run(trip,**kw):
    return ar.reduce_activities(trip,catalogue=({},),matrices={},**kw)

def test_priority(trip,fake):
    r=run(trip)
    assert r['alternatives'][0]['removed']==['C']

def test_mandatory_and_unchanged(trip,fake):
    r=run(trip)
    assert all('A' in t.selected for t in fake)
    assert len(trip.selected)==3
    assert all(a['trip'].food_budget==trip.food_budget for a in r['alternatives'])

def test_limit(trip,fake):
    r=run(trip,max_attempts=1)
    assert r['attempts']==1 and not r['search_exhausted']

def test_independent_validation(trip,fake,monkeypatch):
    monkeypatch.setattr(ar,'validate',lambda *a,**kw:{'valid':False})
    assert not run(trip)['alternatives']

@pytest.mark.parametrize('status',['INFEASIBLE','UNKNOWN','MODEL_INVALID'])
def test_no_reduction_for_failure(trip,monkeypatch,status):
    monkeypatch.setattr(ar,'generate',lambda *a,**kw:dict(status=status,visits=[],validation=None))
    assert run(trip)['attempts']==0

def test_complete(trip,fake):
    trip.selected.pop('C')
    assert run(trip)['status']=='complete'
