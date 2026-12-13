from datetime import date,timedelta
from types import SimpleNamespace
import pytest
from core.trip_context import TripContext
from algorithms import constraint_relaxation as cr

@pytest.fixture
def trip():
    d=date(2026,12,5)
    return TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'A':'must','B':'optional'},food_budget=500,diet='vegan',allergies=['milk'],comfort={'enabled':True})

@pytest.fixture
def fake(monkeypatch,trip):
    def solve(t,**kw):
        if t==trip: return dict(status='INFEASIBLE',visits=[],validation=None)
        return dict(status='OPTIMAL',visits=[SimpleNamespace(activity_id=a) for a in t.selected],validation={'valid':True})
    monkeypatch.setattr(cr,'generate',solve)
    monkeypatch.setattr(cr,'validate',lambda *a,**kw:{'valid':True})

def run(trip,**kw):
    return cr.relax_constraints(trip,catalogue=({},),matrices={},**kw)

def test_protected(trip):
    before=trip.model_dump()
    for _,t in cr.candidates(trip):
        assert t.selected==trip.selected and t.diet==trip.diet and t.allergies==trip.allergies
        assert t.comfort==trip.comfort
    assert trip.model_dump()==before

def test_strategies(trip):
    assert {s for s,t in cr.candidates(trip)}=={'daily_hours','trip_extension','shortening','pace','food_budget'}

def test_seven_days(trip):
    trip.departure_date=trip.arrival_date+timedelta(days=6)
    assert all(len(t.days())<=7 for _,t in cr.candidates(trip))

def test_alternatives(trip,fake):
    r=run(trip)
    assert len(r['alternatives'])==3 and r['status']=='alternatives_found'
    assert all(a['requires_approval'] and a['changes'] for a in r['alternatives'])

def test_limit(trip,fake):
    assert run(trip,max_attempts=1)['attempts']==1

def test_validation(trip,fake,monkeypatch):
    monkeypatch.setattr(cr,'validate',lambda *a,**kw:{'valid':False})
    assert not run(trip)['alternatives']

@pytest.mark.parametrize('status',['UNKNOWN','MODEL_INVALID'])
def test_uncertainty(trip,monkeypatch,status):
    monkeypatch.setattr(cr,'generate',lambda *a,**kw:dict(status=status,visits=[],validation=None))
    assert run(trip)['attempts']==0

def test_complete(trip,monkeypatch):
    monkeypatch.setattr(cr,'generate',lambda *a,**kw:dict(status='OPTIMAL',visits=[SimpleNamespace(activity_id=a) for a in trip.selected],validation={'valid':True}))
    assert run(trip)['attempts']==0

def test_partial(trip,fake,monkeypatch):
    original=cr.generate
    monkeypatch.setattr(cr,'generate',lambda t,**kw:dict(status='FEASIBLE',visits=[SimpleNamespace(activity_id='A')],validation={'valid':True}) if t==trip else original(t,**kw))
    assert run(trip)['alternatives']
