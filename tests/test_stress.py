from experiments.stress import cases, classify

def test_stress_cases():
    c=cases(); assert len(c)==16; assert len({x[0] for x in c})==16
    assert [len(t.selected) for n,t,l,e in c if n.startswith('size_')]==[3,5,10,15,20]

def test_stress_sweeps():
    c=cases(); assert [len(t.days()) for n,t,l,e in c if n.startswith('days_')]==[2,3,5,7]
    assert [l for n,t,l,e in c if n.startswith('budget_')]==[5,20,30]

def test_stress_classification():
    assert classify('infeasible',dict(status='INFEASIBLE',valid=False))=='pass'
    assert classify('infeasible',dict(status='UNKNOWN',valid=False))=='inconclusive'
    assert classify('infeasible',dict(status='FEASIBLE',valid=True))=='fail'
    assert classify('quality',dict(status='FEASIBLE',valid=True))=='pass'
