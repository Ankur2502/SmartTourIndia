"""Cheap first-stage search; never label heuristic failure infeasible."""
import os
import time
from algorithms.greedy import generate
from algorithms.comfort_quality import route_metrics
from core.validator import validate


def solver_options():
    if os.getenv('SMARTTOUR_HYBRID_MODE') != 'alternative_greedy':
        return {}
    deadline = time.monotonic() + 20
    def solve(trip, *, catalogue, matrices, **kwargs):
        if time.monotonic() >= deadline:
            return dict(status='UNKNOWN', visits=[], validation=None)
        result = generate(trip, catalogue, matrices)
        report = validate(trip, result['visits'], catalogue, matrices)
        result.update(status='HEURISTIC_FEASIBLE' if report['valid'] else 'UNKNOWN', validation=report)
        if report['valid']:
            travel, waiting = route_metrics(trip, result['visits'], matrices)
            result.update(travel_minutes=travel, waiting_minutes=waiting, optimization_method='alternative_greedy')
        return result
    return {'solver': solve}
