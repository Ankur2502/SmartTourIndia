"""Trip inputs; local dates and minutes after midnight."""
from datetime import date, timedelta
from typing import Literal
from pydantic import BaseModel, Field, model_validator
from .models import TimeWindow
from .comfort import ComfortPolicy

class TripContext(BaseModel):
    city: str = 'varanasi'
    arrival_date: date
    departure_date: date
    arrival_minute: int = Field(ge=0, le=1439)
    departure_minute: int = Field(ge=1, le=1440)
    daily: TimeWindow
    hotel_id: str
    arrival_location: str | None = None
    departure_location: str | None = None
    mode: Literal['walking','road'] = 'road'
    pace: Literal['relaxed','balanced','packed'] = 'balanced'
    selected: dict[str, Literal['must','preferred','optional']]
    food_budget: float = Field(ge=0, allow_inf_nan=False)
    diet: Literal['any','vegetarian','vegan'] = 'any'
    allergies: list[str] = Field(default_factory=list)
    allow_shortening: bool = False
    comfort: ComfortPolicy = Field(default_factory=ComfortPolicy)

    @model_validator(mode='after')
    def check_dates(self):
        if not 0 <= (self.departure_date-self.arrival_date).days <= 6:
            raise ValueError('Trip must span one to seven calendar days')
        if self.arrival_date == self.departure_date and self.arrival_minute >= self.departure_minute:
            raise ValueError('Departure must follow arrival')
        return self

    def days(self):
        return [self.arrival_date+timedelta(days=i) for i in range((self.departure_date-self.arrival_date).days+1)]

    def window(self, day):
        return (max(self.daily.start,self.arrival_minute if day==self.arrival_date else 0), min(self.daily.end,self.departure_minute if day==self.departure_date else 1440))

    def endpoints(self, day):
        return (self.arrival_location or self.hotel_id if day==self.arrival_date else self.hotel_id, self.departure_location or self.hotel_id if day==self.departure_date else self.hotel_id)

class Visit(BaseModel):
    activity_id: str
    location_id: str
    day: date
    start: int = Field(ge=0,le=1439)
    end: int = Field(ge=1,le=1440)
    @model_validator(mode='after')
    def ordered(self):
        if self.end<=self.start: raise ValueError('Invalid visit interval')
        return self
