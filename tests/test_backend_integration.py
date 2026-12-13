"""Cross-endpoint contracts; live solver tests skip only when OR-Tools is absent."""
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend import itineraries
from algorithms import diagnosis, planner, constraint_relaxation, activity_reduction
from core.validator import validate
from core.trip_context import TripContext, Visit

client = TestClient(app)
base = '/api/v1'

def trip(**updates):
    return dict(dict(city='varanasi', arrival_date='2026-12-07', departure_date='2026-12-07', arrival_minute=360, departure_minute=1260, daily={'start':360,'end':1260}, hotel_id='L01', selected={}, food_budget=500), **updates)

def post(path, data):
    return client.post(base+path, json=data)

def test_discovery_to_validation():
    city=client.get(base+'/cities').json()['cities'][0]['id']
    items=client.get(base+f'/cities/{city}/activities?kind=sightseeing').json()['activities']
    item=items[0]
    detail=client.get(base+f'/cities/{city}/activities/{item["id"]}').json()
    assert detail['activity']['id']==item['id']
    assert post('/trips/validate',trip(city=city,selected={item['id']:'must'})).json()['valid']

def test_discovery_location_to_validation():
    loc=client.get(base+'/cities/varanasi/locations').json()['locations'][0]['id']
    assert post('/trips/validate',trip(hotel_id=loc)).status_code==200

@pytest.mark.parametrize('path',['/trips/validate','/itineraries/generate','/itineraries/alternatives'])
def test_consistent_invalid_selection(path):
    r=post(path,trip(selected={'unknown':'must'}))
    assert r.status_code==422 and r.json()['detail'][0]['code']=='unknown_activity'
    assert r.json()['error']['status']==422

def test_alternative_round_trip(monkeypatch):
    # Replace only the solver, not diagnosis, ranking, routing or validation.
    def solve(t, **kw):
        valid=t.food_budget>=700
        return dict(status='OPTIMAL' if valid else 'INFEASIBLE',visits=[],validation={'valid':True} if valid else None)
    for module in (diagnosis,planner,constraint_relaxation,activity_reduction):
        monkeypatch.setattr(module,'generate',solve)
    original=trip()
    assert post('/trips/validate',original).status_code==200
    first=post('/itineraries/generate',original).json()
    assert first['status']=='infeasible' and first['alternatives_needed']
    r=post('/itineraries/alternatives?max_attempts=10',original)
    assert r.status_code==200, r.text
    result=r.json(); assert result['requires_approval']
    a=result['alternatives'][0]
    request=dict(original_trip=original,proposed_trip=a['trip'],visits=a['result']['visits'],approved=False)
    assert post('/itineraries/approve',request).status_code==422
    request['approved']=True
    approved=post('/itineraries/approve',request)
    assert approved.status_code==200, approved.text
    assert approved.json()['validation']['valid'] and approved.json()['changes']['food_budget']['before']==500

def test_approval_rejects_tampered_location():
    t=trip()
    assert post('/itineraries/approve',dict(original_trip=t,proposed_trip=trip(hotel_id='bad'),visits=[],approved=True)).status_code==422

def test_openapi_routes():
    paths=client.get('/openapi.json').json()['paths']
    for path in ('/trips/validate','/itineraries/generate','/itineraries/alternatives','/itineraries/approve'):
        assert 'post' in paths[base+path]

@pytest.mark.parametrize('selected',[{}, {'V01':'must'}])
def test_live_solver_to_approval(selected):
    pytest.importorskip('ortools.sat.python.cp_model')
    t=trip(selected=selected)
    r=post('/itineraries/generate?time_limit=30',t)
    assert r.status_code==200, r.text
    d=r.json(); assert d['status']=='complete',d
    assert d['validation']['valid']
    approved=post('/itineraries/approve',dict(original_trip=t,proposed_trip=t,visits=d['itinerary'],approved=True))
    assert approved.status_code==200, approved.text
    assert approved.json()['validation']['valid']
