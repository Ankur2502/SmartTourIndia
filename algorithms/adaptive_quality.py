"""Bounded, coverage-preserving local search for production heuristic plans."""
import time
from core.validator import validate
from core.temporal import feasible_starts, preference_score
from services.weather import Forecast, assess
from algorithms.comfort_quality import route_metrics


def metrics(trip, visits, catalogue, matrix, report, forecast=None):
    forecast = forecast or Forecast({}, 'offline_requested')
    activities = catalogue[1]
    travel, waiting = route_metrics(trip, visits, matrix)
    experience = sum(round(100*preference_score(activities[v.activity_id], v.start, v.end-v.start)) for v in visits if v.activity_id in activities)
    weather = sum(round(100-assess(forecast,v.day,v.start,v.end-v.start,activities[v.activity_id].environment)['score']) for v in visits if v.activity_id in activities)
    loads = list(report['daily_active_minutes'].values())
    spread = max(loads)-min(loads) if loads else 0
    score = 2*experience-2*weather-travel-waiting-{'relaxed':2,'balanced':1,'packed':0}[trip.pace]*spread
    return dict(travel_minutes=travel, waiting_minutes=waiting, experience_points=experience, weather_penalty=weather, active_workload_spread=spread, adaptive_quality_score=score)


def improve(trip, visits, catalogue, matrix, forecast=None, *, seconds=2, max_trials=400):
    rows = sorted(visits,key=lambda v:(v.day,v.start))
    report = validate(trip,rows,catalogue,matrix)
    if not report['valid']:
        return rows,report,{}
    best = metrics(trip,rows,catalogue,matrix,report,forecast)
    initial = best.copy(); deadline=time.monotonic()+seconds; trials=0; accepted=0
    _,activities,hours,events,_=catalogue
    for _ in range(2):
        changed=False
        # Try moving visits from busiest days first; generic meal/rest reservations stay fixed.
        ordered=sorted((v for v in rows if v.activity_id in activities),key=lambda v:(-report['daily_active_minutes'][v.day.isoformat()],v.day,v.start))
        for v in ordered:
            if v not in rows: continue
            a=activities[v.activity_id]; dur=v.end-v.start
            base=[r for r in rows if r!=v]
            days=sorted(trip.days(),key=lambda d:(report['daily_active_minutes'][d.isoformat()],d))
            for day in days:
                daily=sorted((r for r in base if r.day==day),key=lambda r:r.start)
                lo,hi=trip.window(day); origin,dest=trip.endpoints(day)
                for loc in a.location_ids:
                    ranges=feasible_starts(a,loc,day,hours,events,(lo,hi),dur)
                    for i in range(len(daily)+1):
                        prev=daily[i-1] if i else None; nxt=daily[i] if i<len(daily) else None
                        t1=matrix['minutes'][prev.location_id if prev else origin][loc]; t2=matrix['minutes'][loc][nxt.location_id if nxt else dest]
                        for x,y in ranges:
                            low=max(x,(prev.end if prev else lo)+t1); high=min(y,(nxt.start if nxt else hi)-t2-dur)
                            if low>high: continue
                            for start in sorted({low,high,(low+high)//2}):
                                if trials>=max_trials or time.monotonic()>=deadline:
                                    return rows,report,dict(best,adaptive_trials=trials,adaptive_moves=accepted,adaptive_initial_score=initial['adaptive_quality_score'])
                                trials+=1
                                new=v.model_copy(update={'day':day,'location_id':loc,'start':start,'end':start+dur})
                                trial=sorted(base+[new],key=lambda r:(r.day,r.start))
                                check=validate(trip,trial,catalogue,matrix)
                                if not check['valid']: continue
                                q=metrics(trip,trial,catalogue,matrix,check,forecast)
                                if q['travel_minutes'] <= initial['travel_minutes'] and q['adaptive_quality_score']>best['adaptive_quality_score']:
                                    rows,report,best=trial,check,q; accepted+=1; changed=True
            # The base excludes exactly one visit, so every accepted trial preserves coverage.
        if not changed: break
    return rows,report,dict(best,adaptive_trials=trials,adaptive_moves=accepted,adaptive_initial_score=initial['adaptive_quality_score'])
