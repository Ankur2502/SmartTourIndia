from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_experience_controls():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('experience-kind','experience-search','experience-grid','experience-status','experience-retry'))

def test_experience_categories():
    page = client.get('/app/').text
    assert all(f'value="{x}"' in page for x in ('sightseeing','event','food'))

def test_experience_api_contract():
    data = client.get('/api/v1/cities/varanasi/activities').json()
    assert {a['kind'] for a in data['activities']} == {'sightseeing','event','food'}
    assert all('metadata' in a and 'available_months' in a and 'recommended_duration' in a for a in data['activities'])

def test_experience_script_wiring():
    js = client.get('/app/app.js').text
    assert '/activities' in js and 'renderExperiences' in js and 'loadExperiences' in js
