import json
from starlette.responses import JSONResponse
from backend import isolation
from backend.alternative_budget import solver_options


def test_preserve_alternatives_after_solver_failure(monkeypatch):
    candidate = {'validation': {'valid': True}, 'requires_approval': True}
    saved = JSONResponse({'status':'alternatives_found','alternatives':[candidate]})
    replies = iter([saved, isolation.unavailable('memory')])
    monkeypatch.setattr(isolation, '_execute', lambda *a, **k: next(replies))
    result = isolation.execute('/api/v1/itineraries/alternatives/from-incumbent', '', b'{}')
    assert result.status_code == 200
    assert json.loads(result.body)['alternatives'] == [candidate]


def test_invalid_candidate_not_preserved(monkeypatch):
    replies = iter([JSONResponse({'status':'alternatives_found','alternatives':[{'validation':{'valid':False}}]}), isolation.unavailable('memory')])
    monkeypatch.setattr(isolation, '_execute', lambda *a, **k: next(replies))
    assert isolation.execute('/api/v1/itineraries/alternatives', '', b'{}').status_code == 503


def test_default_solver_unchanged(monkeypatch):
    monkeypatch.delenv('SMARTTOUR_HYBRID_MODE', raising=False)
    assert solver_options() == {}


def test_large_trip_skips_solver_with_saved_alternatives(monkeypatch):
    candidate = {'validation': {'valid': True}, 'requires_approval': True}
    calls = []
    def execute(*args, **kwargs):
        calls.append(kwargs['mode'])
        return JSONResponse({'status':'alternatives_found','alternatives':[candidate]})
    monkeypatch.setattr(isolation, '_execute', execute)
    trip = dict(arrival_date='2026-12-09', departure_date='2026-12-15', selected={str(i):'preferred' for i in range(12)}, comfort={'enabled':True})
    assert isolation.execute('/api/v1/itineraries/alternatives','',json.dumps(trip).encode()).status_code == 200
    assert calls == ['alternative_greedy']
