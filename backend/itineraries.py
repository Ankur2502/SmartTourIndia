"""Generate the original itinerary; alternatives are handled separately."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Query
from core.trip_context import TripContext
from backend.trips import validate_trip
from backend.discovery import catalogue
from algorithms.diagnosis import analyze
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
        output = analyze(trip, catalogue=data, matrices=matrix, time_limit=time_limit,
                         context=True, forecast=forecast)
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
