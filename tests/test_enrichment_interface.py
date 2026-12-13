from fastapi.testclient import TestClient
from backend.main import app
from test_free_time import setup
import backend.enrichment as api

client=TestClient(app)

def payload(monkeypatch, **kw):
    t,c,m=setup(**kw)
    monkeypatch.setattr(api,'build_matrices',lambda *args: {**m,'source':'test'})
    return {'trip':t.model_dump(mode='json'),'visits':[]}

def test_preview(monkeypatch):
    p=payload(monkeypatch)
    r=client.post('/api/v1/itineraries/enrichment?limit=2',json=p)
    assert r.status_code==200,r.text
    d=r.json(); assert d['total_slack_minutes']==240 and d['individually_validated'] and not d['jointly_validated']
    assert 0<len(d['groups'][0]['recommendations'])<=2
    assert d['groups'][0]['recommendations'][0]['metadata']

def test_invalid_original(monkeypatch):
    assert client.post('/api/v1/itineraries/enrichment',json=payload(monkeypatch,selected={'V01':'must'})).status_code==422

def test_limit(monkeypatch):
    assert client.post('/api/v1/itineraries/enrichment?limit=0',json=payload(monkeypatch)).status_code==422

def test_panel():
    page=client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('enrichment-panel','enrichment-status','enrichment-results'))

def test_frontend_request_and_reset():
    js=client.get('/app/app.js').text
    assert '/api/v1/itineraries/enrichment?' in js and 'clearEnrichment();' in js and 'request!==generationRequest' in js
