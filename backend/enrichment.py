"""Read-only enrichment preview; never changes the submitted itinerary."""
from dataclasses import asdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from core.trip_context import TripContext, Visit
from backend.trips import validate_trip
from backend.discovery import catalogue, extra
from core.validator import validate
from algorithms.free_time import detect_free_time
from algorithms.enrichment import rank_recommendations
from services.routing import build_matrices
from services.weather import fetch_forecast

router = APIRouter(prefix='/api/v1', tags=['enrichment'])

class EnrichmentRequest(BaseModel):
    trip: TripContext
    visits: list[Visit]

@router.post('/itineraries/enrichment')
def preview(request: EnrichmentRequest, online_weather: bool = False,
            limit: int = Query(3, ge=1, le=10)):
    trip, visits = request.trip, request.visits
    validate_trip(trip)
    data = catalogue(trip.city)
    matrix = build_matrices(data[0], trip.mode)
    report = validate(trip, visits, data, matrix)
    if not report['valid']:
        raise HTTPException(422, detail='Enrichment requires a valid original itinerary')
    forecast = None
    if online_weather:
        today = datetime.now(ZoneInfo('Asia/Kolkata')).date()
        if not today <= trip.arrival_date <= trip.departure_date <= today + timedelta(days=6):
            raise HTTPException(422, detail='Online weather requires dates within the next seven calendar days including today')
        hotel = data[0][trip.hotel_id]
        forecast = fetch_forecast(hotel.latitude, hotel.longitude, trip.arrival_date, trip.departure_date)
    slots = detect_free_time(trip, visits, data, matrix)
    rows = rank_recommendations(trip, visits, data, matrix, forecast)
    metadata = extra(trip.city, 'activity_metadata')
    groups = []
    for slot in slots:
        choices = []
        seen = set()
        for row in rows:
            if row.candidate.slot != slot or row.visit.activity_id in seen:
                continue
            seen.add(row.visit.activity_id)
            item = asdict(row)
            item['visit'] = row.visit.model_dump(mode='json')
            item['metadata'] = metadata.get(row.visit.activity_id, {})
            choices.append(item)
            if len(choices) >= limit:
                break
        groups.append({'slot': asdict(slot), 'recommendations': choices})
    return {'groups': groups, 'total_slack_minutes': sum(s.slack_minutes for s in slots),
            'weather_status': forecast.status if forecast else 'offline_requested',
            'routing_source': matrix['source'], 'individually_validated': True,
            'jointly_validated': False}
