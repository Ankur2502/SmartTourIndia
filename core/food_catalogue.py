"""Food metadata is scoped to the supplied activity catalogue."""
def food_catalogue(activities):
    return {aid:(a.estimated_cost_inr,a.meal_category) for aid,a in activities.items()
            if a.kind=='food' and a.estimated_cost_inr is not None and a.meal_category is not None}

def default_food_catalogue():
    from core.data_loader import load_city
    return food_catalogue(load_city()[1])
