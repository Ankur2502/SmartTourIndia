from test_free_time import setup, D
from algorithms.enrichment import rank_recommendations
from core.validator import validate
from services.weather import Forecast, Hour, TZ
from datetime import datetime


def test_valid_and_unchanged():
    t,c,m=setup(); rows=rank_recommendations(t,[],c,m,max_extra_travel=None)
    assert rows and not t.selected
    for r in rows:
        p=t.model_copy(update={'selected':{r.visit.activity_id:'optional'}})
        assert validate(p,[r.visit],c,m)['valid']


def test_rank_deterministic():
    t,c,m=setup(); rows=rank_recommendations(t,[],c,m)
    assert rows and rows==rank_recommendations(t,[],c,m)
    assert [r.score for r in rows]==sorted((r.score for r in rows),reverse=True)


def test_budget():
    t,c,m=setup(food_budget=0); rows=rank_recommendations(t,[],c,m,max_extra_travel=None)
    assert rows and all(c[1][r.visit.activity_id].kind!='food' for r in rows)


def test_allergies():
    t,c,m=setup(allergies=['milk']); rows=rank_recommendations(t,[],c,m,max_extra_travel=None)
    assert rows and all(c[1][r.visit.activity_id].kind!='food' for r in rows)


def test_weather_missing():
    t,c,m=setup(); rows=rank_recommendations(t,[],c,m)
    assert rows and all(r.weather_coverage==0 and r.components['weather']==.5 for r in rows)


def test_thunderstorms():
    t,c,m=setup(); f=Forecast({datetime(2026,12,7,h,tzinfo=TZ):Hour(25,90,95) for h in range(24)},'complete')
    rows=rank_recommendations(t,[],c,m,forecast=f,max_extra_travel=None)
    assert all(c[1][r.visit.activity_id].environment=='indoor' for r in rows)


def test_season():
    t,c,m=setup(); c[1]['V12']=c[1]['V12'].model_copy(update={'available_months':{1}})
    assert all(r.visit.activity_id!='V12' for r in rank_recommendations(t,[],c,m))
