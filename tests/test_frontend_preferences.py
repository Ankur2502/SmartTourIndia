from fastapi.testclient import TestClient
from backend.main import app
client = TestClient(app)

def test_preference_controls():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('food-budget','diet','allergies','comfort-enabled','enforce-rest','enforce-workload','allow-shortening'))

def test_selection_controls():
    page = client.get('/app/').text
    assert all(f'id="{x}"' in page for x in ('selection-count','selection-summary','clear-selection'))

def test_priority_wiring():
    js = client.get('/app/app.js').text
    assert all(x in js for x in ('Object.fromEntries(selection)','selection.set(a.id,select.value)','selection.delete(a.id)','selection.clear()','Must visit','Preferred','Optional'))

def test_preference_payload_wiring():
    js = client.get('/app/app.js').text
    assert all(x in js for x in ('food_budget:Number','diet:value','allergies:','allow_shortening:','enforce_rest:','enforce_workload:'))
