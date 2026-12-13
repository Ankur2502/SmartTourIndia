from datetime import date
from core.city_registry import registered_cities
from core.data_loader import load_city
from core.discovery import load_discovery
from core.temporal import feasible_starts
from core.trip_context import TripContext
from algorithms.greedy import generate
from services.food_recommender import recommend

def test_delhi_catalogue():
    assert registered_cities()['delhi']['name']=='Delhi'
    l,a,h,e,o=load_city('delhi')
    assert len(l)==18 and len(a)==22 and len(o)==2
    assert set(load_discovery('delhi')[0])==set(a)
    assert not set(a)&set(load_city('jaipur')[1])

def test_delhi_weekly_closure():
    _,a,h,e,_=load_city('delhi')
    assert not feasible_starts(a['DV01'],'DL01',date(2026,12,7),h,e)
    assert feasible_starts(a['DV01'],'DL01',date(2026,12,8),h,e)

def test_delhi_event():
    _,a,h,e,_=load_city('delhi')
    assert feasible_starts(a['DE01'],'DL18',date(2026,12,9),h,e)==[(1065,1065)]
    assert not feasible_starts(a['DE01'],'DL18',date(2026,12,7),h,e)

def test_delhi_food():
    c=load_city('delhi')
    rows=recommend(date(2026,12,9),'DL16',(420,660),120,diet='vegetarian',meal='breakfast',catalogue=c)
    assert rows and all(r['food_id']=='DF01' and r['estimated_cost_inr']==120 for r in rows)
    assert not recommend(date(2026,12,9),'DL16',(420,660),119,meal='breakfast',catalogue=c)

def test_delhi_mixed_itinerary():
    t=TripContext(city='delhi',arrival_date=date(2026,12,9),departure_date=date(2026,12,9),arrival_minute=420,departure_minute=1320,daily={'start':420,'end':1320},hotel_id='DL16',selected={'DF01':'must','DV01':'must','DE01':'must'},food_budget=120,diet='vegetarian')
    r=generate(t)
    assert r['validation']['valid'],r['validation']
    assert {v.activity_id for v in r['visits']}==set(t.selected)
    assert r['validation']['food_cost_inr']==120
