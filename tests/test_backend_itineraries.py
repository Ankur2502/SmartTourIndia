from fastapi.testclient import TestClient
from backend.main import app
from backend import itineraries
from core.trip_context import Visit
from datetime import date

client=TestClient(app)
url='/api/v1/itineraries/generate'
def payload(**changes):
    return dict(dict(arrival_date='2026-12-05',departure_date='2026-12-05',arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must'},food_budget=500),**changes)

def fake(monkeypatch,status='OPTIMAL',outcome='complete',valid=True):
    def run(trip,**kwargs):
        assert kwargs['context'] and kwargs['matrices']['mode']==trip.mode
        return {'diagnosis':{'outcome':outcome,'validated':valid,'alternatives_needed':outcome in ('partial','infeasible')},'result':{'status':status,'visits':[Visit(activity_id='V01',location_id='L01',day=date(2026,12,5),start=480,end=600)],'validation':{'valid':valid},'travel_minutes':12}}
    monkeypatch.setattr(itineraries,'analyze',run)

def test_complete(monkeypatch):
    fake(monkeypatch); r=client.post(url,json=payload()); assert r.status_code==200; d=r.json(); assert d['status']=='complete' and d['itinerary'][0]['day']=='2026-12-05' and d['metrics']['travel_minutes']==12

def test_partial(monkeypatch):
    fake(monkeypatch,outcome='partial'); d=client.post(url,json=payload()).json(); assert d['alternatives_needed'] and d['itinerary']

def test_infeasible(monkeypatch):
    fake(monkeypatch,'INFEASIBLE','infeasible',False); d=client.post(url,json=payload()).json(); assert d['alternatives_needed'] and not d['itinerary']

def test_unknown(monkeypatch):
    fake(monkeypatch,'UNKNOWN','undetermined',False); d=client.post(url,json=payload()).json(); assert not d['alternatives_needed'] and not d['itinerary']

def test_invalid_schedule(monkeypatch):
    fake(monkeypatch,'VALIDATION_FAILED','validation_failed',False); assert not client.post(url,json=payload()).json()['itinerary']

def test_invalid_input():
    assert client.post(url,json=payload(selected={'bad':'must'})).status_code==422

def test_unknown_city():
    assert client.post(url,json=payload(city='bad')).status_code==404

def test_time_limit():
    assert client.post(url+'?time_limit=61',json=payload()).status_code==422

def test_missing_solver(monkeypatch):
    def fail(*a,**kw): raise ModuleNotFoundError('missing',name='ortools')
    monkeypatch.setattr(itineraries,'analyze',fail); assert client.post(url,json=payload()).status_code==503

def test_weather_dates():
    assert client.post(url+'?online_weather=true',json=payload(arrival_date='2000-01-01',departure_date='2000-01-01')).status_code==422
