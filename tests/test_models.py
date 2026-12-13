import pytest
from pydantic import ValidationError
from core.models import Activity, TimeWindow, Location

def sample(**kwargs):
    return Activity(**(dict(id='F01', name='Example food', kind='food', location_ids=['L01'], min_duration=10, recommended_duration=20, max_duration=30) | kwargs))

def test_activity():
    assert sample().recommended_duration == 20

def test_season():
    assert sample(available_months={12,1,2}).available_months == {12,1,2}

def test_invalid_month():
    with pytest.raises(ValidationError): sample(available_months={13})

def test_invalid_duration():
    with pytest.raises(ValidationError): sample(min_duration=40)

def test_window():
    assert TimeWindow(start=360,end=600).end == 600

def test_invalid_window():
    with pytest.raises(ValidationError): TimeWindow(start=600,end=360)

def test_invalid_location():
    with pytest.raises(ValidationError): Location(id='L',name='Example',latitude=100,longitude=80)
