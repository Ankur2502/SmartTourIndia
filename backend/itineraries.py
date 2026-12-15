"""Generate the original itinerary; alternatives are handled separately."""
import os
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Query
from core.trip_context import TripContext
from backend.trips import validate_trip
from backend.discovery import catalogue
from algorithms.diagnosis import analyze, diagnose
from services.routing import build_matrices
from services.weather import fetch_forecast

router = APIRouter(prefix='/api/v1', tags=['itineraries'])

@router.post('/itineraries/generate')
def generate_itinerary(trip: TripContext, time_limit: int = Query(30, ge=1, le=60),
                       online_weather: bool = False):
    checked = validate_trip(trip)
    data = catalogue(trip.city)
    locations = data[0]
    forecast = None
    if online_weather:
        today = datetime.now(ZoneInfo('Asia/Kolkata')).date()
        if not today <= trip.arrival_date <= trip.departure_date <= today + timedelta(days=6):
            raise HTTPException(422, detail='Online weather requires dates within the next seven calendar days including today')
        hotel = locations[trip.hotel_id]
        forecast = fetch_forecast(hotel.latitude, hotel.longitude, trip.arrival_date, trip.departure_date)
    matrix = build_matrices(locations, trip.mode)
    try:
        if os.getenv('SMARTTOUR_HYBRID_MODE') == 'greedy':
            from algorithms.greedy import generate
            from core.validator import validate
            from algorithms.comfort_quality import route_metrics
            from core.temporal import preference_score
            result = generate(trip, data, matrix)
            visits = result['visits']
            result['validation'] = validate(trip, visits, data, matrix)
            if result['validation']['valid'] and len(trip.days()) >= 2:
                from algorithms.adaptive_quality import improve
                visits, report, quality = improve(trip, visits, data, matrix, forecast)
                result.update(quality, visits=visits, validation=report)
            result['status'] = 'HEURISTIC_FEASIBLE' if result['validation']['valid'] else 'UNKNOWN'
            covered = {v.activity_id for v in visits} & set(trip.selected)
            travel, waiting = route_metrics(trip, visits, matrix)
            result.update(weighted_coverage=sum(3 if trip.selected[a]=='preferred' else 1 for a in covered),
                          travel_minutes=travel, waiting_minutes=waiting,
                          experience_points=sum(round(100*preference_score(data[1][v.activity_id],v.start,v.end-v.start)) for v in visits if v.activity_id in data[1]),
                          optimization_method='greedy')
            output = dict(result=result, diagnosis=diagnose(trip, result))
        else:
            from core.trip_context import Visit
            hints = [Visit.model_validate(v) for v in json.loads(os.getenv('SMARTTOUR_HINTS', '[]'))]
            kwargs = {'hints': hints} if hints else {}
            output = analyze(trip, catalogue=data, matrices=matrix, time_limit=time_limit,
                             context=True, forecast=forecast, **kwargs)
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.split('.')[0] == 'ortools':
            raise HTTPException(503, detail='Optimization engine unavailable: install OR-Tools') from exc
        raise
    diagnosis = output['diagnosis']
    result = output['result']
    # Never expose an invalid schedule as a usable itinerary.
    usable = diagnosis['outcome'] in ('complete', 'partial') and diagnosis['validated']
    return {'status': diagnosis['outcome'], 'diagnosis': diagnosis,
            'itinerary': result['visits'] if usable else [],
            'metrics': {k:v for k,v in result.items() if k not in ('visits','validation','status','omitted')},
            'validation': result.get('validation'), 'omitted': result.get('omitted', {}),
            'routing_source': matrix['source'], 'weather_status': forecast.status if forecast else 'offline_requested',
            'warnings': checked['warnings'], 'alternatives_needed': diagnosis['alternatives_needed']}
