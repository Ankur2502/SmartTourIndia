from datetime import date,timedelta
from types import SimpleNamespace
import pytest
from core.trip_context import TripContext
from algorithms.alternative_ranking import rank_alternatives

@pytest.fixture
def trip():
    d=date(2026,12,5)
    return TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'A':'must','B':'preferred','C':'optional'},food_budget=500)

def alt(t,travel=20,valid=True):
    return dict(trip=t,result=dict(status='OPTIMAL',visits=[SimpleNamespace(activity_id=a) for a in t.selected],validation={'valid':True},travel_minutes=travel),validation={'valid':valid})

def test_priority(trip):
    a=alt(trip.model_copy(update={'selected':{'A':'must','C':'optional'}}))
    b=alt(trip.model_copy(update={'selected':{'A':'must','B':'preferred'}}))
    assert rank_alternatives(trip,[a,b])[0]['trip']==b['trip']

def test_mandatory(trip):
    assert not rank_alternatives(trip,[alt(trip.model_copy(update={'selected':{'B':'preferred'}}))])

def test_invalid(trip):
    assert not rank_alternatives(trip,[alt(trip,valid=False)])

def test_diet(trip):
    assert not rank_alternatives(trip,[alt(trip.model_copy(update={'diet':'vegan'}))])

def test_budget(trip):
    assert rank_alternatives(trip,[alt(trip.model_copy(update={'food_budget':700})),alt(trip)])[0]['trip']==trip

def test_days(trip):
    assert rank_alternatives(trip,[alt(trip.model_copy(update={'departure_date':trip.departure_date+timedelta(days=1)})),alt(trip)])[0]['trip']==trip

def test_travel(trip):
    assert rank_alternatives(trip,[alt(trip,40),alt(trip,10)])[0]['ranking_metrics']['travel_minutes']==10

def test_no_mutation(trip):
    a=alt(trip); before=trip.model_dump(); r=rank_alternatives(trip,[a]); assert 'rank' not in a and trip.model_dump()==before and r[0]['requires_approval']

def test_coverage(trip):
    a=alt(trip.model_copy(update={'selected':{'A':'must','B':'preferred'}})); assert rank_alternatives(trip,[a])[0]['ranking_metrics']['weighted_coverage']==13/14

def test_empty(trip):
    assert rank_alternatives(trip,[])==[]
