"""Read-only discovery endpoints backed by the prototype catalogue."""
import json
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from core.data_loader import DATA, load_city
from core.city_registry import registered_cities

router = APIRouter(prefix='/api/v1', tags=['discovery'])
WARNING = 'Prototype estimates; opening hours, event times, outlet details and dietary safety require confirmation.'

def catalogue(city):
    if city not in registered_cities(DATA, include_experimental=False):
        raise HTTPException(404, 'Unsupported city')
    return load_city(city)

def extra(city, name):
    return json.loads((DATA / city / (name + '.json')).read_text(encoding='utf8'))

def activity_row(a, metadata, events):
    row = a.model_dump(mode='json')
    row['available_months'] = sorted(a.available_months)
    row['metadata'] = metadata.get(a.id, {})
    if a.id in events:
        row['event_schedule'] = events[a.id]
    return row

@router.get('/cities')
def cities():
    return {'cities': list(registered_cities(DATA, include_experimental=False).values())}

@router.get('/cities/{city}/activities')
def activities(city: str, kind: Literal['sightseeing','event','food'] | None = None, month: int | None = Query(None, ge=1, le=12)):
    _, items, _, events, _ = catalogue(city)
    metadata = extra(city, 'activity_metadata')
    rows = [activity_row(a, metadata, events) for a in items.values() if (kind is None or a.kind == kind) and (month is None or month in a.available_months)]
    return {'city': city, 'count': len(rows), 'activities': rows, 'warning': WARNING}

@router.get('/cities/{city}/activities/{activity_id}')
def activity(city: str, activity_id: str):
    locations, items, hours, events, _ = catalogue(city)
    if activity_id not in items:
        raise HTTPException(404, 'Unknown activity')
    a = items[activity_id]
    return {'city': city, 'activity': activity_row(a, extra(city, 'activity_metadata'), events), 'locations': [locations[l] for l in a.location_ids], 'opening_hours': {l: hours[l] for l in a.location_ids}, 'warning': WARNING}

@router.get('/cities/{city}/locations')
def locations(city: str):
    items, _, _, _, _ = catalogue(city)
    return {'city': city, 'count': len(items), 'locations': list(items.values()), 'warning': WARNING}

@router.get('/cities/{city}/food-outlets')
def food_outlets(city: str):
    _, _, _, _, outlets = catalogue(city)
    return {'city': city, 'outlet_areas': outlets, 'unverified_candidates': extra(city, 'outlet_candidates'), 'warning': WARNING}
