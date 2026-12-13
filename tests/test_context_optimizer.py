import pytest
pytest.importorskip('ortools')
from algorithms.optimizer import generate
from test_greedy import trip
from services.weather import Forecast, Hour, TZ
from datetime import datetime

def test_context_valid():
    r=generate(trip(),context=True)
    assert r['status'] in ('OPTIMAL','FEASIBLE') and r['validation']['valid']
    assert r['weather_penalty']==0 and r['weather_status']=='offline_requested'

def test_context_wait():
    r=generate(trip(selected={'V01':'must'}),context=True)
    assert r['waiting_minutes']==0 and r['workload_spread']==0

def test_context_budget():
    assert 'F01' in generate(trip(food_budget=0),context=True)['omitted']

def test_context_weather():
    t=trip(selected={'V03':'must'})
    f=Forecast({datetime(2026,12,5,h,tzinfo=TZ):Hour(25,100,65) for h in range(24)},'complete')
    r=generate(t,context=True,forecast=f)
    assert r['validation']['valid'] and r['weather_penalty']>0

def test_context_infeasible():
    assert generate(trip(departure_minute=370),context=True)['status']=='INFEASIBLE'
