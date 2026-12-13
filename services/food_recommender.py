"""Prototype culinary candidates; never certify allergen safety or shop availability."""
from datetime import date
from core.data_loader import load_city
from core.temporal import feasible_starts, preference_score
from services.routing import build_matrices

from core.food_catalogue import food_catalogue

MEALS = {'breakfast':(360,660),'lunch':(720,900),'dinner':(1080,1320)}

def recommend(day, origin, available, budget, diet='any', allergies=(), meal=None,
              mode='walking', catalogue=None, matrices=None, excluded=()):
    """Return feasible individual options, not a jointly feasible itinerary.
    available is the free interval at origin, including outbound travel.
    Any declared allergy requires external confirmation; no candidate is certified.
    """
    if diet not in ('any','vegetarian','vegan') or meal not in (None,*MEALS,'snack'):
        raise ValueError('Invalid diet or meal')
    if not 0 <= available[0] < available[1] <= 1440 or not 0 <= budget < float('inf'):
        raise ValueError('Invalid time or budget')
    locations, activities, hours, events, outlets = catalogue or load_city()
    food = food_catalogue(activities)
    matrix = matrices if matrices is not None else build_matrices(locations,mode)
    if origin not in matrix['minutes']: raise ValueError('Unknown origin')
    if allergies: return []  # Unknown ingredients/cross-contact at every prototype outlet.
    results=[]
    for outlet in outlets:
        loc=outlet['location_id']; travel=matrix['minutes'][origin][loc]
        for fid in outlet['food_ids']:
            if fid in excluded or fid not in food: continue
            a=activities[fid]; cost,role=food[fid]
            if cost>budget or (meal and role!=meal): continue
            if diet!='any' and diet not in a.dietary_tags: continue
            lo=available[0]+travel; hi=available[1]
            if meal in MEALS:
                lo=max(lo,MEALS[meal][0]); hi=min(hi,MEALS[meal][1])
            if lo>=hi: continue
            ranges=feasible_starts(a,loc,day,hours,events,(lo,hi))
            if not ranges: continue
            duration=a.recommended_duration
            start=max((s for x,y in ranges for s in range(x,y+1)),key=lambda s:(preference_score(a,s,duration),-s))
            end=start+duration
            covered=role if role in MEALS and MEALS[role][0]<=start and end<=MEALS[role][1] else None
            results.append(dict(food_id=fid,name=a.name,location_id=loc,location=locations[loc].name,
                start=start,end=end,travel_minutes=travel,waiting_minutes=start-available[0]-travel,
                estimated_cost_inr=cost,meal_covered=covered,preference=preference_score(a,start,duration),
                outlet_status=outlet['verification_status'],routing_source=matrix['source'],
                dietary_status='prototype_unverified',allergen_status='unknown'))
    return sorted(results,key=lambda r:(-r['preference'],r['travel_minutes']+r['waiting_minutes'],r['estimated_cost_inr'],r['food_id'],r['location_id']))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--date',type=date.fromisoformat,default=date.today()); p.add_argument('--budget',type=float,default=150); p.add_argument('--diet',choices=['any','vegetarian','vegan'],default='vegetarian'); p.add_argument('--meal',choices=[*MEALS,'snack']); p.add_argument('--allergy',action='append',default=[]); p.add_argument('--city',default='varanasi'); p.add_argument('--origin'); args=p.parse_args()
    from core.city_services import reference_location
    catalogue=load_city(args.city)
    loc=reference_location(args.city,args.origin,catalogue=catalogue)
    rows=recommend(args.date,loc.id,(420,720),args.budget,args.diet,args.allergy,args.meal,catalogue=catalogue)
    print('Candidate options:',len(rows))
    for r in rows: print(r['name'],r['location'],f"INR {r['estimated_cost_inr']}",f"travel {r['travel_minutes']} min",f"meal: {r['meal_covered']}")
    print('Prototype prices, areas and dietary labels; allergen safety unknown. No joint itinerary or live menu verification.')
