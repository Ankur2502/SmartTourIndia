"""Offline routing estimates, not road-network routes or live traffic."""
from math import radians, sin, cos, asin, sqrt, ceil
from core.models import Location
from core.data_loader import load_city

# Explicit, configurable prototype assumptions.
MODES = {'walking': (4.0, 1.2, 0), 'road': (18.0, 1.5, 5)}

def haversine_km(a: Location, b: Location) -> float:
    p,q=radians(a.latitude),radians(b.latitude)
    dp=q-p; dl=radians(b.longitude-a.longitude)
    h=sin(dp/2)**2+cos(p)*cos(q)*sin(dl/2)**2
    return 6371.0088*2*asin(sqrt(min(1,max(0,h))))

def build_matrices(locations, mode='road', buffer_minutes=0):
    if mode not in MODES: raise ValueError('Unknown travel mode')
    if type(buffer_minutes) is not int or buffer_minutes<0: raise ValueError('Invalid buffer')
    speed,factor,overhead=MODES[mode]
    straight={}; distance={}; minutes={}
    for i,a in locations.items():
        straight[i]={}; distance[i]={}; minutes[i]={}
        for j,b in locations.items():
            km=haversine_km(a,b)
            straight[i][j]=round(km,3)
            distance[i][j]=round(km*factor,3)
            minutes[i][j]=0 if i==j else max(1,ceil(km*factor/speed*60)+overhead+buffer_minutes)
    return {'source':'offline_estimate','mode':mode,'straight_km':straight,'distance_km':distance,'minutes':minutes,'buffer_minutes':buffer_minutes,'speed_kmh':speed,'distance_factor':factor,'overhead_minutes':overhead}

def with_custom_location(locations, location):
    if location.id in locations: raise ValueError('Duplicate location ID')
    return {**locations,location.id:location}

def nearest_locations(origin, matrices, limit=5):
    if limit<0: raise ValueError('Invalid limit')
    row=matrices['minutes'][origin]
    return sorted((j for j in row if j!=origin),key=lambda j:(row[j],matrices['distance_km'][origin][j],j))[:limit]

if __name__=='__main__':
    import argparse
    from core.city_services import reference_location
    parser=argparse.ArgumentParser(); parser.add_argument('--city',default='varanasi'); parser.add_argument('--origin'); args=parser.parse_args()
    locations,*_=load_city(args.city)
    origin=reference_location(args.city,args.origin).id
    print(f'Locations: {len(locations)}')
    for mode in MODES:
        m=build_matrices(locations,mode)
        print(f'{mode}: {len(locations)} x {len(locations)} matrix (offline estimates)')
        for j in nearest_locations(origin,m,3):
            print(f'  {locations[j].name}: {m["distance_km"][origin][j]:.3f} km, {m["minutes"][origin][j]} min')
