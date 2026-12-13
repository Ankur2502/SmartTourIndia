from datetime import date
from services.food_recommender import recommend

def options(**kw):
    return recommend(**dict(day=date(2026,12,4),origin='L01',available=(420,720),budget=300,**{}) | kw)

def test_food_season():
    assert any(r['food_id']=='F02' for r in options())
    assert not any(r['food_id'] in ('F02','F05') for r in options(day=date(2027,6,15)))

def test_food_budget():
    assert not options(budget=50)
    assert all(r['estimated_cost_inr']<=100 for r in options(budget=100))

def test_food_diet():
    assert options(diet='vegetarian')
    assert not options(diet='vegan')

def test_food_allergy():
    assert not options(allergies=['milk'])

def test_food_meal():
    rows=options(meal='breakfast'); assert rows
    assert all(r['meal_covered']=='breakfast' for r in rows)
    assert all(r['meal_covered'] is None for r in options(meal='snack'))

def test_food_travel_and_time():
    rows=options(); assert rows
    assert all(420+r['travel_minutes']<=r['start']<r['end']<=720 for r in rows)
    assert not options(available=(420,425))

def test_food_multiple_locations_and_exclusion():
    assert len({r['location_id'] for r in options() if r['food_id']=='F01'})==2
    assert not any(r['food_id']=='F01' for r in options(excluded=['F01']))
