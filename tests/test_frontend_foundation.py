from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_frontend_redirect():
    assert client.get('/app', follow_redirects=False).status_code == 307

def test_frontend_page():
    r = client.get('/app/')
    assert r.status_code == 200 and 'text/html' in r.headers['content-type']
    assert 'SmartTourIndia' in r.text and 'id="city"' in r.text

def test_frontend_css():
    r = client.get('/app/styles.css')
    assert r.status_code == 200 and 'text/css' in r.headers['content-type']

def test_frontend_js():
    r = client.get('/app/app.js')
    assert r.status_code == 200 and '/api/v1/cities' in r.text

def test_frontend_missing_asset():
    assert client.get('/app/missing.js').status_code == 404

def test_frontend_preserves_api():
    assert client.get('/').json()['service'] == 'SmartTourIndia'
    assert client.get('/api/v1/health').json()['status'] == 'ok'
    assert client.get('/api/v1/cities').json()['cities'][0]['id'] == 'varanasi'
