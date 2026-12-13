"""Deterministic insertion heuristic; failure is not proof of infeasibility."""
from datetime import date
from core.data_loader import load_city
from core.trip_context import TripContext, Visit
from core.temporal import feasible_starts, preference_score
from core.validator import validate
from services.routing import build_matrices
from core.food_catalogue import food_catalogue


def generate(trip, catalogue=None, matrices=None):
    catalogue = catalogue or load_city(trip.city)
    locations, activities, hours, events, _ = catalogue
    food = food_catalogue(activities)
    matrix = matrices if matrices is not None else build_matrices(locations, trip.mode)
    if trip.comfort.enabled:
        from algorithms.comfort_greedy import generate as comfort_generate
        return comfort_generate(trip, catalogue, matrix)
    rows = {d: [] for d in trip.days()}; spent = 0; omitted = {}
    def travel(a,b):
        v = matrix['minutes'].get(a,{}).get(b)
        return v if type(v) is int and v >= 0 else None
    def order(aid):
        a=activities.get(aid)
        return ({'must':0,'preferred':1,'optional':2}[trip.selected[aid]], 0 if a and a.kind=='event' else 1, aid)
    for aid in sorted(trip.selected,key=order):
        a=activities.get(aid)
        if a is None:
            omitted[aid]='unknown_activity'; continue
        cost=0
        if a.kind=='food':
            if aid not in food or trip.allergies or (trip.diet!='any' and trip.diet not in a.dietary_tags):
                omitted[aid]='dietary_or_unknown_cost'; continue
            cost=food[aid][0]
            if spent+cost>trip.food_budget:
                omitted[aid]='budget'; continue
        best=None
        for day, visits in rows.items():
            lo,hi=trip.window(day); origin,dest=trip.endpoints(day)
            if lo>=hi: continue
            for loc in a.location_ids:
                duration=a.recommended_duration
                ranges=feasible_starts(a,loc,day,hours,events,(lo,hi),duration)
                for i in range(len(visits)+1):
                    prev=visits[i-1] if i else None; nxt=visits[i] if i<len(visits) else None
                    p=prev.location_id if prev else origin; q=nxt.location_id if nxt else dest
                    t1,t2,old=travel(p,loc),travel(loc,q),travel(p,q)
                    if None in (t1,t2,old): continue
                    for x,y in ranges:
                        start=max(x,(prev.end if prev else lo)+t1)
                        latest=min(y,(nxt.start if nxt else hi)-t2-duration)
                        if start>latest: continue
                        # Evaluate every integer start to maximize preference, then prefer earlier starts.
                        s=min(range(start,latest+1),key=lambda s:(-preference_score(a,s,duration),s))
                        key=(t1+t2-old,-preference_score(a,s,duration),day,s,loc,i)
                        if best is None or key<best[0]: best=(key,day,i,Visit(activity_id=aid,location_id=loc,day=day,start=s,end=s+duration))
        if best is None: omitted[aid]='no_greedy_insertion'; continue
        _,day,i,v=best; rows[day].insert(i,v); spent+=cost
    visits=[v for day in rows for v in rows[day]]
    report=validate(trip,visits,catalogue,matrix)
    return {'status':'valid' if report['valid'] else 'heuristic_incomplete_or_invalid','visits':visits,'omitted':omitted,'validation':report}

if __name__=='__main__':
    d=date(2026,12,5)
    trip=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must','E01':'must','V03':'preferred','F01':'preferred','V10':'optional'},food_budget=500)
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--comfort',action='store_true'); parser.add_argument('--rest',action='store_true'); parser.add_argument('--workload',action='store_true'); args=parser.parse_args()
    from core.comfort import ComfortPolicy
    trip.comfort=ComfortPolicy(enabled=args.comfort or args.rest or args.workload,enforce_rest=args.rest,enforce_workload=args.workload)
    result=generate(trip); activities=load_city()[1]
    for v in result['visits']:
        print(f'{v.day} {v.start//60:02}:{v.start%60:02}-{v.end//60:02}:{v.end%60:02} {activities[v.activity_id].name if v.activity_id in activities else v.activity_id} ({v.location_id})')
    print('Status:',result['status']); print('Omitted:',result['omitted']); print('Validation:',result['validation'])
