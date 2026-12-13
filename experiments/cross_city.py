"""Paired cross-city benchmark with explicit official scope and offline inputs."""
import argparse
import csv
import json
import platform
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter
from importlib.metadata import version, PackageNotFoundError
from experiments.benchmark import METHODS, measure
from core.city_registry import registered_cities
from core.data_loader import load_city
from core.trip_context import TripContext
from services.routing import build_matrices
from algorithms import greedy, optimizer

CITIES = ('varanasi', 'jaipur', 'agra', 'ayodhya')

def scenarios():
    d = date(2026,12,9)
    official = registered_cities(include_experimental=False)
    for city in CITIES:
        if city not in official: raise ValueError(f'Missing official city: {city}')
        _, activities, *_ = load_city(city)
        sights = sorted(a.id for a in activities.values() if a.kind=='sightseeing')
        foods = sorted(a.id for a in activities.values() if a.kind=='food')
        events = sorted(a.id for a in activities.values() if a.kind=='event')
        small = dict(zip(sights[:4], ('must','must','preferred','optional')))
        large = {a: 'must' if i<2 else 'preferred' if i<6 else 'optional' for i,a in enumerate(sights)}
        mixed = {sights[0]:'must',foods[0]:'preferred',sights[2]:'optional'}
        mixed[events[0] if events else sights[1]]='must'
        base = dict(city=city,arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id=activities[sights[0]].location_ids[0],food_budget=2000,diet='vegetarian')
        cases = [('small',dict(selected=small)),('overbooked',dict(selected=large,daily={'start':540,'end':1020})),('three_days',dict(selected=large,departure_date=d+timedelta(days=2),food_budget=5000)),('comfort',dict(selected=small,comfort={'enabled':True,'enforce_rest':True,'enforce_workload':True})),('mixed',dict(selected=mixed)),('walking',dict(selected=small,mode='walking'))]
        for name, changes in cases:
            yield city, name, TripContext(**(base | changes))

def run(methods=METHODS,repeats=3,time_limit=10,progress=False):
    if repeats<1 or time_limit<=0 or not methods or len(set(methods))!=len(methods) or not set(methods)<=set(METHODS): raise ValueError('Invalid experiment settings')
    rows=[]
    for city,name,trip in scenarios():
        catalogue=load_city(city); matrix=build_matrices(catalogue[0],trip.mode)
        for rep in range(1,repeats+1):
            for method in methods:
                start=perf_counter()
                result=greedy.generate(trip,catalogue,matrix) if method=='greedy' else optimizer.generate(trip,catalogue,matrix,time_limit=time_limit,experience=method=='cp_experience',context=method=='cp_context')
                elapsed=perf_counter()-start
                rows.append(dict(city=city,case=name,scenario=f'{city}/{name}',method=method,repeat=rep,runtime_seconds=round(elapsed,6),**measure(trip,result,catalogue,matrix)))
                if progress: print(f'{len(rows)}/{24*repeats*len(methods)} {city}/{name} {method}: {result["status"]}',flush=True)
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--methods',nargs='+',choices=METHODS,default=METHODS); p.add_argument('--repeats',type=int,default=3); p.add_argument('--time-limit',type=float,default=10); p.add_argument('--output',type=Path,default=Path('experiments/cross_city_results')); a=p.parse_args()
    if any(m!='greedy' for m in a.methods):
        try: version('ortools')
        except PackageNotFoundError: p.error('OR-Tools required for CP-SAT')
    rows=run(a.methods,a.repeats,a.time_limit,True); a.output.mkdir(parents=True,exist_ok=True)
    with (a.output/'runs.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    metadata=dict(python=platform.python_version(),platform=platform.platform(),cities=CITIES,methods=list(a.methods),repeats=a.repeats,time_limit=a.time_limit,routing='offline_estimate',weather='offline_requested',scenarios={f'{c}/{n}':t.model_dump(mode='json') for c,n,t in scenarios()})
    (a.output/'metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
    print(f'{len(rows)} runs; {sum(r["valid"] for r in rows)} validated')
if __name__=='__main__': main()
