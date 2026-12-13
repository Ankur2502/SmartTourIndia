"""Controlled scalability sweeps and mandatory-conflict checks (offline)."""
import argparse, csv, json, platform, math
from pathlib import Path
from datetime import timedelta
from time import perf_counter
from experiments.benchmark import scenarios, measure
from core.trip_context import TripContext
from core.data_loader import load_city
from services.routing import build_matrices
from algorithms import optimizer


def cases():
    base = dict(scenarios())['overbooked'].model_dump()
    catalogue = load_city('varanasi')
    ids = sorted(catalogue[1], key=lambda x: (not x.startswith('V'), x))
    def make(name, n=15, days=1, limit=10, expected='quality', **changes):
        selected = {a: ('must' if i<2 else 'preferred' if i<10 else 'optional') for i,a in enumerate(ids[:n])}
        data = base | dict(selected=selected, departure_date=base['arrival_date']+timedelta(days=days-1), food_budget=5000) | changes
        return name, TripContext(**data), limit, expected
    result = [make(f'size_{n}',n=n) for n in (3,5,10,15,20)]
    result += [make(f'days_{d}',days=d) for d in (2,3,5,7)]
    result += [make(f'budget_{t}',limit=t) for t in (5,20,30)]
    result += [make('walking',mode='walking'), make('comfort',n=5,comfort=dict(enabled=True,enforce_rest=True,enforce_workload=True))]
    result += [make('mandatory_conflict',expected='infeasible',selected={'V01':'must','V02':'must'},arrival_minute=360,departure_minute=365,daily={'start':360,'end':365}), make('zero_food_budget',expected='infeasible',selected={'F01':'must'},food_budget=0)]
    return result


def classify(expected, row):
    if expected == 'infeasible':
        return 'pass' if row['status'].upper()=='INFEASIBLE' and not row['valid'] else 'fail' if row['valid'] else 'inconclusive'
    return 'pass' if row['valid'] else 'inconclusive' if row['status'].upper()=='UNKNOWN' else 'fail'


def run(repeats=3):
    if repeats<1: raise ValueError('Positive repeats required')
    for name,trip,limit,expected in cases():
        catalogue=load_city(trip.city); matrix=build_matrices(catalogue[0],trip.mode)
        for rep in range(1,repeats+1):
            start=perf_counter()
            result=optimizer.generate(trip,catalogue,matrix,time_limit=limit,objective_profile='context')
            row=dict(scenario=name,method='context',repeat=rep,runtime_seconds=round(perf_counter()-start,6),**measure(trip,result,catalogue,matrix))
            row.update(days=len(trip.days()),time_limit=limit,expected=expected,check=classify(expected,row))
            print(name,rep,row['status'],row['check'],flush=True)
            yield row


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--repeats',type=int,default=3); p.add_argument('--output',type=Path,default=Path('experiments/stress_results')); a=p.parse_args()
    if a.repeats<1: p.error('Positive repeats required')
    a.output.mkdir(parents=True,exist_ok=True)
    with (a.output/'runs.csv').open('w',newline='',encoding='utf-8') as f:
        w=None
        for row in run(a.repeats):
            if w is None: w=csv.DictWriter(f,fieldnames=list(row)); w.writeheader()
            w.writerow(row); f.flush()
    (a.output/'metadata.json').write_text(json.dumps(dict(python=platform.python_version(),platform=platform.platform(),repeats=a.repeats,routing='offline_estimate',weather='offline_requested',cases={n:dict(trip=t.model_dump(mode='json'),time_limit=l,expected=e) for n,t,l,e in cases()}),indent=2),encoding='utf-8')
if __name__=='__main__': main()
