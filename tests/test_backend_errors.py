from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from backend.main import app
from backend.errors import install

client = TestClient(app)

def test_not_found():
    r=client.get('/api/v1/missing'); assert r.status_code==404 and r.json()['error']['code']=='not_found'

def test_method():
    r=client.post('/api/v1/health'); assert r.status_code==405 and 'GET' in r.headers['allow']

def test_body():
    r=client.post('/api/v1/trips/validate',json={}); assert r.status_code==422 and r.json()['error']['code']=='request_validation_failed'

def test_malformed():
    r=client.post('/api/v1/trips/validate',content='{',headers={'content-type':'application/json'}); assert r.status_code==422 and isinstance(r.json()['detail'],list)

def test_query():
    r=client.get('/api/v1/cities/varanasi/activities?month=13'); assert r.json()['error']['code']=='request_validation_failed'

def test_no_raw_input():
    r=client.post('/api/v1/trips/validate',json={'arrival_date':'secret-marker'}); assert 'secret-marker' not in r.text

def test_success_unchanged():
    assert client.get('/api/v1/health').json()=={'status':'ok','service':'SmartTourIndia','api_version':'v1'}

def test_internal_error():
    a=FastAPI(); install(a)
    @a.get('/')
    def fail(): raise RuntimeError('private-marker')
    r=TestClient(a,raise_server_exceptions=False).get('/'); assert r.status_code==500 and 'private-marker' not in r.text and r.json()['error']['code']=='internal_error'

def test_service_unavailable():
    a=FastAPI(); install(a)
    @a.get('/')
    def fail(): raise HTTPException(503,detail='Unavailable',headers={'Retry-After':'5'})
    r=TestClient(a).get('/'); assert r.status_code==503 and r.headers['retry-after']=='5' and r.json()['error']['code']=='service_unavailable'

def test_structured_detail_preserved():
    a=FastAPI(); install(a)
    @a.get('/')
    def fail(): raise HTTPException(422,detail=[{'code':'unknown_activity'}])
    r=TestClient(a).get('/'); assert r.json()['detail']==[{'code':'unknown_activity'}]
