from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_map_controls():
    page=client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('route-panel','route-day','route-map','route-status'))
    assert 'leaflet@1.9.4' in page

def test_map_validation_and_reset():
    js=client.get('/app/map.js').text
    assert 'data.validation?.valid === true' in js and 'itineraryMap.remove()' in js
    assert 'clearRouteMap()' in client.get('/app/app.js').text

def test_map_day_endpoints():
    js=client.get('/app/map.js').text
    assert 'trip.arrival_location || trip.hotel_id' in js and 'trip.departure_location || trip.hotel_id' in js
    assert 'sort((a,b)=>a.start-b.start)' in js

def test_map_estimate_disclosure():
    js=client.get('/app/map.js').text
    assert 'not road routes' in js and 'dashArray' in js and 'OpenStreetMap' in js
