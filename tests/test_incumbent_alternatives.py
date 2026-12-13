from datetime import date
from core.trip_context import TripContext, Visit
from algorithms import activity_reduction as ar, planner
from backend import alternatives as api
from fastapi.testclient import TestClient
from backend.main import app


def fixture():
    d=date(2026,12,9)
    t=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must','V03':'preferred','V04':'optional'},food_budget=500)
    v=Visit(activity_id='V01',location_id='L01',day=d,start=600,end=720)
    return t,dict(status='FEASIBLE',visits=[v],validation={'valid':True})


def test_reuse_and_restore(monkeypatch):
    t,r=fixture(); calls=[]
    monkeypatch.setattr(ar,'validate',lambda *a,**k:{'valid':True})
    def solve(trip,**kw):
        calls.append(trip)
        return dict(status='UNKNOWN',visits=[],validation=None)
    monkeypatch.setattr(ar,'generate',solve)
    out=ar.reduce_activities(t,original_result=r,catalogue=({},),matrices={},max_attempts=1)
    assert out['alternatives'][0]['trip'].selected=={'V01':'must'}
    assert calls[0].selected=={'V01':'must','V03':'preferred'} and len(calls)==1
    assert len(t.selected)==3


def test_planner_reuses_incumbent(monkeypatch):
    t,r=fixture()
    monkeypatch.setattr(planner,'generate',lambda *a,**k: (_ for _ in ()).throw(AssertionError('original rerun')))
    monkeypatch.setattr(planner,'validate',lambda *a,**k:{'valid':True})
    def search(trip,**kw):
        assert kw['original_result']['visits']==r['visits']
        return {'alternatives':[]}
    monkeypatch.setattr(planner,'reduce_activities',search)
    monkeypatch.setattr(planner,'relax_constraints',search)
    assert planner.plan(t,original_result=r,catalogue=({},),matrices={})['diagnosis']['outcome']=='partial'


def test_invalid_incumbent_rejected(monkeypatch):
    t,r=fixture()
    monkeypatch.setattr(api,'validate',lambda *a,**k:{'valid':False})
    response=TestClient(app).post('/api/v1/itineraries/alternatives/from-incumbent',json={'trip':t.model_dump(mode='json'),'visits':[v.model_dump(mode='json') for v in r['visits']]})
    assert response.status_code==422
