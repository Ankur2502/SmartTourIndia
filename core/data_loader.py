"""Load and cross-check the offline city catalogue."""
import json
from pathlib import Path
from .models import Activity, Location, TimeWindow
DATA = Path(__file__).resolve().parents[1] / 'data'
DAYS = {'monday','tuesday','wednesday','thursday','friday','saturday','sunday'}
def load_city(city='varanasi', root=DATA):
    if not city.isascii() or not city.isalpha(): raise ValueError('Invalid city')
    def read(name): return json.loads((Path(root)/city/(name+'.json')).read_text(encoding='utf8'))
    def index(items):
        result={x.id:x for x in items}
        if len(result)!=len(items): raise ValueError('Duplicate IDs')
        return result
    locations=index([Location.model_validate(x) for x in read('locations')])
    activities=index([Activity.model_validate(x) for n in ('attractions','events','food') for x in read(n)])
    for a in activities.values():
        if a.kind=='food' and (a.estimated_cost_inr is None or a.meal_category is None or round(a.estimated_cost_inr,2)!=a.estimated_cost_inr): raise ValueError('Invalid food price or meal category')
        if not set(a.location_ids)<=locations.keys(): raise ValueError('Unknown activity location')
    hours=read('opening_hours')
    if hours.keys()!=locations.keys(): raise ValueError('Missing location calendar')
    for calendar in hours.values():
        if calendar.keys()!=DAYS: raise ValueError('Invalid weekdays')
        for day, raw in calendar.items():
            windows=[TimeWindow.model_validate(w) for w in raw]
            if any(a.end>b.start for a,b in zip(windows,windows[1:])): raise ValueError('Overlapping or unordered windows')
            calendar[day]=windows
    outlets=read('food_outlets'); pairs=set()
    for o in outlets:
        for fid in o['food_ids']:
            if fid not in activities or activities[fid].kind!='food' or o['location_id'] not in activities[fid].location_ids: raise ValueError('Invalid outlet mapping')
            pairs.add((fid,o['location_id']))
    if pairs!={(a.id,l) for a in activities.values() if a.kind=='food' for l in a.location_ids}: raise ValueError('Missing outlet mapping')
    events=read('event_schedules')
    if events.keys()!={a.id for a in activities.values() if a.kind=='event'}: raise ValueError('Missing event schedule')
    for eid,e in events.items():
        if e['arrival_buffer']<0 or e['event_duration']<=0 or e['arrival_buffer']+e['event_duration']!=activities[eid].recommended_duration: raise ValueError('Invalid event duration')
        if set(e['demo_start_by_month'])!={str(m) for m in range(1,13)}: raise ValueError('Missing event month')
        for t in e['demo_start_by_month'].values(): TimeWindow(start=t-e['arrival_buffer'],end=t+e['event_duration'])
    return locations,activities,hours,events,outlets
if __name__=='__main__':
    from collections import Counter
    l,a,h,e,o=load_city()
    print('Locations:',len(l)); print('Activities:',dict(Counter(x.kind for x in a.values())))
    print('Food outlet areas:',len(o)); print('Catalogue validation passed. All timings and coordinates are prototype estimates.')
