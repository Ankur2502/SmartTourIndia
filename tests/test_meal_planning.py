from test_greedy import trip
from core.meal_planning import requirements, meal_id, qualifies
from core.trip_context import Visit
from core.validator import validate
import pytest

def setup_trip(**kw):
    return trip(**dict(dict(selected={},comfort={'enabled':True},food_budget=500),**kw))

def test_requirements():
    t=setup_trip(); assert set(requirements(t,t.days()[0]))=={'breakfast','lunch','dinner'}

def test_missing_meals():
    t=setup_trip(); assert sum(e['code']=='missing_meal' for e in validate(t,[])['errors'])==3

def generic_visits(t):
    d=t.days()[0]; return [Visit(activity_id=meal_id(d,n),location_id=t.hotel_id,day=d,start=p.window.start,end=p.window.start+p.duration) for n,p in requirements(t,d).items()]

def test_generic_valid():
    t=setup_trip(); r=validate(t,generic_visits(t)); assert r['valid']; assert r['food_cost_inr']==500

def test_generic_budget():
    t=setup_trip(food_budget=499); assert 'food_budget' in {e['code'] for e in validate(t,generic_visits(t))['errors']}

def test_qualifies():
    t=setup_trip(); p=requirements(t,t.days()[0])['breakfast']; assert qualifies('F01',420,450,'breakfast',p); assert not qualifies('F02',420,450,'breakfast',p)

def test_solver_meals():
    pytest.importorskip('ortools'); from algorithms.optimizer import generate
    t=setup_trip(); r=generate(t,context=True); assert r['validation']['valid']; assert len(r['visits'])==3

def test_solver_budget():
    pytest.importorskip('ortools'); from algorithms.optimizer import generate
    assert generate(setup_trip(food_budget=499),context=True)['status']=='INFEASIBLE'
