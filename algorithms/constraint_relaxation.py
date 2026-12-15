"""Bounded search of explicit, single-change trip alternatives."""
from datetime import timedelta
from algorithms.diagnosis import diagnose
from algorithms.optimizer import generate
from core.trip_context import TripContext
from core.validator import validate
from core.data_loader import load_city
from services.routing import build_matrices


def candidates(trip):
    def changed(**updates):
        return TripContext.model_validate({**trip.model_dump(), **updates})
    for minutes in (60, 120):
        daily = dict(start=max(0, trip.daily.start-minutes), end=min(1440, trip.daily.end+minutes))
        if daily != trip.daily.model_dump():
            yield 'daily_hours', changed(daily=daily)
    for days in (1, 2):
        if len(trip.days())+days <= 7:
            yield 'trip_extension', changed(departure_date=trip.departure_date+timedelta(days=days))
    if not trip.allow_shortening:
        yield 'shortening', changed(allow_shortening=True)
    if trip.comfort.enabled:
        for pace in ('balanced','packed')[('relaxed','balanced','packed').index(trip.pace):]:
            yield 'pace', changed(pace=pace)
    for amount in (200, 500):
        yield 'food_budget', changed(food_budget=trip.food_budget+amount)


def relax_constraints(trip, *, max_attempts=20, max_alternatives=3, catalogue=None, matrices=None, original_result=None, solver=None, **kwargs):
    if max_attempts < 1 or max_alternatives < 1:
        raise ValueError('Search limits must be positive')
    catalogue = catalogue if catalogue is not None else load_city(trip.city)
    matrices = matrices if matrices is not None else build_matrices(catalogue[0],trip.mode)
    def solve(t):
        return (solver or generate)(t,catalogue=catalogue,matrices=matrices,**kwargs)
    diagnosis = diagnose(trip,original_result if original_result is not None else solve(trip))
    out = dict(diagnosis=diagnosis,status=diagnosis['outcome'],attempts=0,alternatives=[],search_exhausted=False)
    if not diagnosis['alternatives_needed']:
        return out
    for strategy,candidate in sorted(candidates(trip), key=lambda item: item[0] != "trip_extension") if original_result is not None else candidates(trip):
        if out['attempts'] >= max_attempts or len(out['alternatives']) >= max_alternatives:
            out['status']='alternatives_found' if out['alternatives'] else 'search_limit'
            return out
        out['attempts']+=1
        result=solve(candidate)
        if diagnose(candidate,result)['outcome']!='complete':
            continue
        report=validate(candidate,result['visits'],catalogue=catalogue,matrices=matrices)
        if report['valid']:
            before,after=trip.model_dump(),candidate.model_dump()
            changes={k:{'before':before[k],'after':v} for k,v in after.items() if v!=before[k]}
            out['alternatives'].append(dict(strategy=strategy,changes=changes,trip=candidate,result=result,validation=report,requires_approval=True))
    out['search_exhausted']=True
    out['status']='alternatives_found' if out['alternatives'] else 'no_validated_alternative'
    return out


if __name__=='__main__':
    from datetime import date
    d=date.today()
    trip=TripContext(arrival_date=d,departure_date=d,arrival_minute=360,departure_minute=720,daily={'start':360,'end':720},hotel_id='L01',selected={'V01':'must','E01':'must'},food_budget=500)
    r=relax_constraints(trip,context=True,time_limit=5)
    print(r['status'],r['diagnosis'],'attempts:',r['attempts'])
    for a in r['alternatives']:
        print(a['strategy'],a['changes'],'Validated:',a['validation']['valid'])
