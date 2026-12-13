from test_greedy import trip
from core.rest_planning import rest_ids, is_break
from core.trip_context import Visit
from core.validator import validate
from core.data_loader import load_city
import pytest

def setup(**kw):
    return trip(**dict(dict(selected={},comfort={'enabled':True,'enforce_rest':True,'meals':{},'max_continuous_minutes':10}),**kw))

def test_opt_in():
    t=trip(); assert not rest_ids(t,t.days()[0])

def test_rest_reservation():
    t=setup(); d=t.days()[0]; v=Visit(activity_id=rest_ids(t,d)[0],location_id=t.hotel_id,day=d,start=400,end=420)
    assert validate(t,[v])['valid']
    assert not validate(t,[v.model_copy(update={'end':410})])['valid']

def test_meal_reset():
    p=setup().comfort.resolved('balanced'); assert is_break('F01',30,p); assert not is_break('F01',10,p)

def test_continuous_limit():
    t=setup(selected={'V01':'must'}); d=t.days()[0]; a=load_city()[1]['V01']; v=Visit(activity_id=a.id,location_id=a.location_ids[0],day=d,start=480,end=480+a.recommended_duration)
    assert 'continuous_activity' in {e['code'] for e in validate(t,[v])['errors']}

def test_solver_limit():
    pytest.importorskip('ortools'); from algorithms.optimizer import generate
    assert generate(setup(selected={'V01':'must'},departure_minute=600))['status']=='INFEASIBLE'

def test_solver_empty():
    pytest.importorskip('ortools'); from algorithms.optimizer import generate
    r=generate(setup(departure_minute=480)); assert r['validation']['valid']; assert not r['visits']


def test_validator_meals_and_rest():
    from core.meal_planning import requirements, meal_id
    t=trip(selected={},comfort={'enabled':True,'enforce_rest':True})
    d=t.days()[0]
    visits=[Visit(activity_id=meal_id(d,n),location_id=t.hotel_id,day=d,start=p.window.start,end=p.window.start+p.duration) for n,p in requirements(t,d).items()]
    assert validate(t,visits)['valid']

def test_solver_meals_and_rest():
    pytest.importorskip('ortools')
    from algorithms.optimizer import generate
    t=trip(selected={},comfort={'enabled':True,'enforce_rest':True})
    r=generate(t,context=True)
    assert r['status'] in ('OPTIMAL','FEASIBLE')
    assert r['validation']['valid']
