"""Resolve service reference locations from the selected city catalogue."""
from core.data_loader import load_city

def reference_location(city, location_id=None, *, catalogue=None):
    locations = (catalogue if catalogue is not None else load_city(city))[0]
    if not locations:
        raise ValueError('City has no locations')
    if location_id is None:
        location_id = next(iter(locations))
    if location_id not in locations:
        raise ValueError('Unknown reference location for city')
    return locations[location_id]
