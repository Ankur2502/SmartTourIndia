"""Independent checks for catalogue visits; no optimizer dependency."""
from .trip_context import TripContext, Visit
from .data_loader import load_city
from .temporal import feasible_starts
from core.food_catalogue import food_catalogue
from .meal_planning import requirements, meal_id, qualifies
from .rest_planning import rest_ids, is_break
from services.routing import build_matrices

def validate(trip, visits, catalogue=None, matrices=None):
    locations, activities, hours, events, outlets = catalogue or load_city(trip.city)
    food = food_catalogue(activities)
    matrix = matrices if matrices is not None else build_matrices(locations,trip.mode)
    errors=[]; seen=set(); cost=0; grouped={d:[] for d in trip.days()}
    def error(code, detail): errors.append({'code':code,'detail':str(detail)})
    def travel(a,b):
        value=matrix['minutes'].get(a,{}).get(b)
        if type(value) is not int or value<0:
            error('missing_route',f'{a}->{b}'); return None
        return value
    if matrix.get('mode')!=trip.mode: error('mode_mismatch',trip.mode)
    for aid in trip.selected:
        if aid not in activities: error('unknown_selection',aid)
    comfort_policy=trip.comfort.resolved(trip.pace)
    rest_enabled=comfort_policy.enabled and comfort_policy.enforce_rest
    workload_enabled=comfort_policy.enabled and comfort_policy.enforce_workload
    daily_active={}
    # These are trip/day constants, not visit-dependent. Reuse them within this
    # validation only; never cache across requests or across changed trip policies.
    windows={day:trip.window(day) for day in grouped}
    endpoints={day:trip.endpoints(day) for day in grouped}
    valid_rests={day:set(rest_ids(trip,day)) for day in grouped}
    daily_meals={day:requirements(trip,day) for day in grouped}
    generic_meals={day:{meal_id(day,n):(n,p) for n,p in meals.items()}
                   for day,meals in daily_meals.items()}
    for v in visits:
        a=activities.get(v.activity_id)
        if v.activity_id in seen: error('duplicate',v.activity_id)
        seen.add(v.activity_id)
        if v.day not in grouped: error('outside_trip',v.activity_id); continue
        if v.activity_id in valid_rests[v.day]:
            lo,hi=windows[v.day]
            if v.location_id not in locations: error('rest_location',v.activity_id)
            if not (lo<=v.start and v.end<=hi and v.end-v.start==comfort_policy.rest_minutes): error('rest_timing',v.activity_id)
            grouped[v.day].append(v); continue
        generic=generic_meals[v.day]
        if v.activity_id in generic:
            name,policy=generic[v.activity_id]; lo,hi=windows[v.day]
            if v.location_id not in locations: error('meal_location',v.activity_id)
            if not (max(lo,policy.window.start)<=v.start and v.end<=min(hi,policy.window.end) and v.end-v.start==policy.duration): error('meal_timing',v.activity_id)
            cost+=round(policy.estimated_cost*100)/100; grouped[v.day].append(v); continue
        if a is None or v.location_id not in locations: error('unknown_visit',v.activity_id); continue
        grouped[v.day].append(v)
        if a.id not in trip.selected: error('unselected',a.id)
        duration=v.end-v.start; lo,hi=windows[v.day]
        if duration<a.recommended_duration and not trip.allow_shortening: error('shortening',a.id)
        try:
            ranges=feasible_starts(a,v.location_id,v.day,hours,events,(lo,hi),duration)
            if not any(x<=v.start<=y for x,y in ranges): error('temporal',a.id)
        except ValueError: error('temporal',a.id)
        if a.kind=='food':
            if a.id not in food: error('unknown_food_cost',a.id)
            else: cost+=food[a.id][0]
            if trip.allergies or (trip.diet!='any' and trip.diet not in a.dietary_tags): error('dietary',a.id)
    for day, rows in grouped.items():
        lo,hi=windows[day]; origin,dest=endpoints[day]
        if origin not in locations or dest not in locations: error('unknown_endpoint',day); continue
        for aid,(name,policy) in generic_meals[day].items():
            generic_count=sum(v.activity_id==aid for v in rows)
            local_count=sum(qualifies(v.activity_id,v.start,v.end,name,policy,food) for v in rows)
            if not generic_count and not local_count: error('missing_meal',f'{day}:{name}')
            if generic_count and local_count: error('duplicate_meal',f'{day}:{name}')
        previous=origin; end=lo; active=0; workload=0
        for v in sorted(rows,key=lambda v:v.start):
            t=travel(previous,v.location_id)
            if v.start<end: error('overlap',v.activity_id)
            elif t is not None and v.start-end<t: error('travel',v.activity_id)
            if t is not None: workload+=t
            breaking=is_break(v.activity_id,v.end-v.start,comfort_policy,food)
            if not breaking: workload+=v.end-v.start
            if rest_enabled and t is not None:
                active+=t
                if active>comfort_policy.max_continuous_minutes: error('continuous_activity',v.activity_id)
                if breaking: active=0
                else:
                    active+=v.end-v.start
                    if active>comfort_policy.max_continuous_minutes: error('continuous_activity',v.activity_id)
            previous=v.location_id; end=max(end,v.end)
        if rows or origin!=dest:
            t=travel(previous,dest)
            if t is not None: workload+=t
            if rest_enabled and t is not None and active+t>comfort_policy.max_continuous_minutes: error('continuous_activity',day)
            if t is not None and end+t>hi: error('return_travel',day)
        daily_active[day.isoformat()]=workload
        if workload_enabled and workload>comfort_policy.max_active_minutes: error("daily_workload",f"{day}: {workload} > {comfort_policy.max_active_minutes}")
    for aid,p in trip.selected.items():
        if p=='must' and aid not in seen: error('missing_must',aid)
    if round(cost,2)>trip.food_budget+1e-9: error('food_budget',cost)
    return {'valid':not errors,'daily_active_minutes':daily_active,'errors':errors,'food_cost_inr':cost,'routing_source':matrix.get('source'),'warnings':['Prototype catalogue and travel estimates; safety closures not yet validated; workload enforced only when enabled; rest enforced only when enabled. Generic meals and rests are approximate area reservations, not verified venues; confirm food availability, diet and allergies.']}

if __name__=='__main__':
    from datetime import date
    d=date.today()
    trip=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=1200,daily={'start':360,'end':1200},hotel_id='L01',selected={'V01':'must'},food_budget=500)
    a=load_city()[1]['V01']
    visit=Visit(activity_id='V01',location_id='L01',day=d,start=360,end=360+a.recommended_duration)
    print('Example:',validate(trip,[visit]))
    print('Missing required visit:',validate(trip,[]))
