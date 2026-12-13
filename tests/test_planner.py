from datetime import date
from types import SimpleNamespace
import pytest
from algorithms import planner
from core.trip_context import TripContext

@pytest.fixture
def setup(monkeypatch):
    d=date(2026,12,5)
    t=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'A':'must','B':'optional'},food_budget=500)
    calls=[]
    def search(name):
        def f(t,**kw):
            calls.append(name)
            return dict(alternatives=[],attempts=0)
        return f
    monkeypatch.setattr(planner,'reduce_activities',search('reduction'))
    monkeypatch.setattr(planner,'relax_constraints',search('relaxation'))
    monkeypatch.setattr(planner,'validate',lambda *a,**kw: {'valid':True})
    return t,calls

def result(status,ids=()):
    return dict(status=status,visits=[SimpleNamespace(activity_id=a) for a in ids],validation={'valid':True})

def run(t):
    return planner.plan(t,catalogue=({},),matrices={})

@pytest.mark.parametrize('status,ids,expected,calls_expected',[
 ('OPTIMAL',['A','B'],'complete',[]),
 ('FEASIBLE',['A'],'no_validated_alternative',['reduction','relaxation']),
 ('INFEASIBLE',[],'no_validated_alternative',['relaxation']),
 ('UNKNOWN',[],'undetermined',[]),
 ('INVALID_INPUT',[],'invalid_input',[]),
 ('MODEL_INVALID',[],'model_invalid',[]),
])
def test_dispatch(setup,monkeypatch,status,ids,expected,calls_expected):
    t,calls=setup
    monkeypatch.setattr(planner,'generate',lambda *a,**kw:result(status,ids))
    assert run(t)['status']==expected and calls==calls_expected

def test_alternatives(setup,monkeypatch):
    t,_=setup; before=t.model_dump()
    monkeypatch.setattr(planner,'generate',lambda *a,**kw:result('FEASIBLE',['A']))
    c=t.model_copy(update={'selected':{'A':'must'}})
    a=dict(trip=c,result=result('OPTIMAL',['A']),validation={'valid':True})
    monkeypatch.setattr(planner,'reduce_activities',lambda *a_,**kw:dict(alternatives=[a,a]))
    r=run(t)
    assert r['status']=='alternatives_found' and len(r['alternatives'])==1
    assert r['requires_approval'] and r['alternatives'][0]['rank']==1 and t.model_dump()==before

def test_revalidation(setup,monkeypatch):
    t,_=setup
    monkeypatch.setattr(planner,'generate',lambda *a,**kw:result('FEASIBLE',['A']))
    c=t.model_copy(update={'selected':{'A':'must'}})
    a=dict(trip=c,result=result('OPTIMAL',['A']),validation={'valid':True})
    monkeypatch.setattr(planner,'reduce_activities',lambda *a_,**kw:dict(alternatives=[a]))
    monkeypatch.setattr(planner,'validate',lambda trip,*a,**kw:dict(valid=trip==t))
    assert not run(t)['alternatives']

def test_original_validation_failure(setup,monkeypatch):
    t,calls=setup
    monkeypatch.setattr(planner,'generate',lambda *a,**kw:result('OPTIMAL',['A','B']))
    monkeypatch.setattr(planner,'validate',lambda *a,**kw:dict(valid=False))
    assert run(t)['status']=='validation_failed' and not calls

def test_limits(setup):
    with pytest.raises(ValueError): planner.plan(setup[0],max_attempts=0)
