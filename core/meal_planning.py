"""Shared meal policy helpers. Generic meals are approximate area reservations, not verified outlets."""
from core.food_catalogue import default_food_catalogue

def requirements(trip, day):
    return trip.comfort.applicable_meals(trip.pace, trip.window(day))

def meal_id(day, name):
    return f'MEAL:{day.isoformat()}:{name}'

def qualifies(aid, start, end, name, policy, food=None):
    food = default_food_catalogue() if food is None else food
    return (food.get(aid, (None,None))[1] == name and
            policy.window.start <= start and end <= policy.window.end and
            end-start >= policy.duration)
