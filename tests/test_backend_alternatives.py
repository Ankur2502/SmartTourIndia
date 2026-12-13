from fastapi.testclient import TestClient
from backend.main import app
from backend import alternatives as api

client=TestClient(app)
url='/api/v1/itineraries/alternatives'
approve='/api/v1/itineraries/approve'
def trip(**kw):
    return dict(dict(arrival_date='2026-12-05',departure_date='2026-12-05',arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must'},food_budget=500),**kw)
def request(**kw):
    return dict(dict(original_trip=trip(),proposed_trip=trip(food_budget=700),visits=[],approved=True),**kw)
def test_search(monkeypatch):
    def fake(t,**kw):
        assert kw['context'] and kw['max_attempts']==5
        return {'status':'alternatives_found','alternatives':[{'trip':t,'rank':1}]}
    monkeypatch.setattr(api,'plan',fake)
    r=client.post(url,json=trip()); assert r.status_code==200 and r.json()['alternatives'][0]['rank']==1

def test_search_invalid():
    assert client.post(url,json=trip(selected={'bad':'must'})).status_code==422

def test_search_limits():
    assert client.post(url+'?max_attempts=11',json=trip()).status_code==422

def test_missing_solver(monkeypatch):
    def fail(*a,**kw): raise ModuleNotFoundError('missing',name='ortools')
    monkeypatch.setattr(api,'plan',fail)
    assert client.post(url,json=trip()).status_code==503

def test_approval_required():
    assert client.post(approve,json=request(approved=False)).status_code==422

def test_protected_diet():
    assert client.post(approve,json=request(proposed_trip=trip(diet='vegan'))).status_code==422

def test_mandatory_protected():
    assert client.post(approve,json=request(proposed_trip=trip(selected={}))).status_code==422

def test_reprioritization():
    assert client.post(approve,json=request(proposed_trip=trip(selected={'V01':'optional'}))).status_code==422

def test_invalid_schedule():
    assert client.post(approve,json=request()).status_code==422

def test_valid_approval():
    t=trip(selected={})
    r=client.post(approve,json=request(original_trip=t,proposed_trip=dict(t,food_budget=700)))
    assert r.status_code==200 and r.json()['status']=='approved' and r.json()['validation']['valid']
