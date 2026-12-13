from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_alternative_search_wiring():
    js=client.get('/app/app.js').text
    assert '/api/v1/itineraries/alternatives' in js
    assert 'renderAlternatives(root,trip,generationRequest,data)' in js

def test_alternative_approval_wiring():
    js=client.get('/app/app.js').text
    assert '/api/v1/itineraries/approve' in js
    assert 'approved:true' in js and 'approved.validation?.valid!==true' in js

def test_alternative_uncertainty_and_weather_disclosure():
    js=client.get('/app/app.js').text
    assert 'does not prove that no alternative exists' in js
    assert 'Alternatives currently use offline weather' in js
