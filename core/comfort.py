"""Optional comfort policy configuration; not yet enforced by solvers."""
from typing import Literal
from pydantic import BaseModel, Field, model_validator
from .models import TimeWindow

class MealPolicy(BaseModel):
    window: TimeWindow
    duration: int = Field(gt=0, le=180)
    estimated_cost: float = Field(ge=0, allow_inf_nan=False)
    @model_validator(mode='after')
    def fits(self):
        if self.duration > self.window.end-self.window.start:
            raise ValueError('Meal duration exceeds window')
        return self

class ComfortPolicy(BaseModel):
    enabled: bool = False
    enforce_rest: bool = False
    enforce_workload: bool = False
    max_active_minutes: int | None = Field(default=None, gt=0, le=1440)
    max_continuous_minutes: int | None = Field(default=None, gt=0, le=1440)
    rest_minutes: int | None = Field(default=None, gt=0, le=180)
    meals: dict[Literal['breakfast','lunch','dinner'], MealPolicy] | None = None

    def resolved(self, pace):
        active, continuous, rest, lunch = {'relaxed':(360,120,30,60),'balanced':(480,180,20,45),'packed':(600,240,15,30)}[pace]
        defaults = {'breakfast':MealPolicy(window=TimeWindow(start=420,end=600),duration=30,estimated_cost=100), 'lunch':MealPolicy(window=TimeWindow(start=720,end=900),duration=lunch,estimated_cost=200), 'dinner':MealPolicy(window=TimeWindow(start=1080,end=1320),duration=lunch,estimated_cost=200)}
        return ComfortPolicy(enabled=self.enabled,enforce_rest=self.enforce_rest,enforce_workload=self.enforce_workload,max_active_minutes=self.max_active_minutes or active,max_continuous_minutes=self.max_continuous_minutes or continuous,rest_minutes=self.rest_minutes or rest,meals=defaults if self.meals is None else self.meals)

    def applicable_meals(self, pace, window):
        policy=self.resolved(pace)
        if not policy.enabled: return {}
        lo,hi=window
        return {name:meal for name,meal in policy.meals.items() if min(hi,meal.window.end)-max(lo,meal.window.start)>=meal.duration}
