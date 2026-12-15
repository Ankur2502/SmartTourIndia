from backend import isolation


def test_memory_admission(monkeypatch):
    monkeypatch.setattr(isolation, 'memory_current', lambda: isolation.LIMIT)
    assert isolation.execute('/api/v1/itineraries/generate', '', b'{}').status_code == 503


def test_worker_preserves_validation(monkeypatch):
    monkeypatch.setattr(isolation, 'memory_current', lambda: 0)
    result = isolation.execute('/api/v1/itineraries/generate', '', b'{}')
    assert result.status_code == 422
    assert b'request_validation_failed' in result.body


def test_worker_timeout(monkeypatch):
    monkeypatch.setattr(isolation, 'memory_current', lambda: 0)
    monkeypatch.setattr(isolation, 'TIMEOUT', 0)
    assert isolation.execute('/api/v1/itineraries/generate', '', b'{}').status_code == 503
