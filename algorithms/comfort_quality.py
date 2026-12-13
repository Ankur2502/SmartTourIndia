"""Conservative, independently validated local improvement of comfort stops."""
from core.validator import validate


def route_metrics(trip, visits, matrix):
    travel = waiting = 0
    for day in trip.days():
        rows = sorted((v for v in visits if v.day == day), key=lambda v: v.start)
        origin, dest = trip.endpoints(day)
        previous = origin
        for i, v in enumerate(rows):
            t = matrix['minutes'][previous][v.location_id]
            travel += t
            if i:
                waiting += v.start - rows[i-1].end - t
            previous = v.location_id
        if rows or origin != dest:
            travel += matrix['minutes'][previous][dest]
    return travel, waiting


def improve_comfort(trip, visits, catalogue, matrix):
    """Keep all catalogue visits and their timings; improve generic stop locations.

    Accept only validated strict reductions in travel, then waiting. Bounded
    coordinate descent; no claim of global optimality.
    """
    rows = sorted(visits, key=lambda v: (v.day, v.start))
    report = validate(trip, rows, catalogue, matrix)
    if not report['valid']:
        return rows, report
    score = route_metrics(trip, rows, matrix)
    for _ in range(3):
        changed = False
        for i, v in enumerate(rows):
            if not v.activity_id.startswith(('MEAL:', 'REST:')):
                continue
            same_day = [r for r in rows if r.day == v.day]
            j = same_day.index(v)
            origin, dest = trip.endpoints(v.day)
            candidates = {same_day[j-1].location_id if j else origin,
                          same_day[j+1].location_id if j+1 < len(same_day) else dest}
            for loc in sorted(candidates - {v.location_id}):
                trial = rows.copy()
                trial[i] = v.model_copy(update={'location_id': loc})
                check = validate(trip, trial, catalogue, matrix)
                if not check['valid']:
                    continue
                quality = route_metrics(trip, trial, matrix)
                if quality < score:
                    rows, report, score = trial, check, quality
                    changed = True
        if not changed:
            break
    return rows, report
