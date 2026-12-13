from datetime import date
import pytest
from core.trip_context import TripContext, Visit
from core.data_loader import load_city
from algorithms.free_time import detect_free_time

D = date(2026,12,7)

def setup(**kw):
    args=dict(arrival_date=D, departure_date=D, arrival_minute=480,
              departure_minute=720, daily={'start':360,'end':900},
              hotel_id='L12', selected={}, food_budget=500)
    args.update(kw)
    t=TripContext(**args)
    cat=load_city()
    m={'mode':t.mode,'minutes':{a:{b:0 if a==b else 20 for b in cat[0]} for a in cat[0]}}
    return t,cat,m

def test_empty_day_clipped():
    t,c,m=setup()
    s=detect_free_time(t,[],c,m)[0]
    assert (s.start,s.end,s.slack_minutes)==(480,720,240)

def test_transfer_reserved():
    t,c,m=setup(departure_location='L01')
    s=detect_free_time(t,[],c,m)[0]
    assert (s.origin,s.destination,s.direct_travel_minutes,s.slack_minutes)==('L12','L01',20,220)

def test_threshold():
    t,c,m=setup()
    assert not detect_free_time(t,[],c,m,min_minutes=241)
    assert len(detect_free_time(t,[],c,m,min_minutes=240))==1

def test_invalid_itinerary_rejected():
    t,c,m=setup(selected={'V01':'must'})
    with pytest.raises(ValueError,match='Invalid itinerary'):
        detect_free_time(t,[],c,m)

def test_visit_boundaries():
    t,c,m=setup(selected={'V01':'must'},departure_minute=900)
    duration=c[1]['V01'].recommended_duration
    v=Visit(activity_id='V01',location_id='L01',day=D,start=600,end=600+duration)
    slots=detect_free_time(t,[v],c,m)
    assert slots[0].slack_minutes==100
    assert slots[0].next_activity=='V01'
    assert slots[-1].previous_activity=='V01'
    assert slots[-1].slack_minutes==900-v.end-20

def test_invalid_threshold():
    t,c,m=setup()
    with pytest.raises(ValueError): detect_free_time(t,[],c,m,min_minutes=0)
