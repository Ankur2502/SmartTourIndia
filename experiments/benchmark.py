"""Run paired offline benchmarks; invalid schedules never count as successes."""
import argparse
import csv
import json
import platform
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter
from importlib.metadata import version, PackageNotFoundError
from core.trip_context import TripContext
from core.data_loader import load_city
from core.validator import validate
from core.temporal import preference_score
from services.routing import build_matrices
from algorithms import greedy, optimizer

METHODS = ('greedy', 'cp_route', 'cp_experience', 'cp_context')


def scenarios():
    d = date(2026, 12, 9)
    base = dict(arrival_date=d, departure_date=d, arrival_minute=360,
                departure_minute=1260, daily={'start':360,'end':1260},
                hotel_id='L01', food_budget=2000, diet='vegetarian')
    small = {'V01':'must','V02':'must','V03':'preferred','V04':'optional'}
    large = {f'V{i:02}': ('must' if i <= 2 else 'preferred' if i <= 10 else 'optional') for i in range(1,16)}
    comfort = {'enabled':True,'enforce_rest':True,'enforce_workload':True}
    cases = [('small',dict(selected=small)), ('overbooked',dict(selected=large,hotel_id='L12')),
             ('three_days',dict(selected=large,departure_date=d+timedelta(days=2),food_budget=5000)),
             ('comfort',dict(selected=small,comfort=comfort,hotel_id='L12')),
             ('event_food',dict(selected={'V01':'must','E01':'must','F01':'preferred','V03':'optional'})),
             ('walking',dict(selected=small,mode='walking'))]
    return [(name,TripContext(**(base | changes))) for name,changes in cases]


def measure(trip, result, catalogue, matrix):
    visits = result.get('visits', [])
    report = validate(trip, visits, catalogue, matrix)
    valid = bool(result.get('validation', {}).get('valid') if result.get('validation') else False) and report['valid']
    row = dict(status=result['status'], valid=valid, violations=len(report['errors']),
               selected=len(trip.selected), covered=None, coverage_pct=None, mandatory_covered=None,
               travel_minutes=None, distance_km=None, waiting_minutes=None, preference_pct=None, food_cost=None)
    if not valid:
        return row
    covered = set(trip.selected) & {v.activity_id for v in visits}
    travel = waiting = 0; distance = 0.0
    for day in trip.days():
        origin,dest = trip.endpoints(day)
        previous = origin; last = None
        for v in sorted((v for v in visits if v.day == day),key=lambda v:v.start):
            t = matrix['minutes'][previous][v.location_id]
            travel += t; distance += matrix['distance_km'][previous][v.location_id]
            if last is not None: waiting += v.start-last-t
            previous,last = v.location_id,v.end
        travel += matrix['minutes'][previous][dest]; distance += matrix['distance_km'][previous][dest]
    scores = [preference_score(catalogue[1][v.activity_id],v.start,v.end-v.start) for v in visits if v.activity_id in covered]
    row.update(covered=len(covered),coverage_pct=100*len(covered)/len(trip.selected) if trip.selected else 100,
               mandatory_covered=sum(trip.selected[a]=='must' for a in covered),travel_minutes=travel,
               distance_km=round(distance,3),waiting_minutes=waiting,preference_pct=100*sum(scores)/len(scores) if scores else None,
               food_cost=report['food_cost_inr'])
    return row


def run(methods=METHODS, repeats=1, time_limit=10):
    if repeats < 1 or time_limit <= 0: raise ValueError('Positive repeats and time limit required')
    rows=[]
    for name,trip in scenarios():
        catalogue=load_city(trip.city); matrix=build_matrices(catalogue[0],trip.mode)
        for rep in range(1,repeats+1):
            for method in methods:
                started=perf_counter()
                if method=='greedy': result=greedy.generate(trip,catalogue,matrix)
                elif method in METHODS: result=optimizer.generate(trip,catalogue,matrix,time_limit=time_limit,experience=method=='cp_experience',context=method=='cp_context')
                else: raise ValueError(f'Unknown method: {method}')
                elapsed=perf_counter()-started
                rows.append(dict(scenario=name,method=method,repeat=rep,runtime_seconds=round(elapsed,6),**measure(trip,result,catalogue,matrix)))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--methods',nargs='+',choices=METHODS,default=METHODS)
    p.add_argument('--repeats',type=int,default=1); p.add_argument('--time-limit',type=float,default=10)
    p.add_argument('--output',type=Path,default=Path('experiments/results'))
    args=p.parse_args()
    if any(m!='greedy' for m in args.methods):
        try: version('ortools')
        except PackageNotFoundError: p.error('OR-Tools is required for CP-SAT; use project virtual environment or --methods greedy')
    rows=run(args.methods,args.repeats,args.time_limit)
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/'runs.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    metadata=dict(python=platform.python_version(),platform=platform.platform(),methods=list(args.methods),repeats=args.repeats,time_limit=args.time_limit,routing='offline_estimate',weather='offline_requested',scenarios={n:t.model_dump(mode='json') for n,t in scenarios()})
    (args.output/'metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(f'{len(rows)} runs saved to {args.output}; {sum(r["valid"] for r in rows)} validated')

if __name__=='__main__': main()
