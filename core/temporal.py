"""Date-specific feasibility and preference scoring; minutes in local civil time."""
from datetime import date
from .data_loader import load_city


def feasible_starts(activity, location_id, day, hours, events, daily=(0,1440), duration=None):
    """Inclusive integer start ranges; event starts include arrival buffer."""
    duration = activity.recommended_duration if duration is None else duration
    if not activity.min_duration <= duration <= activity.max_duration:
        raise ValueError('Invalid duration')
    if not 0 <= daily[0] < daily[1] <= 1440:
        raise ValueError('Invalid daily window')
    if location_id not in activity.location_ids or day.month not in activity.available_months:
        return []
    fixed = None
    if activity.kind == 'event':
        event = events[activity.id]
        if duration != event['arrival_buffer'] + event['event_duration']:
            return []
        fixed = event['demo_start_by_month'][str(day.month)] - event['arrival_buffer']
    result = []
    for window in hours[location_id][day.strftime('%A').lower()]:
        lo = max(window.start, daily[0]); hi = min(window.end, daily[1]) - duration
        if fixed is not None:
            lo, hi = max(lo,fixed), min(hi,fixed)
        if lo <= hi:
            result.append((lo,hi))
    return result


def preference_score(activity, start, duration, windows=None):
    """Fraction of visit minutes in preferred windows; neutral if unspecified."""
    if duration <= 0 or not 0 <= start < start+duration <= 1440:
        raise ValueError('Invalid visit')
    windows = activity.preferred_windows if windows is None else windows
    if not windows:
        return 1.0
    preferred = set()
    for w in windows:
        preferred.update(range(w.start,w.end))
    return len(preferred.intersection(range(start,start+duration)))/duration


def solar_times(day, latitude, longitude, timezone='Asia/Kolkata'):
    """Astronomical estimates, never official ceremony times."""
    from astral import Observer
    from astral.sun import sun
    from zoneinfo import ZoneInfo
    values = sun(Observer(latitude,longitude), date=day, tzinfo=ZoneInfo(timezone))
    return {k: values[k] for k in ('sunrise','sunset')}


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--date',type=date.fromisoformat,default=date.today()); p.add_argument('--solar',action='store_true'); p.add_argument('--city',default='varanasi'); p.add_argument('--origin'); args=p.parse_args()
    locations, activities, hours, events, _ = load_city(args.city)
    print('Date:',args.date)
    for a in activities.values():
        ranges={l:feasible_starts(a,l,args.date,hours,events) for l in a.location_ids}
        print(a.id,a.name,ranges)
    if args.solar:
        from core.city_services import reference_location
        loc=reference_location(args.city,args.origin)
        print('Solar estimates:',solar_times(args.date,loc.latitude,loc.longitude))
    print('Catalogue timings are prototype estimates; start ranges are inclusive minutes after midnight.')
