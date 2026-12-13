from algorithms import optimizer
from test_greedy import trip

def test_compact_solution_not_global_optimal(monkeypatch):
    t=trip(comfort={'enabled':True,'enforce_rest':True})
    calls=[]
    def solve(*args, **kw):
        calls.append(kw); return {'status':'OPTIMAL'}
    monkeypatch.setattr(optimizer,'_solve',solve)
    r=optimizer.generate(t)
    assert r['status']=='FEASIBLE' and calls[0]['rest_limit']==3

def test_compact_infeasible_retries_full(monkeypatch):
    t=trip(comfort={'enabled':True,'enforce_rest':True})
    calls=[]
    def solve(*args, **kw):
        calls.append(kw); return {'status':'INFEASIBLE' if len(calls)==1 else 'OPTIMAL'}
    monkeypatch.setattr(optimizer,'_solve',solve)
    assert optimizer.generate(t)['status']=='OPTIMAL'
    assert len(calls)==2 and 'rest_limit' not in calls[1]

def test_no_rest_uses_full_model(monkeypatch):
    calls=[]
    def solve(*args, **kw):
        calls.append(kw); return {'status':'OPTIMAL'}
    monkeypatch.setattr(optimizer,'_solve',solve)
    assert optimizer.generate(trip())['status']=='OPTIMAL'
    assert len(calls)==1 and 'rest_limit' not in calls[0]
