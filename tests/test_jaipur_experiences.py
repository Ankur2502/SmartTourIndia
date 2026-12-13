from datetime import date
from core.data_loader import load_city
from core.temporal import feasible_starts
from core.trip_context import TripContext
from algorithms.greedy import generate
from services.food_recommender import recommend

def test_jaipur_seasonal_food():
    _, a,h,e,_=load_city('jaipur')
    assert feasible_starts(a['JF03'],'JL13',date(2026,8,1),h,e)
    assert not feasible_starts(a['JF03'],'JL13',date(2026,12,1),h,e)

def test_jaipur_event_buffer():
    _,a,h,e,_=load_city('jaipur')
    assert feasible_starts(a['JE01'],'JL15',date(2026,12,9),h,e)==[(1065,1065)]

def test_jaipur_food_recommendation():
    c=load_city('jaipur')
    rows=recommend(date(2026,12,9),'JL13',(420,660),80,diet='vegetarian',meal='breakfast',catalogue=c)
    assert rows and all(r['food_id']=='JF01' and r['estimated_cost_inr']==80 for r in rows)
    assert not recommend(date(2026,12,9),'JL13',(420,660),79,meal='breakfast',catalogue=c)

def test_jaipur_mixed_itinerary():
    t=TripContext(city='jaipur',arrival_date=date(2026,12,9),departure_date=date(2026,12,9),arrival_minute=420,departure_minute=1260,daily={'start':420,'end':1260},hotel_id='JL13',selected={'JF01':'must','JV03':'must','JE01':'must'},food_budget=80,diet='vegetarian')
    r=generate(t)
    assert r['validation']['valid'],r['validation']
    assert {v.activity_id for v in r['visits']}==set(t.selected)
    assert r['validation']['food_cost_inr']==80
