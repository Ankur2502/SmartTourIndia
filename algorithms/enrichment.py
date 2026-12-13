"""Rank individually feasible insertions without changing the original trip."""
from dataclasses import dataclass
from algorithms.nearby_experiences import discover_candidates, ExperienceCandidate
from core.data_loader import load_city
from core.temporal import feasible_starts, preference_score
from core.trip_context import Visit
from core.validator import validate
from services.routing import build_matrices
from services.weather import Forecast, assess

@dataclass(frozen=True)
class Recommendation:
    candidate: ExperienceCandidate
    visit: Visit
    name: str
    score: float
    components: dict
    additional_food_cost: float
    estimated_activity_cost: float | None
    weather_coverage: float
    reason: str


def rank_recommendations(trip, visits, catalogue=None, matrices=None, forecast=None,
                         min_minutes=30, max_extra_travel=30):
    """Return one best start per candidate. Recommendations are not jointly feasible.

    Experience value uses a neutral prior because catalogue ratings are absent.
    Missing forecast is neutral (50/100); known thunderstorms exclude exposed visits.
    Food budget is enforced by the existing validator; other costs are informational.
    """
    visits = list(visits)
    catalogue = catalogue if catalogue is not None else load_city(trip.city)
    matrices = matrices if matrices is not None else build_matrices(catalogue[0], trip.mode)
    forecast = forecast if forecast is not None else Forecast({}, 'offline_requested')
    candidates = discover_candidates(trip, visits, catalogue, matrices, min_minutes, max_extra_travel)
    base = validate(trip, visits, catalogue, matrices)
    result = []
    for c in candidates:
        a = catalogue[1][c.activity_id]
        proposed = trip.model_copy(update={'selected': {**trip.selected, a.id: 'optional'}})
        ranges = feasible_starts(a, c.location_id, c.slot.day, catalogue[2], catalogue[3], trip.window(c.slot.day), c.duration)
        best = None
        for lo, hi in ranges:
            for start in range(max(lo,c.earliest_start), min(hi,c.latest_start)+1):
                w = assess(forecast,c.slot.day,start,c.duration,a.environment)
                if w['thunderstorm_advisory'] and a.environment != 'indoor':
                    continue
                v = Visit(activity_id=a.id, location_id=c.location_id, day=c.slot.day,start=start,end=start+c.duration)
                report = validate(proposed, [*visits,v], catalogue, matrices)
                if not report['valid']:
                    continue
                coverage = w['coverage']
                weather = max(0,min(1,w['score']/100 - .5*(1-coverage)))
                parts = {'experience': .5, 'travel': 1/(1+max(0,c.additional_travel_minutes)/30),
                         'preferred_time': preference_score(a,start,c.duration), 'weather': weather,
                         'utilization': max(0,min(1,(c.duration+c.additional_travel_minutes)/c.slot.slack_minutes))}
                score = round(100*sum(parts[k]*weight for k,weight in zip(parts,(.30,.25,.20,.15,.10))),4)
                row = Recommendation(c,v,a.name,score,parts,round(report['food_cost_inr']-base['food_cost_inr'],2),a.estimated_cost_inr,coverage,
                    f'Fits existing gap; {c.additional_travel_minutes} min additional travel; {c.remaining_slack_minutes} min slack remains.')
                if best is None or row.score > best.score:
                    best = row
        if best is not None:
            result.append(best)
    return sorted(result,key=lambda r:(-r.score,r.candidate.additional_travel_minutes,r.visit.day,r.visit.start,r.visit.activity_id,r.visit.location_id))
