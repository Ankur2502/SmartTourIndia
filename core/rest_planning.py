"""Explicit area rest reservations; waiting alone never resets active time."""
from core.food_catalogue import default_food_catalogue

def rest_id(day, index):
    return f'REST:{day.isoformat()}:{index}'

def rest_ids(trip, day):
    p=trip.comfort.resolved(trip.pace)
    if not p.enabled or not p.enforce_rest: return []
    lo,hi=trip.window(day)
    return [rest_id(day,i) for i in range(max(0,(hi-lo)//p.rest_minutes))]

def is_break(aid, duration, policy, food=None):
    food = default_food_catalogue() if food is None else food
    return duration>=policy.rest_minutes and (aid.startswith(('REST:','MEAL:')) or food.get(aid,(None,None))[1] in ('breakfast','lunch','dinner'))
