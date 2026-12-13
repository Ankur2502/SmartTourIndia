from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_trip_form_dates():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('trip-form','arrival-date','departure-date','arrival-time','departure-time'))

def test_trip_form_locations():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('hotel','arrival-location','departure-location'))

def test_trip_form_preferences():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('daily-start','daily-end','mode','pace'))

def test_trip_form_validation_wiring():
    js = client.get('/app/app.js').text
    assert '/api/v1/trips/validate' in js and '/locations' in js and 'JSON.stringify(trip)' in js
