from experiments.objectives import PROFILES
from experiments import ablation
import pytest

def test_profiles():
    assert len(PROFILES)==6
    assert PROFILES['context']==PROFILES['coverage_first']
    assert PROFILES['waiting'][0]==0

def test_invalid_budget():
    with pytest.raises(ValueError): ablation.run(0,10)

def test_paired_dispatch(monkeypatch):
    from types import SimpleNamespace
    trip=SimpleNamespace(city='varanasi',mode='road')
    monkeypatch.setattr(ablation,'scenarios',lambda:[('sample',trip)])
    monkeypatch.setattr(ablation,'load_city',lambda city: ({},))
    monkeypatch.setattr(ablation,'build_matrices',lambda *a:{})
    monkeypatch.setattr(ablation,'measure',lambda *a:{'valid':True})
    calls=[]
    def generate(*a,**kw): calls.append(kw); return {}
    monkeypatch.setattr(ablation.optimizer,'generate',generate)
    rows=ablation.run(2,5)
    assert len(rows)==12
    assert [c['objective_profile'] for c in calls]==list(PROFILES)*2
    assert all(c['time_limit']==5 for c in calls)
