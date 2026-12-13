"""Detect temporal slack without moving any scheduled visit.

A gap is bounded by two locations; slack is not a promise that an
additional activity fits. Candidate insertion must check both travel legs,
opening hours, budget, weather and comfort separately.
"""
from dataclasses import dataclass
from datetime import date
from core.validator import validate
from core.data_loader import load_city
from services.routing import build_matrices

@dataclass(frozen=True)
class FreeSlot:
    day: date
    start: int
    end: int
    origin: str
    destination: str
    direct_travel_minutes: int
    slack_minutes: int
    previous_activity: str | None
    next_activity: str | None


def detect_free_time(trip, visits, catalogue=None, matrices=None, min_minutes=30):
    """Return chronological gaps with at least min_minutes of net slack.

    Reject invalid itineraries rather than recommending from unsafe gaps.
    Include start/end gaps and empty days, using clipped daily windows.
    The threshold is a recommendation filter, not a scheduling constraint.
    """
    if type(min_minutes) is not int or min_minutes < 1:
        raise ValueError('min_minutes must be a positive integer')
    visits = list(visits)
    catalogue = catalogue if catalogue is not None else load_city(trip.city)
    matrices = matrices if matrices is not None else build_matrices(catalogue[0], trip.mode)
    result = validate(trip, visits, catalogue, matrices)
    if not result['valid']:
        raise ValueError(f"Invalid itinerary: {result['errors']}")
    slots = []
    for day in trip.days():
        lo, hi = trip.window(day)
        if hi <= lo:
            continue
        origin, dest = trip.endpoints(day)
        rows = sorted((v for v in visits if v.day == day), key=lambda v: v.start)
        end, location, previous = lo, origin, None
        for v in [*rows, None]:
            start = v.start if v is not None else hi
            target = v.location_id if v is not None else dest
            travel = 0 if not rows and location == target else matrices['minutes'][location][target]
            slack = start - end - travel
            if slack >= min_minutes:
                slots.append(FreeSlot(day, end, start, location, target, travel, slack,
                                      previous, v.activity_id if v is not None else None))
            if v is not None:
                end, location, previous = v.end, v.location_id, v.activity_id
    return slots
