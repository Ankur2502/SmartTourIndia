from datetime import date
from core.city_registry import registered_cities
from core.data_loader import load_city
from core.discovery import load_discovery
from core.temporal import feasible_starts
from core.trip_context import TripContext
from algorithms.greedy import generate
from services.food_recommender import recommend

def test_ayodhya_catalogue():
    assert registered_cities()['ayodhya']['name']=='Ayodhya'
    l,a,h,e,o=load_city('ayodhya')
    assert len(l)==10 and len(a)==14 and len(o)==2
    assert set(load_discovery('ayodhya')[0])==set(a)
    for city in ('jaipur','varanasi'):
        assert not set(a)&set(load_city(city)[1])

def test_ayodhya_split_window():
    _,a,h,e,_=load_city('ayodhya')
    starts=feasible_starts(a['YV01'],'YL01',date(2026,12,12),h,e)
    assert starts==[(420,570),(840,1080)]

def test_ayodhya_event():
    _,a,h,e,_=load_city('ayodhya')
    assert feasible_starts(a['YE01'],'YL07',date(2026,12,12),h,e)==[(1065,1065)]

def test_ayodhya_food():
    c=load_city('ayodhya')
    rows=recommend(date(2026,12,12),'YL09',(420,660),80,diet='vegetarian',meal='breakfast',catalogue=c)
    assert rows and all(r['food_id']=='YF01' and r['estimated_cost_inr']==80 for r in rows)
    assert not recommend(date(2026,12,12),'YL09',(420,660),79,meal='breakfast',catalogue=c)

def test_ayodhya_mixed_itinerary():
    t=TripContext(city='ayodhya',arrival_date=date(2026,12,12),departure_date=date(2026,12,12),arrival_minute=420,departure_minute=1200,daily={'start':420,'end':1200},hotel_id='YL09',selected={'YF01':'must','YV01':'must','YV02':'must'},food_budget=80,diet='vegetarian')
    r=generate(t)
    assert r['validation']['valid'],r['validation']
    assert {v.activity_id for v in r['visits']}==set(t.selected)
    assert r['validation']['food_cost_inr']==80
