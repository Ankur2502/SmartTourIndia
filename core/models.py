from typing import Literal
from pydantic import BaseModel, Field, model_validator

class TimeWindow(BaseModel):
    start: int = Field(ge=0, le=1439)
    end: int = Field(ge=1, le=1440)

    @model_validator(mode='after')
    def ordered(self):
        if self.end <= self.start:
            raise ValueError('Window end must follow start')
        return self

class Location(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

class Activity(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    kind: Literal['sightseeing', 'event', 'food', 'meal', 'rest']
    location_ids: list[str] = Field(min_length=1)
    min_duration: int = Field(gt=0)
    recommended_duration: int = Field(gt=0)
    max_duration: int = Field(gt=0)
    preferred_windows: list[TimeWindow] = Field(default_factory=list)
    available_months: set[int] = Field(default_factory=lambda: set(range(1,13)))
    environment: Literal['indoor', 'outdoor', 'mixed', 'unknown'] = 'unknown'
    estimated_cost_inr: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    meal_category: Literal['breakfast', 'lunch', 'dinner', 'snack'] | None = None
    dietary_tags: list[str] = Field(default_factory=list)
    data_status: Literal['estimated', 'verified', 'unknown'] = 'unknown'

    @model_validator(mode='after')
    def consistency(self):
        if not self.min_duration <= self.recommended_duration <= self.max_duration:
            raise ValueError('Invalid duration range')
        if not self.available_months or not self.available_months <= set(range(1,13)):
            raise ValueError('Invalid months')
        if len(set(self.location_ids)) != len(self.location_ids):
            raise ValueError('Duplicate location IDs')
        return self
