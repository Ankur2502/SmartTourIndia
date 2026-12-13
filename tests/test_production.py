from fastapi.testclient import TestClient
from backend.main import app


def test_production_root(monkeypatch):
    monkeypatch.setenv('SMARTTOUR_PRODUCTION', '1')
    client = TestClient(app)
    response = client.get('/', follow_redirects=False)
    assert response.status_code == 307
    assert response.headers['location'] == '/app/'
    assert client.get('/api/v1/health').status_code == 200


def test_development_root(monkeypatch):
    monkeypatch.delenv('SMARTTOUR_PRODUCTION', raising=False)
    assert TestClient(app).get('/').json()['service'] == 'SmartTourIndia'
