from datetime import date
import pytest
from core.trip_context import TripContext, Visit
from core.validator import validate
from core.data_loader import load_city
D=date(2026,12,5)
def trip(**kw):
    return TripContext(**dict(dict(arrival_date=D,departure_date=D,arrival_minute=360,departure_minute=1200,daily={'start':360,'end':1200},hotel_id='L01',selected={'V01':'must'},food_budget=500),**kw))
def visit(a='V01',l='L01',s=360):
    return Visit(activity_id=a,location_id=l,day=D,start=s,end=s+load_city()[1][a].recommended_duration)
def codes(t,v): return {e['code'] for e in validate(t,v)['errors']}
def test_valid(): assert validate(trip(),[visit()])['valid']
def test_missing(): assert 'missing_must' in codes(trip(),[])
def test_duplicate(): assert {'duplicate','overlap'} <= codes(trip(),[visit(),visit()])
def test_closed(): assert 'temporal' in codes(trip(),[visit(s=1200)])
def test_travel(): assert 'travel' in codes(trip(hotel_id='L03'),[visit()])
def test_budget_diet():
    a=load_city()[1]['F01']; v=visit('F01',a.location_ids[0],480)
    assert {'food_budget','dietary'} <= codes(trip(selected={'F01':'must'},food_budget=0,allergies=['milk']),[v])
def test_event():
    a=load_city()[1]['E01']; assert 'temporal' in codes(trip(selected={'E01':'must'}),[visit('E01',a.location_ids[0],480)])
def test_bad_dates():
    with pytest.raises(ValueError): trip(departure_date=date(2026,12,12))
