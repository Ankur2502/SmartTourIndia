import pytest
from test_greedy import trip
from core.validator import validate
from core.trip_context import Visit
from core.data_loader import load_city
from services.routing import build_matrices

def setup(limit=1, **kw):
    return trip(**dict(dict(selected={'V01':'must'},comfort={'enabled':True,'enforce_workload':True,'max_active_minutes':limit,'meals':{}}),**kw))

def test_config():
    assert setup().comfort.resolved('balanced').enforce_workload
    assert not trip().comfort.enforce_workload

def test_validator_limit():
    t=setup(); a=load_city()[1]['V01']; v=Visit(activity_id=a.id,location_id=a.location_ids[0],day=t.days()[0],start=480,end=480+a.recommended_duration)
    r=validate(t,[v]); assert 'daily_workload' in {e['code'] for e in r['errors']}
    assert r['daily_active_minutes'][str(v.day)]>=a.recommended_duration

def test_empty_day():
    t=setup(selected={}); r=validate(t,[]); assert r['valid']; assert list(r['daily_active_minutes'].values())==[0]

def test_transfer():
    t=setup(selected={},departure_location='L02'); m=build_matrices(load_city()[0],t.mode); m['minutes'][t.hotel_id]['L02']=10
    r=validate(t,[],matrices=m); assert 'daily_workload' in {e['code'] for e in r['errors']}

def test_solver_limit():
    pytest.importorskip('ortools'); from algorithms.optimizer import generate
    assert generate(setup())['status']=='INFEASIBLE'

def test_solver_feasible():
    pytest.importorskip('ortools'); from algorithms.optimizer import generate
    t=setup(480); r=generate(t,context=True); assert r['validation']['valid']; assert r['daily_active_minutes']==list(r['validation']['daily_active_minutes'].values())
