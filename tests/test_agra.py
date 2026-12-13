from datetime import date
from core.city_registry import registered_cities
from core.data_loader import load_city
from core.discovery import load_discovery
from core.temporal import feasible_starts
from core.trip_context import TripContext
from algorithms.greedy import generate
from services.food_recommender import recommend

def test_agra_catalogue():
    assert registered_cities()['agra']['name']=='Agra'
    l,a,h,e,o=load_city('agra')
    assert len(l)==12 and len(a)==15 and len(o)==2
    assert set(load_discovery('agra')[0])==set(a)
    for city in ('jaipur','varanasi'):
        assert not set(a)&set(load_city(city)[1])

def test_agra_friday_closure():
    _,a,h,e,_=load_city('agra')
    assert not feasible_starts(a['AV01'],'AL01',date(2026,12,11),h,e)
    assert feasible_starts(a['AV01'],'AL01',date(2026,12,12),h,e)

def test_agra_food():
    c=load_city('agra')
    rows=recommend(date(2026,12,12),'AL11',(420,660),80,diet='vegetarian',meal='breakfast',catalogue=c)
    assert rows and all(r['food_id']=='AF01' and r['estimated_cost_inr']==80 for r in rows)
    assert not recommend(date(2026,12,12),'AL11',(420,660),79,meal='breakfast',catalogue=c)

def test_agra_mixed_itinerary():
    t=TripContext(city='agra',arrival_date=date(2026,12,12),departure_date=date(2026,12,12),arrival_minute=420,departure_minute=1200,daily={'start':420,'end':1200},hotel_id='AL11',selected={'AF01':'must','AV01':'must','AV02':'must'},food_budget=80,diet='vegetarian')
    r=generate(t)
    assert r['validation']['valid'],r['validation']
    assert {v.activity_id for v in r['visits']}==set(t.selected)
    assert r['validation']['food_cost_inr']==80
