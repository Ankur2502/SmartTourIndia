"""Paired objective ablation; outputs separate from the baseline benchmark."""
import argparse, csv, json, platform
from pathlib import Path
from time import perf_counter
from experiments.benchmark import scenarios, measure
from experiments.objectives import PROFILES
from algorithms import optimizer
from core.data_loader import load_city
from services.routing import build_matrices

def run(repeats=3,time_limit=10):
    if repeats<1 or time_limit<=0: raise ValueError('Positive repeats and time limit required')
    rows=[]
    for name,trip in scenarios():
        catalogue=load_city(trip.city); matrix=build_matrices(catalogue[0],trip.mode)
        for rep in range(1,repeats+1):
            for profile in PROFILES:
                start=perf_counter()
                result=optimizer.generate(trip,catalogue,matrix,time_limit=time_limit,objective_profile=profile)
                rows.append(dict(scenario=name,method=profile,repeat=rep,runtime_seconds=round(perf_counter()-start,6),**measure(trip,result,catalogue,matrix)))
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repeats',type=int,default=3); p.add_argument('--time-limit',type=float,default=10)
    p.add_argument('--output',type=Path,default=Path('experiments/ablation_results')); a=p.parse_args()
    rows=run(a.repeats,a.time_limit); a.output.mkdir(parents=True,exist_ok=True)
    with (a.output/'runs.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (a.output/'metadata.json').write_text(json.dumps(dict(profiles=PROFILES,repeats=a.repeats,time_limit=a.time_limit,python=platform.python_version(),routing='offline_estimate',weather='offline_requested',scenarios={n:t.model_dump(mode='json') for n,t in scenarios()}),indent=2),encoding='utf-8')
    print(f'{len(rows)} runs; {sum(r["valid"] for r in rows)} validated')
if __name__=='__main__': main()
