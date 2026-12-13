from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_root():
    response = client.get('/')
    assert response.status_code == 200
    assert response.json()['docs'] == '/docs'

def test_health():
    assert client.get('/api/v1/health').json() == {'status':'ok','service':'SmartTourIndia','api_version':'v1'}

def test_docs():
    assert client.get('/docs').status_code == 200

def test_openapi():
    schema = client.get('/openapi.json').json()
    assert '/api/v1/health' in schema['paths']
    assert schema['info']['title'] == 'SmartTourIndia API'

def test_unknown_route():
    assert client.get('/api/v1/unknown').status_code == 404

def test_wrong_method():
    assert client.post('/api/v1/health').status_code == 405
