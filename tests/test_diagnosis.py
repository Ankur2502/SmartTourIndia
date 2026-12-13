from types import SimpleNamespace
import pytest
from algorithms.diagnosis import diagnose, analyze

@pytest.fixture
def trip():
    return SimpleNamespace(selected={'A':'must','B':'preferred'})

def result(status, ids=(), valid=True):
    return dict(status=status, visits=[SimpleNamespace(activity_id=a) for a in ids], validation={'valid':valid})

@pytest.mark.parametrize('status,ids,valid,expected',[
    ('OPTIMAL', ['A','B'], True, 'complete'),
    ('FEASIBLE', ['A'], True, 'partial'),
    ('INFEASIBLE', [], False, 'infeasible'),
    ('UNKNOWN', [], False, 'undetermined'),
    ('INVALID_INPUT', [], False, 'invalid_input'),
    ('MODEL_INVALID', [], False, 'model_invalid'),
    ('OPTIMAL', ['B'], True, 'validation_failed'),
    ('FEASIBLE', ['A','B'], False, 'validation_failed'),
])
def test_outcome(trip,status,ids,valid,expected):
    assert diagnose(trip,result(status,ids,valid))['outcome']==expected

def test_generated_meals_not_coverage(trip):
    d=diagnose(trip,result('FEASIBLE',['A','MEAL','REST','A']))
    assert d['coverage_fraction']==0.5 and d['missing']==['B']
    assert not d['optimal'] and d['alternatives_needed']

def test_wrapper(trip,monkeypatch):
    r=result('OPTIMAL',['A','B'])
    monkeypatch.setattr('algorithms.diagnosis.generate',lambda t,**kw:r)
    assert analyze(trip,context=True)['result'] is r
