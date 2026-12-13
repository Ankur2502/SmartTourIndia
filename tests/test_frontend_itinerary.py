from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_itinerary_controls():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('generate-itinerary','online-weather','generation-status','itinerary-result'))

def test_generation_api_wiring():
    js = client.get('/app/app.js').text
    assert '/api/v1/itineraries/generate?' in js and 'JSON.stringify(trip)' in js

def test_generation_validation_guard():
    js = client.get('/app/app.js').text
    assert 'if(!validatedTrip) return' in js and 'data.validation?.valid === true' in js

def test_generation_stale_response_guard():
    js = client.get('/app/app.js').text
    assert 'request!==generationRequest' in js and 'resetItinerary()' in js
