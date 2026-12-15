import json
from starlette.responses import JSONResponse
from backend import isolation


def candidate(weight=5):
    return JSONResponse({'status':'partial','validation':{'valid':True},'diagnosis':{'validated':True,'missing_mandatory':[]},'metrics':{'weighted_coverage':weight},'itinerary':[], 'warnings':[]})


def test_fallback_survives_worker_failure(monkeypatch):
    responses=iter([candidate(),isolation.unavailable('memory')])
    monkeypatch.setattr(isolation,'_execute',lambda *a,**k:next(responses))
    result=isolation.execute('/api/v1/itineraries/generate','',b'{}')
    assert result.status_code==200
    assert json.loads(result.body)['metrics']['optimization_method']=='greedy_fallback'


def test_keep_higher_coverage(monkeypatch):
    responses=iter([candidate(9),candidate(5)])
    monkeypatch.setattr(isolation,'_execute',lambda *a,**k:next(responses))
    assert json.loads(isolation.execute('/api/v1/itineraries/generate','',b'{}').body)['metrics']['weighted_coverage']==9


def test_no_invalid_fallback(monkeypatch):
    responses=iter([JSONResponse({'status':'undetermined'}),isolation.unavailable('memory')])
    monkeypatch.setattr(isolation,'_execute',lambda *a,**k:next(responses))
    assert isolation.execute('/api/v1/itineraries/generate','',b'{}').status_code==503
