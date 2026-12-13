from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_official_city_catalogues():
    cities = client.get('/api/v1/cities').json()['cities']
    assert {c['id'] for c in cities} == {'varanasi','jaipur','agra','ayodhya'}
    seen = set()
    for c in cities:
        path = '/api/v1/cities/' + c['id']
        locations = {l['id'] for l in client.get(path+'/locations').json()['locations']}
        activities = client.get(path+'/activities').json()['activities']
        assert activities and not seen.intersection(a['id'] for a in activities)
        assert all(set(a['location_ids']) <= locations for a in activities)
        seen.update(a['id'] for a in activities)

def test_city_switch_wiring():
    js = client.get('/app/app.js').text
    assert 'city.addEventListener(\'change\', loadCity)' in js
    assert 'catalogueLocations = []; experiences = []; selection.clear()' in js
    assert 'locationsReady && experiencesReady' in js
    assert 'request !== locationRequest' in js and 'request !== experienceRequest' in js

def test_city_map_reference():
    js = client.get('/app/map.js').text
    assert 'mapLocations.get(trip.hotel_id)' in js
    assert 'setView([center.latitude,center.longitude]' in js
    assert '25.31,83.01' not in js

def test_empty_category_and_destination():
    assert client.get('/api/v1/cities/agra/activities?kind=event').json()['activities'] == []
    assert 'id="destination-label"' in client.get('/app/').text
    assert 'No matching experiences' in client.get('/app/app.js').text
