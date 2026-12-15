"""Unified planning pipeline; alternatives never modify the original request."""
from algorithms.optimizer import generate
from algorithms.diagnosis import diagnose
from algorithms.activity_reduction import reduce_activities
from algorithms.constraint_relaxation import relax_constraints
from algorithms.alternative_ranking import rank_alternatives
from core.data_loader import load_city
from core.validator import validate
from services.routing import build_matrices


def plan(trip, *, max_attempts=20, max_alternatives=3, catalogue=None, matrices=None, original_result=None, solver=None, **kwargs):
    if max_attempts < 1 or max_alternatives < 1:
        raise ValueError('Search limits must be positive')
    catalogue = catalogue if catalogue is not None else load_city(trip.city)
    matrices = matrices if matrices is not None else build_matrices(catalogue[0], trip.mode)
    shared = dict(catalogue=catalogue, matrices=matrices)
    result = original_result if original_result is not None else (solver or generate)(trip, **shared, **kwargs)
    if result['status'] in ('OPTIMAL','FEASIBLE','HEURISTIC_FEASIBLE'):
        result = dict(result, validation=validate(trip, result['visits'], **shared))
    diagnosis = diagnose(trip, result)
    out = dict(status=diagnosis['outcome'], diagnosis=diagnosis, result=result,
               alternatives=[], searches={}, requires_approval=False)
    if not diagnosis['alternatives_needed']:
        return out
    search = dict(max_attempts=max_attempts, max_alternatives=max_alternatives, **shared, **kwargs, original_result=result)
    if solver is not None:
        search['solver'] = solver
    candidates = []
    strategies = [('relaxation', relax_constraints)]
    if diagnosis['outcome'] == 'partial':
        strategies.insert(0, ('reduction', reduce_activities))
    for name, fn in strategies:
        report = fn(trip, **search)
        out['searches'][name] = {k:v for k,v in report.items() if k != 'alternatives'}
        for a in report['alternatives']:
            candidate = a['trip']
            fresh = validate(candidate, a['result']['visits'], **shared)
            if fresh['valid']:
                candidates.append(dict(a, validation=fresh, result=dict(a['result'], validation=fresh), source=name))
    ranked = rank_alternatives(trip, candidates)
    seen = set()
    for a in ranked:
        key = a['trip'].model_dump_json()
        if key in seen or a['trip'] == trip:
            continue
        seen.add(key)
        out['alternatives'].append(dict(a, rank=len(out['alternatives'])+1))
        if len(out['alternatives']) == max_alternatives:
            break
    out['requires_approval'] = bool(out['alternatives'])
    out['status'] = 'alternatives_found' if out['alternatives'] else 'no_validated_alternative'
    return out


if __name__ == '__main__':
    from datetime import date
    from core.trip_context import TripContext
    d = date.today()
    trip = TripContext(arrival_date=d, departure_date=d, arrival_minute=360,
                       departure_minute=720, daily={'start':360,'end':720},
                       hotel_id='L01', selected={'V01':'must','E01':'must','V03':'preferred'}, food_budget=500)
    r = plan(trip, context=True, time_limit=5, max_attempts=5)
    print(r['status'], r['diagnosis'])
    for a in r['alternatives']:
        print(a['rank'], a['source'], a['ranking_metrics'])
