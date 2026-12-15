"""Bounded, priority-aware search for explicitly reduced trip requests."""
from itertools import combinations
from algorithms.diagnosis import diagnose
from algorithms.optimizer import generate
from core.validator import validate
from core.data_loader import load_city
from services.routing import build_matrices


def reduce_activities(trip, *, max_attempts=20, max_alternatives=3, catalogue=None, matrices=None, original_result=None, solver=None, **kwargs):
    if max_attempts < 1 or max_alternatives < 1:
        raise ValueError('Search limits must be positive')
    catalogue = catalogue if catalogue is not None else load_city(trip.city)
    matrices = matrices if matrices is not None else build_matrices(catalogue[0], trip.mode)
    def solve(t):
        return (solver or generate)(t, catalogue=catalogue, matrices=matrices, **kwargs)
    original = original_result if original_result is not None else solve(trip)
    diagnosis = diagnose(trip, original)
    output = dict(diagnosis=diagnosis, alternatives=[], attempts=0, search_exhausted=False, status=diagnosis['outcome'])
    if diagnosis['outcome'] != 'partial':
        return output
    preferred = sorted(a for a,p in trip.selected.items() if p=='preferred')
    optional = sorted(a for a,p in trip.selected.items() if p=='optional')
    # A validated incumbent is a useful same-date alternative without another solve.
    if original_result is not None:
        removed = diagnosis['missing']
        candidate = trip.model_copy(deep=True, update={'selected': {a:v for a,v in trip.selected.items() if a not in removed}})
        report = validate(candidate, original['visits'], catalogue=catalogue, matrices=matrices)
        if report['valid']:
            result = dict(original, status='FEASIBLE', omitted={}, validation=report)
            output['alternatives'].append(dict(removed=removed, preferred_removed=sum(a in preferred for a in removed), optional_removed=sum(a in optional for a in removed), trip=candidate, result=result, validation=report))
        # Try restoring omitted experiences one at a time, preferred first.
        for aid in sorted(removed, key=lambda a: (trip.selected[a]!='preferred', a)):
            if output['attempts'] >= max_attempts or len(output['alternatives']) >= max_alternatives:
                break
            keep = set(candidate.selected) | {aid}
            trial = trip.model_copy(deep=True, update={'selected': {a:v for a,v in trip.selected.items() if a in keep}})
            output['attempts'] += 1
            result = solve(trial)
            if diagnose(trial,result)['outcome'] != 'complete':
                continue
            report = validate(trial,result['visits'],catalogue=catalogue,matrices=matrices)
            if report['valid']:
                lost = sorted(set(trip.selected)-keep)
                output['alternatives'].append(dict(removed=lost, preferred_removed=sum(a in preferred for a in lost), optional_removed=sum(a in optional for a in lost), trip=trial,result=result,validation=report))
                candidate = trial
        output['status'] = 'alternatives_found' if output['alternatives'] else 'search_limit'
        return output
    # Lexicographic loss: preferred count first, optional count second.
    for p in range(len(preferred)+1):
        for o in range(len(optional)+1):
            if not p and not o:
                continue
            for pp in combinations(preferred,p):
                for oo in combinations(optional,o):
                    if output['attempts'] >= max_attempts or len(output['alternatives']) >= max_alternatives:
                        output['status'] = 'alternatives_found' if output['alternatives'] else 'search_limit'
                        return output
                    removed = sorted(pp+oo)
                    candidate = trip.model_copy(deep=True, update={'selected':{a:v for a,v in trip.selected.items() if a not in removed}})
                    output['attempts'] += 1
                    result = solve(candidate)
                    if diagnose(candidate,result)['outcome'] != 'complete':
                        continue
                    report = validate(candidate,result['visits'],catalogue=catalogue,matrices=matrices)
                    if not report['valid']:
                        continue
                    output['alternatives'].append(dict(removed=removed, preferred_removed=p, optional_removed=o, trip=candidate, result=result, validation=report))
    output['search_exhausted'] = True
    output['status'] = 'alternatives_found' if output['alternatives'] else 'no_validated_alternative'
    return output


if __name__ == '__main__':
    from datetime import date
    from core.trip_context import TripContext
    d=date.today()
    trip=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'V01':'must','V03':'preferred','V10':'optional','V11':'optional'},food_budget=500)
    report=reduce_activities(trip,context=True,time_limit=5)
    print(report['status'], report['diagnosis'], 'attempts:',report['attempts'])
    for a in report['alternatives']:
        print('Removed:',a['removed'],'Validated:',a['validation']['valid'])
