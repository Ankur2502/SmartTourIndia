from core.data_loader import load_city
from core.city_registry import registered_cities
from core.discovery import load_discovery
from core.trip_context import TripContext
from algorithms.greedy import generate
from datetime import date

def test_jaipur_registry():
    assert registered_cities()['jaipur']['state']=='Rajasthan'

def test_jaipur_catalogue():
    locations, activities, hours, events, outlets=load_city('jaipur')
    assert len(activities)==19 and len(locations)==15
    assert set(events)=={"JE01"} and len(outlets)==2
    assert set(load_discovery('jaipur')[0])==set(activities)

def test_jaipur_greedy():
    trip=TripContext(city='jaipur',arrival_date=date(2026,12,9),departure_date=date(2026,12,9),arrival_minute=480,departure_minute=1080,daily={'start':480,'end':1080},hotel_id='JL03',selected={'JV03':'must','JV04':'preferred'},food_budget=1000)
    result=generate(trip)
    assert result['validation']['valid']
    assert any(v.activity_id=='JV03' for v in result['visits'])
