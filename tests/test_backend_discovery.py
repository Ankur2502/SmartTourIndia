from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
base = '/api/v1/cities/varanasi'

def test_cities():
    assert client.get('/api/v1/cities').json()['cities'][0]['id'] == 'varanasi'

def test_all_activities():
    data = client.get(base+'/activities').json()
    assert data['count'] == 24 and data['warning']
    assert all(a['metadata']['description'] for a in data['activities'])

def test_kind_filter():
    for kind, count in [('sightseeing',15),('event',2),('food',7)]:
        data = client.get(base+'/activities',params={'kind':kind}).json()
        assert data['count'] == count and all(a['kind']==kind for a in data['activities'])

def test_month_filter():
    data = client.get(base+'/activities?month=7').json()
    assert data['activities'] and all(7 in a['available_months'] for a in data['activities'])
    assert 'F02' not in [a['id'] for a in data['activities']]

def test_invalid_filters():
    assert client.get(base+'/activities?month=13').status_code == 422
    assert client.get(base+'/activities?kind=bad').status_code == 422

def test_activity_detail():
    data = client.get(base+'/activities/E01').json()
    assert data['activity']['event_schedule']['arrival_buffer'] >= 0
    assert data['locations'] and data['opening_hours']

def test_unknown_activity():
    assert client.get(base+'/activities/unknown').status_code == 404

def test_locations():
    data = client.get(base+'/locations').json()
    assert data['count'] == 20 and all('latitude' in l for l in data['locations'])

def test_outlets():
    data = client.get(base+'/food-outlets').json()
    assert len(data['outlet_areas']) == 5
    assert all(c['verification_status']=='unverified_candidate' for c in data['unverified_candidates'])

def test_unsupported_city():
    for path in ['activities','activities/V01','locations','food-outlets']:
        assert client.get('/api/v1/cities/unknown/'+path).status_code == 404
