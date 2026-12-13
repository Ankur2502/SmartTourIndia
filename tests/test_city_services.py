from datetime import date
from unittest.mock import Mock
import pytest
from core.city_registry import registered_cities
from core.city_services import reference_location
from core.data_loader import load_city
from backend.discovery import cities, catalogue
from fastapi import HTTPException
from services.online_routing import route_matrix
from services.food_recommender import recommend

OFFICIAL={'varanasi','jaipur','agra','ayodhya'}

def test_public_scope():
    assert {r['id'] for r in cities()['cities']} == OFFICIAL
    assert 'delhi' in registered_cities()
    with pytest.raises(HTTPException) as exc:
        catalogue('delhi')
    assert exc.value.status_code == 404

def test_reference_locations():
    for city in OFFICIAL:
        locations=load_city(city)[0]
        loc=reference_location(city)
        assert loc==locations[loc.id]
    with pytest.raises(ValueError): reference_location('ayodhya','L01')

def test_route_cache_isolation(tmp_path):
    session=Mock()
    session.get.return_value.json.return_value={'code':'Ok','distances':[[0,1000],[1000,0]],'durations':[[0,60],[60,0]]}
    for city in ('agra','jaipur'):
        loc=dict(list(load_city(city)[0].items())[:2])
        assert route_matrix(loc,online=True,cache_dir=tmp_path,session=session)['routing_status']=='online_success'
        assert route_matrix(loc,online=True,cache_dir=tmp_path,session=session)['routing_status']=='cache_hit'
    assert session.get.call_count==2

def test_local_food_isolation():
    for city in OFFICIAL:
        data=load_city(city)
        loc=reference_location(city,catalogue=data)
        rows=recommend(date(2026,12,12),loc.id,(360,1320),5000,catalogue=data)
        assert rows and all(r['food_id'] in data[1] for r in rows)
