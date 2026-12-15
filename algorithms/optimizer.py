"""CP-SAT V1: weighted coverage, then directed travel minimization."""
import os
from datetime import date
from core.data_loader import load_city
from core.trip_context import TripContext, Visit
from core.temporal import feasible_starts, preference_score
from core.validator import validate
from services.routing import build_matrices
from core.food_catalogue import food_catalogue
from core.meal_planning import requirements, meal_id
from core.rest_planning import rest_ids, is_break


def arc_possible(minutes, origins, destinations, limit):
    """Necessary temporal condition; never assumes triangle inequality."""
    return limit >= 0 and any(type(t) is int and 0 <= t <= limit
        for a in origins for b in destinations
        for t in [minutes.get(a, {}).get(b)])


def solver_workers():
    """Keep the local benchmark default; allow constrained hosting overrides."""
    try:
        return max(1, min(4, int(os.getenv('SMARTTOUR_SOLVER_WORKERS', '4'))))
    except ValueError:
        return 4


def generate(trip, catalogue=None, matrices=None, time_limit=30, experience=False, context=False, forecast=None, objective_profile=None, hints=None):
    """Try a compact rest model first; never infer infeasibility from it."""
    from time import monotonic
    if time_limit <= 0: raise ValueError('Positive time limit required')
    started = monotonic()
    compact = any(len(rest_ids(trip, day)) > 3 for day in trip.days())
    args = (trip, catalogue, matrices)
    if compact:
        result = _solve(*args, time_limit=time_limit * 0.65, experience=experience,
                        context=context, forecast=forecast, rest_limit=3, objective_profile=objective_profile, hints=hints)
        if result['status'] in ('OPTIMAL', 'FEASIBLE'):
            result['status'] = 'FEASIBLE'  # optimality in restricted model is not global
            result['search_scope'] = 'compact_rest_model'
            return result
        if result['status'] in ('INVALID_INPUT', 'MODEL_INVALID', 'VALIDATION_FAILED'):
            return result
    remaining = time_limit - (monotonic() - started)
    if remaining <= 0:
        return dict(status='UNKNOWN', visits=[], omitted=dict.fromkeys(trip.selected,'UNKNOWN'), validation=None)
    return _solve(*args, time_limit=remaining, experience=experience, context=context, forecast=forecast, objective_profile=objective_profile, hints=hints)


