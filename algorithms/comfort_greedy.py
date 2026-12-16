"""Deterministic comfort-aware insertion heuristic, independent of CP-SAT."""
from core.trip_context import Visit
from core.validator import validate
from core.meal_planning import requirements, meal_id, qualifies
from core.rest_planning import rest_ids
from core.temporal import feasible_starts, preference_score
from core.food_catalogue import food_catalogue


def generate(trip, catalogue, matrix):
    locations, activities, hours, events, _ = catalogue
    food = food_catalogue(activities)
    rows=[]; omitted={}
    def comfort_locations(day):
        return sorted(({trip.hotel_id,*trip.endpoints(day)} | {loc for aid in trip.selected if aid in activities for loc in activities[aid].location_ids}) & locations.keys())
    def report(v): return validate(trip,v,catalogue,matrix)
    def error_codes(r): return {e['code'] for e in r['errors']} - {'missing_must','missing_meal'}
    def errors(v): return error_codes(report(v))
    def travel(a,b):
        v=matrix['minutes'].get(a,{}).get(b)
        return v if type(v) is int and v>=0 else None
    def candidates(base,day,aid,loc,duration,ranges,activity=None):
        daily=sorted((v for v in base if v.day==day),key=lambda v:v.start)
        lo,hi=trip.window(day); origin,dest=trip.endpoints(day)
        for i in range(len(daily)+1):
            prev=daily[i-1] if i else None; nxt=daily[i] if i<len(daily) else None
            p=prev.location_id if prev else origin; q=nxt.location_id if nxt else dest
            t1,t2,old=travel(p,loc),travel(loc,q),travel(p,q)
            if None in (t1,t2,old): continue
            for x,y in ranges:
                low=max(x,(prev.end if prev else lo)+t1); high=min(y,(nxt.start if nxt else hi)-t2-duration)
                if low>high: continue
                # Sample endpoints and 15-minute increments; this is a heuristic.
                for s in sorted({low,high,*range(low,high+1,15)}):
                    score=preference_score(activity,s,duration) if activity else 0
                    yield (t1+t2-old,-score,day,s,loc),Visit(activity_id=aid,location_id=loc,day=day,start=s,end=s+duration)
    def repair(base,day):
        # Add nearby rests only if they reduce the number of continuous violations.
        for aid in rest_ids(trip,day):
            r=report(base); n=sum(e['code']=='continuous_activity' for e in r['errors'])
            if not n: break
            if aid in {v.activity_id for v in base}: continue
            p=trip.comfort.resolved(trip.pace); lo,hi=trip.window(day); best=None
            for loc in comfort_locations(day):
              for key,v in candidates(base,day,aid,loc,p.rest_minutes,[(lo,hi-p.rest_minutes)]):
                trial=base+[v]; rr=report(trial); count=sum(e['code']=='continuous_activity' for e in rr['errors'])
                if count>=n or error_codes(rr)-{'continuous_activity'}: continue
                k=(count,key)
                if best is None or k<best[0]: best=(k,trial)
            if best is None: break
            base=best[1]
        return base
    # Reserve required meals before optional sightseeing. Local meals can replace reservations.
    for day in trip.days():
        for name,p in requirements(trip,day).items():
            options=[]
            for aid in sorted(trip.selected,key=lambda a:({'must':0,'preferred':1,'optional':2}[trip.selected[a]],a)):
                a=activities.get(aid)
                if not a or aid in {v.activity_id for v in rows} or food.get(aid,(None,None))[1]!=name or trip.allergies or (trip.diet!='any' and trip.diet not in a.dietary_tags): continue
                dur=a.recommended_duration
                for loc in a.location_ids:
                    ranges=feasible_starts(a,loc,day,hours,events,trip.window(day),dur)
                    for key,v in candidates(rows,day,aid,loc,dur,ranges,a):
                        if qualifies(aid,v.start,v.end,name,p,food): options.append(((0,{'must':0,'preferred':1,'optional':2}[trip.selected[aid]],key),v))
            for loc in comfort_locations(day):
                for key,v in candidates(rows,day,meal_id(day,name),loc,p.duration,[(p.window.start,p.window.end-p.duration)]): options.append(((1,0,key),v))
            for _,v in sorted(options,key=lambda x:x[0]):
                trial=repair(rows+[v],day)
                if not errors(trial): rows=trial; break
    for aid in sorted(trip.selected,key=lambda a:({'must':0,'preferred':1,'optional':2}[trip.selected[a]],0 if a in activities and activities[a].kind=='event' else 1,a)):
        if aid in {v.activity_id for v in rows}: continue
        a=activities.get(aid)
        if a is None: omitted[aid]='unknown_activity'; continue
        options=[]
        for day in trip.days():
            for loc in a.location_ids:
                dur=a.recommended_duration
                # Try existing meal placements and a nearby-area relocation.
                moved=[v.model_copy(update={"location_id":loc}) if v.day==day and v.activity_id.startswith("MEAL:") else v for v in rows]
                for base in (rows,moved):
                    if errors(base)-{"continuous_activity"}: continue
                    for key,v in candidates(base,day,aid,loc,dur,feasible_starts(a,loc,day,hours,events,trip.window(day),dur),a): options.append((key,v,base))
        for _,v,base in sorted(options,key=lambda x:x[0]):
            trial=repair(base+[v],v.day)
            if not errors(trial): rows=trial; break
        else: omitted[aid]='no_comfort_greedy_insertion'
    rows.sort(key=lambda v:(v.day,v.start,v.activity_id)); r=report(rows)
    return dict(status='valid' if r['valid'] else 'heuristic_incomplete_or_invalid',visits=rows,omitted=omitted,validation=r)
