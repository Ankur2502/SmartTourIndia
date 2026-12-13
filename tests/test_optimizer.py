import pytest
pytest.importorskip('ortools')
from algorithms.optimizer import generate
from test_greedy import trip

def test_cp_valid():
    r=generate(trip()); assert r['status'] in ('OPTIMAL','FEASIBLE'); assert r['validation']['valid']
def test_cp_must(): assert {'V01','E01'} <= {v.activity_id for v in generate(trip())['visits']}
def test_cp_budget(): assert 'F01' in generate(trip(food_budget=0))['omitted']
def test_cp_allergy(): assert 'F01' in generate(trip(allergies=['milk']))['omitted']
def test_cp_infeasible(): assert generate(trip(departure_minute=370))['status']=='INFEASIBLE'
def test_cp_unknown_input(): assert generate(trip(selected={'bad':'must'}))['status']=='INVALID_INPUT'
