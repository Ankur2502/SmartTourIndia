"""Exercise the actual HTTP planner in a memory-limited CI container."""
import json
import subprocess
import threading
import time
import urllib.request
import urllib.error

NAME = 'smarttourindia-ci'
BASE = 'http://127.0.0.1:8000/api/v1'


def state():
    return json.loads(subprocess.check_output(['docker', 'inspect', '--format', '{{json .State}}', NAME], text=True))


def sample(stop):
    while not stop.is_set():
        try:
            print('MEMORY', subprocess.check_output(['docker', 'stats', '--no-stream', '--format', '{{.MemUsage}} | {{.CPUPerc}}', NAME], text=True, timeout=10).strip(), flush=True)
        except (subprocess.SubprocessError, OSError) as exc:
            print('Sampling failed:', exc, flush=True)
        stop.wait(1)


def main():
    base = dict(city='varanasi', arrival_date='2026-12-09', departure_date='2026-12-09', arrival_minute=360, departure_minute=1260, daily={'start':360,'end':1260}, hotel_id='L01', food_budget=5000, diet='vegetarian')
    small = {'V01':'must','V02':'must','V03':'preferred','V04':'optional'}
    large = {f'V{i:02}': 'must' if i<=2 else 'preferred' for i in range(1,16)}
    comfort = {'enabled':True,'enforce_rest':True,'enforce_workload':True}
    cases = [('small',dict(selected=small)), ('comfort',dict(selected=small,comfort=comfort,hotel_id='L12')), ('three_days',dict(selected=large,departure_date='2026-12-11',comfort=comfort))]
    stop = threading.Event()
    monitor = threading.Thread(target=sample,args=(stop,),daemon=True)
    monitor.start()
    try:
        for name, changes in cases:
            print('CASE',name,flush=True)
            started=time.monotonic()
            req=urllib.request.Request(BASE+'/itineraries/generate?time_limit=30&online_weather=false',data=json.dumps(base|changes).encode(),headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=150) as response:
                result=json.load(response)
            print(json.dumps({'case':name,'seconds':round(time.monotonic()-started,2),'status':result['status'],'diagnosis':result['diagnosis'],'validation':result['validation']}),flush=True)
            if result['status'] in ('complete','partial'):
                assert result['validation']['valid'], 'Invalid successful itinerary'
                assert {'V01','V02'} <= {v['activity_id'] for v in result['itinerary']}, 'Mandatory visit missing'
            if name=='small':
                assert result['status'] in ('complete','partial'), 'Small scenario did not produce a usable itinerary'
            assert state()['Running'] and not state()['OOMKilled'], 'Container failed'
    finally:
        stop.set()
        monitor.join(timeout=12)
        print('FINAL STATE',state(),flush=True)

if __name__=='__main__':
    try:
        main()
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code} response: {exc.read(8192).decode(errors='replace')}", flush=True)
        raise
