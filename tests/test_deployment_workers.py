from algorithms.optimizer import solver_workers


def test_default_solver_workers(monkeypatch):
    monkeypatch.delenv('SMARTTOUR_SOLVER_WORKERS', raising=False)
    assert solver_workers() == 4


def test_host_solver_workers(monkeypatch):
    for value, expected in [('1', 1), ('0', 1), ('99', 4), ('bad', 4)]:
        monkeypatch.setenv('SMARTTOUR_SOLVER_WORKERS', value)
        assert solver_workers() == expected
