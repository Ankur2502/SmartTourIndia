from datetime import date
import pytest
from core.data_loader import load_city
from core.temporal import feasible_starts, preference_score
from core.models import TimeWindow

@pytest.fixture
def catalog():
    return load_city()

def test_season(catalog):
    _,a,h,e,_=catalog
    food=next(x for x in a.values() if 'malaiyo' in x.name.lower())
    assert not feasible_starts(food,food.location_ids[0],date(2026,7,1),h,e)

def test_fixed_event(catalog):
    _,a,h,e,_=catalog
    event=a['E01']; d=date(2026,12,4)
    t=e['E01']['demo_start_by_month']['12']-e['E01']['arrival_buffer']
    assert feasible_starts(event,event.location_ids[0],d,h,e)==[(t,t)]

def test_closed_day(catalog):
    _,a,h,e,_=catalog
    x=a['V12']; l=x.location_ids[0]; h[l]['friday']=[]
    assert feasible_starts(x,l,date(2026,12,4),h,e)==[]

def test_daily_bounds(catalog):
    _,a,h,e,_=catalog
    x=a['V02']; l=x.location_ids[0]
    assert feasible_starts(x,l,date(2026,12,4),h,e,(600,690))==[(600,600)]

def test_preference(catalog):
    _,a,_,_,_=catalog
    assert preference_score(a['V02'],600,60,[TimeWindow(start=630,end=690)])==0.5

def test_invalid_duration(catalog):
    _,a,h,e,_=catalog
    x=a['V02']
    with pytest.raises(ValueError): feasible_starts(x,x.location_ids[0],date(2026,12,4),h,e,duration=0)
