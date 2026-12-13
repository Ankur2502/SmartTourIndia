from test_enrichment_interface import client, payload
import backend.enrichment_apply as api
import backend.enrichment as preview_api

def test_joint_preview(monkeypatch):
    p=payload(monkeypatch)
    monkeypatch.setattr(api,'build_matrices',preview_api.build_matrices)
    r=client.post('/api/v1/itineraries/enrichment',json=p).json()
    a=r['groups'][0]['recommendations'][0]['visit']['activity_id']
    result=client.post('/api/v1/itineraries/enrichment/apply',json={**p,'additions':[a]})
    assert result.status_code==200,result.text
    d=result.json(); assert d['status']=='preview' and d['plan']['validation']['valid']
    assert d['after']['experiences']==1 and d['before']['experiences']==0

def test_duplicate(monkeypatch):
    p=payload(monkeypatch);monkeypatch.setattr(api,'build_matrices',preview_api.build_matrices)
    assert client.post('/api/v1/itineraries/enrichment/apply',json={**p,'additions':['V01','V01']}).status_code==422
