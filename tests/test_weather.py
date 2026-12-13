from datetime import date, datetime
import pytest
import requests
from services.weather import Forecast, Hour, TZ, assess, fetch_forecast
D=date(2026,12,5)
def test_forecast_parse():
    class R:
        def raise_for_status(self): pass
        def json(self): return {'hourly':{'time':['2026-12-05T12:00'],'temperature_2m':[35],'precipitation_probability':[80],'weather_code':[65]}}
    f=fetch_forecast(25,83,D,D,today=D,get=lambda *a,**k:R())
    assert f.status=='partial' and len(f.hours)==1

def test_network_failure():
    def fail(*a,**k): raise requests.Timeout()
    assert fetch_forecast(25,83,D,D,today=D,get=fail).status=='unavailable'

def test_horizon():
    with pytest.raises(ValueError): fetch_forecast(25,83,D,date(2026,12,12),today=D)

def test_indoor_preference():
    f=Forecast({datetime(2026,12,5,12,tzinfo=TZ):Hour(40,90,95)},'partial')
    assert assess(f,D,720,60,'outdoor')['score'] < assess(f,D,720,60,'indoor')['score']
    assert assess(f,D,720,60,'outdoor')['thunderstorm_advisory']

def test_missing_neutral():
    r=assess(Forecast({},'unavailable'),D,720,60,'outdoor')
    assert r['score']==100 and r['coverage']==0 and r['forecast_missing']

def test_partial_interval():
    f=Forecast({datetime(2026,12,5,12,tzinfo=TZ):Hour(25,0,0)},'partial')
    assert assess(f,D,750,60,'outdoor')['coverage']==0.5

def test_invalid_interval():
    with pytest.raises(ValueError): assess(Forecast({},'unavailable'),D,1430,20,'outdoor')
