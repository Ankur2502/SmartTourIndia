from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
url = '/api/v1/trips/validate'

def payload(**changes):
    return dict(dict(arrival_date='2026-12-05', departure_date='2026-12-06',
        arrival_minute=600, departure_minute=900, daily={'start':480,'end':1200},
        hotel_id='L01', selected={'V01':'must'}, food_budget=500), **changes)

def test_valid_trip():
    r = client.post(url,json=payload()); assert r.status_code == 200
    d=r.json(); assert d['valid'] and not d['feasibility_checked']
    assert d['days'][0]['start']==600 and d['days'][1]['end']==900

def test_invalid_dates():
    assert client.post(url,json=payload(departure_date='2026-12-12')).status_code==422

def test_invalid_daily():
    assert client.post(url,json=payload(daily={'start':900,'end':800})).status_code==422

def test_invalid_budget():
    assert client.post(url,json=payload(food_budget=-1)).status_code==422

def test_invalid_priority():
    assert client.post(url,json=payload(selected={'V01':'bad'})).status_code==422

def test_unknown_activity():
    r=client.post(url,json=payload(selected={'bad':'must'})); assert r.status_code==422
    assert r.json()['detail'][0]['code']=='unknown_activity'

def test_unknown_locations():
    r=client.post(url,json=payload(hotel_id='bad',arrival_location='bad',departure_location='bad'))
    assert r.status_code==422 and len(r.json()['detail'])==3

def test_unknown_city():
    assert client.post(url,json=payload(city='unknown')).status_code==404

def test_resolved_comfort():
    d=client.post(url,json=payload(pace='relaxed',comfort={'enabled':True,'enforce_workload':True})).json()
    assert d['resolved_comfort']['max_active_minutes']==360

def test_empty_window_warning():
    d=client.post(url,json=payload(arrival_minute=1300)).json()
    assert d['days'][0]['available_minutes']==0 and any('no sightseeing' in w for w in d['warnings'])
