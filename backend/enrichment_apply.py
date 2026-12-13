"""Joint enrichment preview, with independent validation before returning a plan."""
from fastapi import HTTPException
from pydantic import Field
from backend.enrichment import router, EnrichmentRequest, preview
from backend.discovery import catalogue
from backend.trips import validate_trip
from backend.itineraries import generate_itinerary
from core.validator import validate
from services.routing import build_matrices
from algorithms.diagnosis import diagnose
from core.temporal import preference_score

class ApplyRequest(EnrichmentRequest):
    additions: list[str] = Field(min_length=1, max_length=24)

def metrics(trip, visits, data, matrix):
    travel = waiting = 0
    for day in trip.days():
        lo, hi = trip.window(day)
        origin, dest = trip.endpoints(day)
        rows = sorted((v for v in visits if v.day == day), key=lambda v:v.start)
        for v in rows:
            t = matrix['minutes'][origin][v.location_id]
            travel += t; waiting += v.start-lo-t
            origin, lo = v.location_id, v.end
        t = matrix['minutes'][origin][dest]
        travel += t
        waiting += max(0,hi-lo-t)
    return dict(travel_minutes=travel, waiting_minutes=waiting,
                experience_points=sum(round(100*preference_score(data[1][v.activity_id],v.start,v.end-v.start)) for v in visits if v.activity_id in data[1]))

@router.post('/itineraries/enrichment/apply')
def apply(request: ApplyRequest, online_weather: bool=False):
    trip, visits = request.trip, request.visits
    validate_trip(trip)
    data = catalogue(trip.city); matrix = build_matrices(data[0],trip.mode)
    base = validate(trip,visits,data,matrix)
    if not base['valid']: raise HTTPException(422,detail='Invalid original itinerary')
    ids = set(request.additions)
    if len(ids)!=len(request.additions) or ids & set(trip.selected):
        raise HTTPException(422,detail='Duplicate or already selected experience')
    recommendations = preview(EnrichmentRequest(trip=trip,visits=visits),online_weather,10)
    options = {a:[] for a in ids}
    from core.trip_context import Visit
    for group in recommendations['groups']:
        for row in group['recommendations']:
            v=Visit.model_validate(row['visit'])
            if v.activity_id in options: options[v.activity_id].append(v)
    if any(not rows for rows in options.values()):
        raise HTTPException(422,detail='An addition is no longer recommended; refresh suggestions')
    preserve = {v.activity_id for v in visits if v.activity_id in data[1]}
    updated = trip.model_copy(update={'selected':{**trip.selected, **{a:'must' for a in preserve|ids}}})
    from itertools import product, islice
    for combination in islice(product(*(options[a] for a in sorted(ids))),200):
        candidate=sorted([*visits,*combination],key=lambda v:(v.day,v.start))
        report=validate(updated,candidate,data,matrix)
        if report['valid']:
            result={'status':'FEASIBLE','visits':candidate,'validation':report}
            diagnosis=diagnose(updated,result)
            plan=dict(status=diagnosis['outcome'],diagnosis=diagnosis,itinerary=candidate,validation=report,metrics=metrics(updated,candidate,data,matrix),routing_source=matrix['source'],weather_status=recommendations['weather_status'],alternatives_needed=diagnosis['alternatives_needed'])
            break
    else:
        plan=generate_itinerary(updated,time_limit=30,online_weather=online_weather)
        covered={v.activity_id if hasattr(v,'activity_id') else v['activity_id'] for v in plan['itinerary']}
        if not (preserve|ids)<=covered or not (plan.get('validation') or {}).get('valid'):
            return {'status':'not_applied','reason':'No validated joint plan found; original retained','solver_status':plan['diagnosis']['solver_status']}
    return {'status':'preview','trip':updated,'plan':plan,'before':{**metrics(trip,visits,data,matrix),'food_cost_inr':base['food_cost_inr'],'experiences':len(preserve)},'after':{**metrics(updated,plan['itinerary'],data,matrix),'food_cost_inr':plan['validation']['food_cost_inr'],'experiences':len({v.activity_id for v in plan['itinerary'] if v.activity_id in data[1]})}}
