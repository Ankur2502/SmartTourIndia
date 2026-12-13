import pytest
from pydantic import ValidationError
from core.comfort import ComfortPolicy, MealPolicy
from test_greedy import trip

def test_default_disabled():
    assert not trip().comfort.enabled
    assert trip().comfort.applicable_meals('balanced',(360,1260)) == {}

@pytest.mark.parametrize('pace,active,continuous,rest',[('relaxed',360,120,30),('balanced',480,180,20),('packed',600,240,15)])
def test_pace_defaults(pace,active,continuous,rest):
    p=ComfortPolicy().resolved(pace)
    assert (p.max_active_minutes,p.max_continuous_minutes,p.rest_minutes)==(active,continuous,rest)

def test_custom():
    p=trip(comfort={'enabled':True,'max_active_minutes':300,'meals':{}}).comfort.resolved('packed')
    assert p.max_active_minutes==300 and p.meals=={}

def test_partial_day():
    p=ComfortPolicy(enabled=True)
    assert set(p.applicable_meals('balanced',(840,1260)))=={'lunch','dinner'}
    assert set(p.applicable_meals('balanced',(880,1260)))=={'dinner'}

def test_invalid():
    with pytest.raises(ValidationError): ComfortPolicy(rest_minutes=0)
    with pytest.raises(ValidationError): MealPolicy(window={'start':420,'end':440},duration=30,estimated_cost=100)

def test_roundtrip():
    t=trip(comfort={'enabled':True,'rest_minutes':25})
    assert type(t).model_validate_json(t.model_dump_json())==t
