from datetime import date
from core.trip_context import TripContext
from algorithms.greedy import generate
D=date(2026,12,5)
def trip(**kw):
    return TripContext(**dict(dict(arrival_date=D,departure_date=D,arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must','E01':'must','F01':'preferred'},food_budget=500),**kw))
def test_valid(): assert generate(trip())['validation']['valid']
def test_must(): assert {'V01','E01'} <= {v.activity_id for v in generate(trip())['visits']}
def test_budget(): assert 'F01' in generate(trip(food_budget=0))['omitted']
def test_allergy(): assert 'F01' in generate(trip(allergies=['milk']))['omitted']
def test_impossible(): assert generate(trip(departure_minute=370))['status']=='heuristic_incomplete_or_invalid'
def test_deterministic(): assert generate(trip())==generate(trip())
def test_unknown(): assert 'bad' in generate(trip(selected={'bad':'must'}))['omitted']
