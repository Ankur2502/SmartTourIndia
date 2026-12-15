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


def memory():
    # cgroup v2 counters include memory not shown in docker stats.
    raw = subprocess.check_output(['docker','exec',NAME,'sh','-c',
        'for f in memory.current memory.peak memory.events; do echo "$f"; cat /sys/fs/cgroup/$f 2>/dev/null || true; done'], text=True, timeout=10)
    print('CGROUP', raw.strip(), flush=True)


def request(path, payload):
    req = urllib.request.Request(BASE+path, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)


def main():
    base = dict(city='varanasi', arrival_date='2026-12-09', departure_date='2026-12-09', arrival_minute=360, departure_minute=1260, daily={'start':360,'end':1260}, hotel_id='L01', food_budget=5000, diet='vegetarian')
    small = {'V01':'must','V02':'must','V03':'preferred','V04':'optional'}
    large = {f'V{i:02}': 'must' if i<=2 else 'preferred' for i in range(1,16)}
    comfort = {'enabled':True,'enforce_rest':True,'enforce_workload':True}
    complex_trip = base | dict(selected=large, departure_date='2026-12-11', comfort=comfort)
    cases = [(f'repeat_{i}', complex_trip) for i in range(1,6)]
    cases.append(('seven_days', complex_trip | {'departure_date':'2026-12-15'}))
    # Deliberately overbooked, but with two mandatory activities retained.
    crowded = base | dict(selected=large, daily={'start':540,'end':1020}, arrival_minute=540, departure_minute=1020)
    cases.append(('overbooked', crowded))
    stop = threading.Event()
    monitor = threading.Thread(target=sample,args=(stop,),daemon=True)
    monitor.start()
    try:
        memory()
        for name, trip in cases:
            print('CASE',name,flush=True)
            started=time.monotonic()
            result=request('/itineraries/generate?time_limit=30&online_weather=false', trip)
            print(json.dumps({'case':name,'seconds':round(time.monotonic()-started,2),'status':result['status'],'diagnosis':result['diagnosis'],'validation':result['validation']}),flush=True)
            assert result['status'] in ('complete','partial'), 'No usable itinerary'
            if name != 'overbooked':
                assert result['status'] == 'complete', 'Expected full coverage'
            if result['status'] in ('complete','partial'):
                assert result['validation']['valid'], 'Invalid successful itinerary'
                assert {'V01','V02'} <= {v['activity_id'] for v in result['itinerary']}, 'Mandatory visit missing'
            assert state()['Running'] and not state()['OOMKilled'], 'Container failed'
            memory()
            time.sleep(5)
            print('IDLE',name,flush=True)
            memory()
        print('CASE alternatives',flush=True)
        started=time.monotonic()
        if result['status']=='partial':
            alt=request('/itineraries/alternatives/from-incumbent?time_limit=5&max_attempts=3', {'trip':crowded,'visits':result['itinerary']})
        else:
            alt=request('/itineraries/alternatives?time_limit=5&max_attempts=3', crowded)
        print(json.dumps({'case':'alternatives','seconds':round(time.monotonic()-started,2),'status':alt['status'],'count':len(alt['alternatives']),'diagnosis':alt['diagnosis']}),flush=True)
        assert alt['status'] == 'alternatives_found' and alt['alternatives'], 'No validated alternatives'
        for candidate in alt['alternatives']:
            assert candidate['requires_approval']
            print(json.dumps({'alternative_rank':candidate['rank'],'validation':candidate['validation'],'ranking_metrics':candidate['ranking_metrics']}),flush=True)
            assert candidate['validation']['valid']
            assert {'V01','V02'} <= {v['activity_id'] for v in candidate['result']['visits']}
        assert state()['Running'] and not state()['OOMKilled']
        memory()
        time.sleep(15)
        print('FINAL IDLE',flush=True)
        memory()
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