def _solve(trip, catalogue=None, matrices=None, time_limit=30, experience=False, context=False, forecast=None, rest_limit=None, objective_profile=None, hints=None):
    from ortools.sat.python import cp_model
    from services.weather import Forecast, assess
    forecast = forecast if forecast is not None else Forecast({}, "offline_requested")
    if objective_profile is not None:
        from experiments.objectives import PROFILES
        profile = PROFILES[objective_profile]
        context = True
        experience = profile[0] > 0
    else:
        profile = None
        experience = experience or context
    if time_limit <= 0: raise ValueError('Positive time limit required')
    catalogue = catalogue or load_city(trip.city)
    locations, activities, hours, events, _ = catalogue
    food = food_catalogue(activities)
    matrix = matrices if matrices is not None else build_matrices(locations, trip.mode)
    def failure(status):
        return dict(status=status, visits=[], omitted=dict.fromkeys(trip.selected,status), validation=None)
    if matrix.get('mode') != trip.mode or any(a not in activities for a in trip.selected):
        return failure('INVALID_INPUT')
    m=cp_model.CpModel(); choices={a:[] for a in trip.selected}; nodes=[]; costs=[]; travel_terms=[]; bound=0; experience_terms=[]; experience_bound=0; weather_terms=[]; weather_bound=0; waits=[]; loads=[]
    def travel(a,b):
        t=matrix['minutes'].get(a,{}).get(b)
        return t if type(t) is int and t>=0 else None
    max_route=max((v for row in matrix["minutes"].values() for v in row.values() if type(v) is int and v>=0),default=0)
    location_ids=sorted(locations)
    location_index={loc:i for i,loc in enumerate(location_ids)}
    def flexible_location(label, candidates):
        return m.new_int_var_from_domain(cp_model.Domain.from_values([location_index[x] for x in candidates]),label)
    def arc_travel(a,b,e,label,limit):
        # Fixed arcs retain the original compact formulation. Flexible arcs
        # use a conditional table, including only reachable location pairs.
        if isinstance(a,str) and isinstance(b,str):
            t=travel(a,b)
            if t is None or t>limit: m.add(e==0); return 0,0
            return t,t*e
        av=[a] if isinstance(a,str) else candidates
        bv=[b] if isinstance(b,str) else candidates
        pairs=[(x,y,travel(x,y)) for x in av for y in bv if travel(x,y) is not None and travel(x,y)<=limit]
        if not pairs: m.add(e==0); return 0,0
        t=m.new_int_var(0,max(v for x,y,v in pairs),label)
        variables=([a] if not isinstance(a,str) else [])+([b] if not isinstance(b,str) else [])+[t]
        tuples=[tuple(([location_index[x]] if not isinstance(a,str) else [])+([location_index[y]] if not isinstance(b,str) else [])+[v]) for x,y,v in pairs]
        m.add_allowed_assignments(variables,tuples).only_enforce_if(e)
        m.add(t==0).only_enforce_if(e.Not())
        return t,t
    comfort_policy=trip.comfort.resolved(trip.pace)
    rest_enabled=comfort_policy.enabled and comfort_policy.enforce_rest
    workload_enabled=comfort_policy.enabled and comfort_policy.enforce_workload
    active_loads=[]
    rest_terms=[]
    for day in trip.days():
        travel_offset=len(travel_terms)
        lo,hi=trip.window(day); origin,dest=trip.endpoints(day)
        if origin not in locations or dest not in locations: return failure('INVALID_INPUT')
        start_bounds={}; local=[]; arcs=[]; meal_options={name:[] for name in requirements(trip,day)}
        for aid in sorted(trip.selected):
            a=activities[aid]; duration=a.recommended_duration
            if a.kind=='food' and (aid not in food or trip.allergies or (trip.diet!='any' and trip.diet not in a.dietary_tags)): continue
            for loc in a.location_ids:
                ranges=feasible_starts(a,loc,day,hours,events,(lo,hi),duration) if lo<hi else []
                if not ranges: continue
                k=len(local)+1; p=m.new_bool_var(f'p_{day}_{k}'); s=m.new_int_var_from_domain(cp_model.Domain.from_intervals(ranges),f's_{day}_{k}')
                start_bounds[k]=(min(x[0] for x in ranges),max(x[1] for x in ranges))
                n=(aid,loc,p,s,duration); local.append(n); nodes.append((day,n)); choices[aid].append(p)
                if experience:
                    values = [(start, round(100 * preference_score(a, start, duration)))
                              for start in sorted({v for low, high in ranges for v in range(low, high+1)})]
                    raw = m.new_int_var(0, 100, f'raw_{day}_{k}')
                    earned = m.new_int_var(0, 100, f'earned_{day}_{k}')
                    if len({v for _,v in values}) == 1: m.add(raw == values[0][1])
                    else: m.add_allowed_assignments([s, raw], values)
                    m.add(earned == raw).only_enforce_if(p)
                    m.add(earned == 0).only_enforce_if(p.Not())
                    experience_terms.append(earned); experience_bound += 100
                if context:
                    vals=[(v, round(100-assess(forecast,day,v,duration,a.environment)["score"])) for v in sorted({v for low,high in ranges for v in range(low,high+1)})]
                    raw_w=m.new_int_var(0,100,f"weather_raw_{day}_{k}"); w=m.new_int_var(0,100,f"weather_{day}_{k}")
                    if len({v for _,v in vals}) == 1: m.add(raw_w == vals[0][1])
                    else: m.add_allowed_assignments([s,raw_w],vals)
                    m.add(w==raw_w).only_enforce_if(p); m.add(w==0).only_enforce_if(p.Not())
                    weather_terms.append(w); weather_bound+=100
                if a.kind=='food': costs.append(round(food[aid][0]*100)*p)
                arcs.append((k,k,p.Not()))
                for name, policy in requirements(trip,day).items():
                    if food.get(aid,(None,None))[1]!=name or duration<policy.duration: continue
                    eligible=m.new_bool_var(f'meal_eligible_{day}_{k}_{name}')
                    m.add_implication(eligible,p)
                    m.add(s>=policy.window.start).only_enforce_if(eligible)
                    m.add(s+duration<=policy.window.end).only_enforce_if(eligible)
                    meal_options[name].append(eligible)
        candidates=sorted({origin,dest,trip.hotel_id} | {n[1] for n in local})
        if any(x not in locations for x in candidates): return failure("INVALID_INPUT")
        for name, policy in requirements(trip,day).items():
            aid=meal_id(day,name); dur=policy.duration
            if trip.hotel_id not in locations: return failure('INVALID_INPUT')
            k=len(local)+1; p=m.new_bool_var(f'generic_{day}_{name}')
            s=m.new_int_var(max(lo,policy.window.start),min(hi,policy.window.end)-dur,f'meal_start_{day}_{name}')
            start_bounds[k]=(max(lo,policy.window.start),min(hi,policy.window.end)-dur)
            n=(aid,flexible_location(f"meal_loc_{day}_{name}",candidates),p,s,dur); local.append(n); nodes.append((day,n)); arcs.append((k,k,p.Not()))
            costs.append(round(policy.estimated_cost*100)*p)
            m.add(sum(meal_options[name])+p==1)
            # If a qualifying local visit exists, prohibit duplicate generic meal.
            for i,(bid,bloc,bp,bs,bd) in enumerate(local[:-1]):
                if food.get(bid,(None,None))[1]!=name or bd<dur: continue
                before=m.new_bool_var(f'before_{day}_{name}_{i}'); after=m.new_bool_var(f'after_{day}_{name}_{i}')
                m.add(bs<policy.window.start).only_enforce_if(before)
                m.add(bs+bd>policy.window.end).only_enforce_if(after)
                m.add_bool_or([bp.Not(),p.Not(),before,after])
        if rest_enabled:
            previous_rest=None
            for aid in rest_ids(trip,day)[:rest_limit]:
                k=len(local)+1; p=m.new_bool_var(f'rest_{day}_{k}')
                s=m.new_int_var(lo,hi-comfort_policy.rest_minutes,f'rest_start_{day}_{k}')
                start_bounds[k]=(lo,hi-comfort_policy.rest_minutes)
                n=(aid,flexible_location(f"rest_loc_{day}_{k}",candidates),p,s,comfort_policy.rest_minutes)
                local.append(n); nodes.append((day,n)); arcs.append((k,k,p.Not())); rest_terms.append(p)
                if previous_rest is not None:
                    pp,ps=previous_rest
                    m.add_implication(p,pp); m.add(s>=ps+comfort_policy.rest_minutes).only_enforce_if(p)
                previous_rest=(p,s)
            active={i:m.new_int_var(0,comfort_policy.max_continuous_minutes,f'active_{day}_{i}') for i in range(1,len(local)+1)}
        if context:
            load=m.new_int_var(0,1440,f"load_{day}"); m.add(load==sum(n[2]*n[4] for n in local)); loads.append(load)
        empty=m.new_bool_var(f'empty_{day}'); arcs.append((0,0,empty))
        m.add(sum(n[2] for n in local)==0).only_enforce_if(empty)
        m.add(sum(n[2] for n in local)>=1).only_enforce_if(empty.Not())
        direct=travel(origin,dest) if origin!=dest else 0
        if direct is None or lo+direct>hi and origin!=dest: m.add(empty==0)
        else: travel_terms.append(direct*empty); bound+=direct
        if rest_enabled and direct is not None and direct>comfort_policy.max_continuous_minutes: m.add(empty==0)
        def possible(a,b,limit):
            return arc_possible(matrix["minutes"], [a] if isinstance(a,str) else candidates,
                                [b] if isinstance(b,str) else candidates,limit)
        for i,(aid,loc,p,s,dur) in enumerate(local,1):
            reset=rest_enabled and is_break(aid,dur,comfort_policy,food)
            first_limit=start_bounds[i][1]-lo
            last_limit=hi-start_bounds[i][0]-dur
            if possible(origin,loc,first_limit):
                e=m.new_bool_var(f'first_{day}_{i}'); t,term=arc_travel(origin,loc,e,f"first_travel_{day}_{i}",first_limit); arcs.append((0,i,e)); m.add(s>=lo+t).only_enforce_if(e); travel_terms.append(term); bound+=max_route
                if rest_enabled:
                    m.add(active[i]==(0 if reset else t+dur)).only_enforce_if(e)
                    m.add(t<=comfort_policy.max_continuous_minutes).only_enforce_if(e)
            if possible(loc,dest,last_limit):
                e=m.new_bool_var(f'last_{day}_{i}'); t,term=arc_travel(loc,dest,e,f"last_travel_{day}_{i}",last_limit); arcs.append((i,0,e)); m.add(s+dur+t<=hi).only_enforce_if(e); travel_terms.append(term); bound+=max_route
                if rest_enabled: m.add(active[i]+t<=comfort_policy.max_continuous_minutes).only_enforce_if(e)
            for j,(bid,bloc,bp,bs,bd) in enumerate(local,1):
                if i==j or aid==bid: continue
                limit=start_bounds[j][1]-start_bounds[i][0]-dur
                if not possible(loc,bloc,limit): continue
                e=m.new_bool_var(f'arc_{day}_{i}_{j}'); t,term=arc_travel(loc,bloc,e,f"travel_{day}_{i}_{j}",limit); arcs.append((i,j,e)); m.add(bs>=s+dur+t).only_enforce_if(e); travel_terms.append(term); bound+=max_route
                if rest_enabled:
                    m.add(active[i]+t<=comfort_policy.max_continuous_minutes).only_enforce_if(e)
                    m.add(active[j]==(0 if is_break(bid,bd,comfort_policy,food) else active[i]+t+bd)).only_enforce_if(e)
                if context:
                    gap=m.new_int_var(0,1440,f"wait_{day}_{i}_{j}"); m.add(gap==bs-s-dur-t).only_enforce_if(e); m.add(gap==0).only_enforce_if(e.Not()); waits.append(gap)
        m.add_circuit(arcs)
        if workload_enabled:
            load=m.new_int_var(0,comfort_policy.max_active_minutes,f"active_load_{day}")
            m.add(load==sum(p*dur for aid,loc,p,s,dur in local if not is_break(aid,dur,comfort_policy,food))+sum(travel_terms[travel_offset:]))
            active_loads.append(load)
    for aid, ps in choices.items():
        m.add(sum(ps)==1 if trip.selected[aid]=='must' else sum(ps)<=1)
    m.add(sum(costs)<=int(trip.food_budget*100+1e-7))
    bound=min(bound,1440*len(trip.days()))
    coverage=sum((3 if trip.selected[a]=='preferred' else 1)*p for a,ps in choices.items() for p in ps)
    # Coverage first, then experience, then travel. V1 remains the default.
    if context:
        spread=m.new_int_var(0,1440,"spread"); mx=m.new_int_var(0,1440,"max_load"); mn=m.new_int_var(0,1440,"min_load")
        m.add_max_equality(mx,loads); m.add_min_equality(mn,loads); m.add(spread==mx-mn)
        # One coverage point dominates every possible secondary cost.
        pace_weight={"relaxed":2,"balanced":1,"packed":0}[trip.pace]
        secondary=2*sum(experience_terms)-2*sum(weather_terms)-sum(travel_terms)-sum(waits)-pace_weight*spread
        big=1+2*experience_bound+2*weather_bound+bound+1440*len(loads)+2880
        if profile is not None:
            e,w,t,g,b = profile
            secondary=e*sum(experience_terms)-w*sum(weather_terms)-t*sum(travel_terms)-g*sum(waits)-b*pace_weight*spread
        secondary_objective=(len(rest_terms)+1)*secondary-sum(rest_terms)
        m.maximize((len(rest_terms)+1)*big*coverage+secondary_objective)
    else:
        m.maximize((len(rest_terms)+1)*((bound+1)*(experience_bound+1)*coverage+(bound+1)*sum(experience_terms)-sum(travel_terms))-sum(rest_terms))
    # Partial hints only: never constrain the model to the heuristic schedule.
    if hints:
        for day,(aid,loc,p,start,duration) in nodes:
            match = next((v for v in hints if v.day == day and v.activity_id == aid
                          and (not isinstance(loc,str) or loc == v.location_id)
                          and v.end-v.start == duration), None)
            if match is not None:
                m.add_hint(p, 1)
                m.add_hint(start, match.start)
                # Flexible locations are deliberately left unhinted.
    solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=time_limit; solver.parameters.num_search_workers=solver_workers()
    if objective_profile == 'coverage_first':
        from time import monotonic
        started=monotonic()
        m.maximize(coverage)
        solver.parameters.max_time_in_seconds=time_limit*0.6
        status=solver.solve(m)
        remaining=time_limit-(monotonic()-started)
        if status in (cp_model.OPTIMAL,cp_model.FEASIBLE) and remaining>0:
            first_status=status
            m.add(coverage==solver.value(coverage))
            m.maximize(secondary_objective)
            second=cp_model.CpSolver(); second.parameters.num_search_workers=solver_workers()
            second.parameters.max_time_in_seconds=remaining
            candidate=second.solve(m)
            if candidate in (cp_model.OPTIMAL,cp_model.FEASIBLE):
                solver=second
                status=cp_model.OPTIMAL if first_status==candidate==cp_model.OPTIMAL else cp_model.FEASIBLE
            else:
                status=cp_model.FEASIBLE
        elif status==cp_model.OPTIMAL:
            status=cp_model.FEASIBLE
    else:
        status=solver.solve(m)
    name=solver.status_name(status)
    if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE): return failure(name)
    visits=sorted([Visit(activity_id=a,location_id=l if isinstance(l,str) else location_ids[solver.value(l)],day=d,start=solver.value(s),end=solver.value(s)+dur) for d,(a,l,p,s,dur) in nodes if solver.value(p)],key=lambda v:(v.day,v.start))
    report=validate(trip,visits,catalogue,matrix)
    travel_value=solver.value(sum(travel_terms))
    waiting_value=solver.value(sum(waits)) if context else 0
    if name == 'FEASIBLE' and report['valid'] or (name == 'OPTIMAL' and rest_limit is not None and report['valid']):
        from algorithms.comfort_quality import improve_comfort, route_metrics
        visits, report = improve_comfort(trip, visits, catalogue, matrix)
        travel_value, waiting_value = route_metrics(trip, visits, matrix)
    extra={}
    if workload_enabled: extra["daily_active_minutes"]=[report["daily_active_minutes"][d.isoformat()] for d in trip.days()]
    if context:
        extra.update(dict(weather_status=forecast.status,weather_penalty=solver.value(sum(weather_terms)),waiting_minutes=waiting_value,daily_activity_minutes=[solver.value(v) for v in loads],workload_spread=solver.value(spread)))
    return dict(**extra,status=name if report['valid'] else 'VALIDATION_FAILED',visits=visits,omitted={a:'not_selected_by_solver' for a in trip.selected if a not in {v.activity_id for v in visits}},validation=report,travel_minutes=travel_value,weighted_coverage=solver.value(coverage), experience_points=sum(round(100*preference_score(activities[v.activity_id],v.start,v.end-v.start)) for v in visits if v.activity_id in activities))

if __name__=='__main__':
    d=date(2026,12,5)
    trip=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must','E01':'must','V03':'preferred','F01':'preferred','V10':'optional'},food_budget=500)
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument("--experience",action="store_true")
    parser.add_argument("--context",action="store_true"); parser.add_argument("--online-weather",action="store_true"); parser.add_argument("--comfort",action="store_true"); parser.add_argument("--rest",action="store_true"); parser.add_argument("--workload",action="store_true"); args=parser.parse_args()
    trip.comfort.enabled=args.comfort or args.rest or args.workload
    trip.comfort.enforce_rest=args.rest
    trip.comfort.enforce_workload=args.workload
    forecast=None
    if args.online_weather:
        from services.weather import fetch_forecast
        forecast=fetch_forecast(25.3176,82.9739,d,d)
    result=generate(trip, experience=args.experience, context=args.context, forecast=forecast)
    for v in result['visits']: print(v)
    print({k:v for k,v in result.items() if k!='visits'})
