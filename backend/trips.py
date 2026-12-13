"""Validate trip inputs without invoking routing or optimization."""
from fastapi import APIRouter, HTTPException
from core.trip_context import TripContext
from backend.discovery import catalogue, WARNING

router = APIRouter(prefix='/api/v1', tags=['trips'])

@router.post('/trips/validate')
def validate_trip(trip: TripContext):
    locations, activities, *_ = catalogue(trip.city)
    errors = []
    for field in ('hotel_id', 'arrival_location', 'departure_location'):
        value = getattr(trip, field)
        if value is not None and value not in locations:
            errors.append({'field': field, 'code': 'unknown_location', 'value': value})
    for aid in trip.selected:
        if aid not in activities:
            errors.append({'field': 'selected', 'code': 'unknown_activity', 'value': aid})
    if errors:
        raise HTTPException(422, detail=errors)
    warnings = [WARNING]
    days = []
    for day in trip.days():
        lo, hi = trip.window(day)
        origin, destination = trip.endpoints(day)
        days.append({'date': day.isoformat(), 'start': lo, 'end': hi,
                     'available_minutes': max(0, hi-lo), 'origin': origin,
                     'destination': destination})
        if hi <= lo:
            warnings.append(f'{day}: no sightseeing time in daily window')
    if not trip.selected:
        warnings.append('No tourist activities selected')
    if not trip.comfort.enabled and (trip.comfort.enforce_rest or trip.comfort.enforce_workload):
        warnings.append('Rest and workload flags are inactive unless comfort is enabled')
    return {'valid': True, 'trip': trip.model_dump(mode='json'), 'days': days,
            'resolved_comfort': trip.comfort.resolved(trip.pace).model_dump(mode='json'),
            'warnings': warnings, 'feasibility_checked': False}
