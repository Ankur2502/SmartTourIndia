from test_greedy import trip
from core.trip_context import Visit
from core.meal_planning import requirements, meal_id
from core.rest_planning import rest_ids
from core.validator import validate
from core.data_loader import load_city
from services.routing import build_matrices
import pytest

def setup():
    return trip(hotel_id='L12', selected={'V01':'must'}, food_budget=500,
                comfort={'enabled':True,'enforce_rest':True,'enforce_workload':True})

def test_nonhotel_meals():
    t=setup(); d=t.days()[0]
    rows=[Visit(activity_id=meal_id(d,n),location_id='L01',day=d,start=p.window.start+30,end=p.window.start+30+p.duration) for n,p in requirements(t,d).items()]
    assert 'meal_location' not in {e['code'] for e in validate(t,rows)['errors']}

def test_nonhotel_rest():
    t=setup(); d=t.days()[0]; v=Visit(activity_id=rest_ids(t,d)[0],location_id='L01',day=d,start=600,end=620)
    assert 'rest_location' not in {e['code'] for e in validate(t,[v])['errors']}

def test_unknown_comfort_location():
    t=setup(); d=t.days()[0]; v=Visit(activity_id=meal_id(d,'breakfast'),location_id='bad',day=d,start=450,end=480)
    assert 'meal_location' in {e['code'] for e in validate(t,[v])['errors']}

def test_remote_hotel_solver():
    pytest.importorskip('ortools')
    from algorithms.optimizer import generate
    # Synthetic travel matrix: each cross-area journey takes 80 minutes.
    # The workload cap permits one round trip, not repeated hotel returns.
    t=setup(); t.comfort.enforce_rest=False; t.comfort.max_active_minutes=300
    # Only 320 minutes available: 160 travel + 120 visit + 30 meal.
    # Breakfast at the hotel before or after the visit cannot fit its window.
    from core.comfort import MealPolicy
    t.departure_minute=680
    t.comfort.meals={'breakfast':MealPolicy(window={'start':560,'end':590},duration=30,estimated_cost=100)}
    cat=load_city(); matrix=build_matrices(cat[0],t.mode)
    for a,row in matrix['minutes'].items():
        for b in row: row[b]=0 if a==b else 80
    r=generate(t,cat,matrix,time_limit=30)
    assert r['status'] in ('OPTIMAL','FEASIBLE')
    assert r['validation']['valid']
    assert any(v.activity_id.startswith('MEAL:') and v.location_id!='L12' for v in r['visits'])
