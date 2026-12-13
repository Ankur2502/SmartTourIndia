"""Rank already validated alternatives against the original request.
Lexicographic policy, not a claim of globally optimal alternatives.
"""
from algorithms.diagnosis import diagnose


def rank_alternatives(original, alternatives):
    ranked = []
    for alternative in alternatives:
        candidate = alternative['trip']
        result = alternative['result']
        if alternative.get('validation', {}).get('valid') is not True:
            continue
        if diagnose(candidate, result)['outcome'] != 'complete':
            continue
        covered = {v.activity_id for v in result['visits']} & set(original.selected)
        missing = set(original.selected) - covered
        if any(original.selected[a] == 'must' for a in missing):
            continue
        # Only the explicitly supported relaxation fields may change.
        before, after = original.model_dump(), candidate.model_dump()
        changes = {k for k in before if before[k] != after[k]}
        if changes - {'selected','daily','departure_date','allow_shortening','pace','food_budget'}:
            continue
        if any(original.selected.get(a) != p for a,p in candidate.selected.items()):
            continue
        preferred = sum(original.selected[a]=='preferred' for a in missing)
        optional = sum(original.selected[a]=='optional' for a in missing)
        weights = {'must': 10, 'preferred': 3, 'optional': 1}
        total = sum(weights[p] for p in original.selected.values())
        retained = sum(weights[original.selected[a]] for a in covered)
        days = max(0, len(candidate.days())-len(original.days()))
        budget = max(0, candidate.food_budget-original.food_budget)
        hours = abs(candidate.daily.start-original.daily.start)+abs(candidate.daily.end-original.daily.end)
        travel = result.get('travel_minutes')
        cost = alternative['validation'].get('food_cost_inr')
        metrics = dict(preferred_removed=preferred, optional_removed=optional,
                       weighted_coverage=retained/total if total else 1.0,
                       extra_days=days, extra_budget_inr=budget, changed_fields=sorted(changes),
                       daily_window_change_minutes=hours, travel_minutes=travel, food_cost_inr=cost)
        key = (preferred, optional, days, budget, len(changes), hours,
               travel if travel is not None else float('inf'),
               cost if cost is not None else float('inf'))
        ranked.append((key, dict(alternative, ranking_metrics=metrics, requires_approval=True)))
    ranked.sort(key=lambda item:item[0])
    return [dict(a, rank=i) for i,(_,a) in enumerate(ranked,1)]


if __name__ == '__main__':
    from datetime import date
    from core.trip_context import TripContext
    from algorithms.activity_reduction import reduce_activities
    from algorithms.constraint_relaxation import relax_constraints
    d=date.today()
    trip=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'V01':'must','V03':'preferred','V10':'optional'},food_budget=500)
    alternatives=reduce_activities(trip,time_limit=5)['alternatives']+relax_constraints(trip,time_limit=5)['alternatives']
    for a in rank_alternatives(trip,alternatives):
        print(a['rank'],a['ranking_metrics'])
