"""Hourly forecast adapter; missing data is neutral, never assumed clear."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import math
import requests

TZ = ZoneInfo('Asia/Kolkata')
URL = 'https://api.open-meteo.com/v1/forecast'
FIELDS = ('temperature_2m', 'precipitation_probability', 'weather_code')

@dataclass(frozen=True)
class Hour:
    temperature: float
    rain_probability: float
    code: int

@dataclass
class Forecast:
    hours: dict
    status: str


def fetch_forecast(latitude, longitude, start, end, *, today=None, get=requests.get):
    today = today or datetime.now(TZ).date()
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError('Invalid coordinates')
    if not today <= start <= end <= today + timedelta(days=6):
        raise ValueError('Dates must be within the next seven calendar days including today')
    try:
        response = get(URL, params={'latitude':latitude,'longitude':longitude,
            'hourly':','.join(FIELDS),'timezone':'Asia/Kolkata',
            'start_date':start.isoformat(),'end_date':end.isoformat()}, timeout=10)
        response.raise_for_status()
        raw = response.json()['hourly']
        if any(len(raw[k]) != len(raw['time']) for k in FIELDS):
            raise ValueError('Mismatched forecast arrays')
        hours = {}
        for i,t in enumerate(raw['time']):
            stamp = datetime.fromisoformat(t)
            if not start <= stamp.date() <= end or stamp.minute or stamp.second:
                continue
            temp, rain, code = (raw[k][i] for k in FIELDS)
            if any(v is None for v in (temp,rain,code)):
                continue
            if not math.isfinite(temp) or not 0 <= rain <= 100 or code not in (0,1,2,3,45,48,51,53,55,56,57,61,63,65,66,67,71,73,75,77,80,81,82,85,86,95,96,99):
                continue
            hours[stamp.replace(tzinfo=TZ)] = Hour(temp,rain,code)
        expected = ((end-start).days+1)*24
        return Forecast(hours, 'complete' if len(hours)==expected else 'partial' if hours else 'unavailable')
    except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
        return Forecast({}, 'unavailable')


def assess(forecast, day, start, duration, environment):
    """Return a 0–100 comfort score, coverage and advisory; no automatic closure."""
    if not 0 <= start < 1440 or duration <= 0 or start+duration > 1440:
        raise ValueError('Invalid activity interval')
    if environment not in ('indoor','outdoor','mixed','unknown'):
        raise ValueError('Invalid environment')
    exposure = {'indoor':0,'outdoor':1,'mixed':0.5,'unknown':0.5}[environment]
    total = known = 0
    severe = False
    for h in range(start//60,(start+duration-1)//60+1):
        minutes = min(start+duration,(h+1)*60)-max(start,h*60)
        item = forecast.hours.get(datetime.combine(day,datetime.min.time(),TZ)+timedelta(hours=h))
        if item is None:
            total += 100*minutes
            continue
        known += minutes
        severe |= item.code in (95,96,99)
        penalty = max(item.rain_probability*0.4, 60 if item.code in (65,82,95,96,99) else 25 if item.code in (61,63,80,81) else 0)
        penalty += min(40,max(0,item.temperature-32)*5+max(0,10-item.temperature)*3)
        total += (100-min(100,penalty)*exposure)*minutes
    return {'score':round(total/duration,2),'coverage':known/duration,'thunderstorm_advisory':severe,'forecast_missing':known<duration}

if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--date',type=date.fromisoformat,default=datetime.now(TZ).date()); p.add_argument('--online',action='store_true'); p.add_argument('--city',default='varanasi'); p.add_argument('--origin'); args=p.parse_args()
    from core.city_services import reference_location
    loc=reference_location(args.city,args.origin)
    f=fetch_forecast(loc.latitude,loc.longitude,args.date,args.date) if args.online else Forecast({},'offline_requested')
    print('Status:',f.status); print('Forecast hours:',len(f.hours)); print('Outdoor example:',assess(f,args.date,720,90,'outdoor'))
