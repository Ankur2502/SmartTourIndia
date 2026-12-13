"""OSRM driving table adapter; offline fallback is explicitly labelled."""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path
import requests
from services.routing import build_matrices
from core.data_loader import load_city

DEFAULT_URL = 'https://router.project-osrm.org'

def _parse(payload, n):
    if payload.get('code') != 'Ok':
        raise ValueError('OSRM did not return Ok')
    result=[]
    for key in ('distances','durations'):
        rows=payload[key]
        if len(rows)!=n or any(len(row)!=n for row in rows):
            raise ValueError('Incorrect matrix dimensions')
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for row in rows for v in row):
            raise ValueError('Missing or invalid route')
        result.append(rows)
    return result

def route_matrix(locations, mode='road', buffer_minutes=0, *, online=False,
                 cache_dir='.routing_cache', base_url=DEFAULT_URL, ttl=86400, session=requests):
    fallback=build_matrices(locations,mode,buffer_minutes)
    if not online or mode!='road' or len(locations)<2:
        return {**fallback,'routing_status':'offline_requested' if not online else 'online_not_applicable'}
    ids=sorted(locations)
    coords=';'.join(f'{locations[i].longitude:.6f},{locations[i].latitude:.6f}' for i in ids)
    url=base_url.rstrip('/')+'/table/v1/driving/'+coords
    key=hashlib.sha256(url.encode()).hexdigest()
    path=Path(cache_dir)/(key+'.json')
    payload=None
    try:
        if time.time()-path.stat().st_mtime<=ttl:
            candidate=json.loads(path.read_text(encoding='utf-8'))
            _parse(candidate,len(ids)); payload=candidate
    except (OSError,ValueError,KeyError,TypeError):
        pass
    status='cache_hit' if payload is not None else 'online_success'
    try:
        if payload is None:
            response=session.get(url,params={'annotations':'distance,duration'},timeout=15)
            response.raise_for_status(); payload=response.json()
        distances,durations=_parse(payload,len(ids))
    except (requests.RequestException,ValueError,KeyError,TypeError) as exc:
        return {**fallback,'routing_status':'offline_fallback','routing_error':type(exc).__name__}
    if status=='online_success':
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps(payload),encoding='utf-8')
        except OSError:
            status='online_success_cache_unavailable'
    distance={i:{j:0.0 if i==j else round(distances[a][b]/1000,3) for b,j in enumerate(ids)} for a,i in enumerate(ids)}
    minutes={i:{j:0 if i==j else max(1,math.ceil(durations[a][b]/60)+buffer_minutes) for b,j in enumerate(ids)} for a,i in enumerate(ids)}
    return {'source':'osrm_driving','routing_status':status,'mode':mode,'straight_km':fallback['straight_km'],'distance_km':distance,'minutes':minutes,'buffer_minutes':buffer_minutes}

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--online',action='store_true'); parser.add_argument('--city',default='varanasi'); args=parser.parse_args()
    locations,*_=load_city(args.city); matrix=route_matrix(locations,online=args.online)
    print('Source:',matrix['source']); print('Status:',matrix['routing_status']); print('Locations:',len(locations))
    if 'routing_error' in matrix: print('Fallback reason:',matrix['routing_error'])
