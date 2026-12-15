"""Classify solver results without confusing partial coverage with infeasibility."""
from algorithms.optimizer import generate


def diagnose(trip, result):
    status = result['status']
    covered = {v.activity_id for v in result.get('visits', [])} & set(trip.selected)
    missing = sorted(set(trip.selected) - covered)
    mandatory = [a for a in missing if trip.selected[a] == 'must']
    valid = (result.get('validation') or {}).get('valid') is True
    if status in ('OPTIMAL', 'FEASIBLE', 'HEURISTIC_FEASIBLE'):
        if not valid or mandatory:
            outcome = 'validation_failed'
        elif not missing:
            outcome = 'complete'
        else:
            outcome = 'partial'
    else:
        outcome = {'INFEASIBLE': 'infeasible', 'UNKNOWN': 'undetermined',
                   'INVALID_INPUT': 'invalid_input', 'MODEL_INVALID': 'model_invalid',
                   'VALIDATION_FAILED': 'validation_failed'}.get(status, 'undetermined')
    return dict(outcome=outcome, solver_status=status, covered=sorted(covered),
                missing=missing, missing_mandatory=mandatory,
                coverage_fraction=len(covered)/len(trip.selected) if trip.selected else 1.0,
                validated=valid, optimal=status == 'OPTIMAL' and valid,
                alternatives_needed=outcome in ('partial', 'infeasible'))


def analyze(trip, **kwargs):
    """Run the unchanged optimizer and attach a diagnostic summary."""
    result = generate(trip, **kwargs)
    return dict(result=result, diagnosis=diagnose(trip, result))


if __name__ == '__main__':
    from datetime import date
    from core.trip_context import TripContext
    d = date.today()
    trip = TripContext(arrival_date=d, departure_date=d, arrival_minute=360,
                       departure_minute=1260, daily={'start':360,'end':1260},
                       hotel_id='L01', selected={'V01':'must','E01':'must','V03':'preferred'}, food_budget=500)
    print(analyze(trip, context=True)['diagnosis'])
