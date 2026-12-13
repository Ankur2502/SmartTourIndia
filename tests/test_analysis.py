import pytest
from experiments.analyze import summarize, METRICS, write_results

def row(rep,valid,value):
    return dict(scenario='small',method='greedy',repeat=str(rep),valid=str(valid),**{m:str(value) for m in METRICS})

def test_invalid_excluded():
    r=summarize([row(1,True,10),row(2,False,30)])[0]
    assert r['coverage_pct_mean']==10 and r['runtime_seconds_mean']==20 and r['validation_pct']==50

def test_duplicate_rejected():
    with pytest.raises(ValueError): summarize([row(1,True,10),row(1,True,10)])

def test_outputs(tmp_path):
    r=summarize([row(1,False,10)])
    assert r[0]['coverage_pct_mean'] is None
    write_results(r,tmp_path)
    assert (tmp_path/'summary.csv').exists() and len(list(tmp_path.glob('*.png')))==6
