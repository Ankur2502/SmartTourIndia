"""Opt-in production HTTP regression suite for an isolated 512 MiB CI container."""
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from core.data_loader import load_city
from core.trip_context import TripContext, Visit
from core.validator import validate
from services.routing import build_matrices

NAME = 'smarttourindia-comprehensive'
BASE = 'http://127.0.0.1:8000/api/v1'
GENERATE = '/itineraries/generate?time_limit=30&online_weather=false'
CITIES = ('varanasi', 'jaipur', 'agra', 'ayodhya')
MIB = 1024 * 1024
OUTPUT = Path('stress-results/comprehensive.json')


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def request(path, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    query = Request(BASE + path, data=body, headers={'Content-Type': 'application/json'})
    started = time.monotonic()
    try:
        response = urlopen(query, timeout=180)
    except HTTPError as exc:
        response = exc
    with response:
        raw = response.read()
        require(response.headers.get_content_type() == 'application/json',
                f'{path}: HTTP {response.code}, expected JSON content type')
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError) as exc:
            raise AssertionError(f'{path}: HTTP {response.code}, invalid/empty JSON') from exc
        require(isinstance(data, dict), f'{path}: expected a JSON object')
        return response.code, data, response.headers, round(time.monotonic() - started, 3)


def success(path, payload=None):
    code, data, _, elapsed = request(path, payload)
    require(code == 200, f'{path}: HTTP {code}: {data}')
    return data, elapsed


def expected_error(path, payload, status):
    code, data, _, elapsed = request(path, payload)
    require(code == status, f'{path}: expected HTTP {status}, got {code}: {data}')
    require(data.get('error', {}).get('status') == status and 'detail' in data,
            f'{path}: malformed structured error')
    return {'http_status': code, 'seconds': elapsed, 'error_code': data['error']['code']}


def trip(city='varanasi', **changes):
    data = load_city(city)
    sights = sorted(a.id for a in data[1].values() if a.kind == 'sightseeing')
    base = dict(city=city, arrival_date='2026-12-09', departure_date='2026-12-10',
                arrival_minute=360, departure_minute=1260, daily={'start':360,'end':1260},
                hotel_id=data[1][sights[0]].location_ids[0], food_budget=5000,
                diet='vegetarian',
                selected=dict(zip(sights[:4], ('must','must','preferred','optional'))))
    return base | changes


def city_cases():
    for city in CITIES:
        yield f'{city}_road', trip(city)
        data = load_city(city)
        sights = sorted(a.id for a in data[1].values() if a.kind == 'sightseeing')
        foods = sorted(a.id for a in data[1].values()
                       if a.kind == 'food' and 'vegetarian' in a.dietary_tags)
        events = sorted(a.id for a in data[1].values() if a.kind == 'event')
        choices = {sights[0]:'must', foods[0]:'must'}
        if events:
            choices[events[0]] = 'must'
        yield f'{city}_walking_mixed', trip(city, mode='walking', selected=choices)


def complex_trip(days=7):
    return trip(departure_date=f'2026-12-{8+days:02}',
                selected={f'V{i:02}': 'must' if i<=2 else 'preferred' for i in range(1,16)},
                comfort={'enabled':True,'enforce_rest':True,'enforce_workload':True})


def verify_visits(payload, raw_visits, report):
    context = TripContext.model_validate(payload)
    visits = [Visit.model_validate(row) for row in raw_visits]
    catalogue = load_city(context.city)
    matrix = build_matrices(catalogue[0], context.mode)
    independent = validate(context, visits, catalogue, matrix)
    require(report.get('valid') is True and not report.get('errors'),
            f'API validator rejected schedule: {report}')
    require(independent['valid'], f'Independent validator rejected schedule: {independent}')
    require(independent['food_cost_inr'] == report['food_cost_inr'],
            'Food cost disagrees with independent validator')
    require(independent['daily_active_minutes'] == report['daily_active_minutes'],
            'Workload disagrees with independent validator')
    covered = {v.activity_id for v in visits} & set(context.selected)
    require({a for a,p in context.selected.items() if p=='must'} <= covered,
            'Mandatory activities missing')
    return covered


def check_plan(payload, result, expected='complete'):
    require(result['status'] == expected, f'Expected {expected}; got {result["status"]}: {result.get("diagnosis")}')
    covered = verify_visits(payload, result['itinerary'], result['validation'])
    diagnosis = result['diagnosis']
    missing = set(payload['selected']) - covered
    require(diagnosis['validated'] is True and not diagnosis['missing_mandatory'], 'Invalid diagnosis')
    require(set(diagnosis['covered']) == covered and set(diagnosis['missing']) == missing,
            'Diagnosis coverage disagrees with actual visits')
    require((not missing) == (expected == 'complete'), 'Inconsistent complete/partial classification')
    fraction = len(covered)/len(payload['selected']) if payload['selected'] else 1.0
    require(abs(diagnosis['coverage_fraction'] - fraction) < 1e-9,
            'Coverage fraction disagrees with actual visits')
    require(result['routing_source'] == 'offline_estimate', 'Unexpected routing source')
    require(result['weather_status'] == 'offline_requested', 'Unexpected weather source')
    return {'status': expected, 'covered':len(covered), 'selected':len(payload['selected']),
            'solver_status':diagnosis['solver_status'], 'optimal':diagnosis['optimal'],
            'method':result.get('metrics',{}).get('optimization_method'),
            'food_cost_inr':result['validation']['food_cost_inr']}


def generation(payload, expected='complete'):
    result, elapsed = success(GENERATE, payload)
    return result, {'seconds':elapsed, **check_plan(payload, result, expected)}


def docker(*args):
    return subprocess.check_output(['docker', *args], text=True, timeout=15)


def memory(expected_nano_cpus=500000000):
    info = json.loads(docker('inspect', NAME))[0]
    st = info['State']
    require(st['Running'] and not st['OOMKilled'] and info['RestartCount'] == 0,
            f'Container stopped, restarted or OOM killed: {st}')
    config = info['HostConfig']
    require(config['Memory'] == 512*MIB and config['MemorySwap'] == 512*MIB
            and config['NanoCpus'] == expected_nano_cpus, 'Docker resource limits not configured as required')
    # GitHub-hosted Linux uses cgroup v2. Missing counters are a test failure, not zero.
    raw = docker('exec', NAME, 'sh', '-ec',
                 'cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.swap.max /sys/fs/cgroup/memory.events')
    lines = raw.splitlines()
    current, peak, limit, swap = map(int, lines[:4])
    events = {k:int(v) for k,v in (line.split() for line in lines[4:])}
    require(limit == 512*MIB and swap == 0, f'Unexpected cgroup limit/swap: {limit}/{swap}')
    require(events['oom'] == 0 and events['oom_kill'] == 0, f'cgroup OOM event: {events}')
    require(peak <= limit, 'Memory limit exceeded')
    return {'current_mib':round(current/MIB,2), 'cumulative_peak_mib':round(peak/MIB,2),
            'events':events, 'container_running':True, 'oom_killed':False}


def wait_ready():
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            # Short timeout here only; the main HTTP client has a longer solver timeout.
            with urlopen(BASE+'/health', timeout=2) as response:
                if json.load(response)['status'] == 'ok':
                    return
        except (OSError, ValueError, KeyError):
            time.sleep(2)
    raise AssertionError('Container not ready within 60 seconds')


def concurrent_case(payload):
    barrier = threading.Barrier(2)
    def call():
        barrier.wait(timeout=10)
        return request(GENERATE, payload)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(call) for _ in range(2)]
        responses = [future.result(timeout=190) for future in futures]
    require(sorted(r[0] for r in responses) == [200,503],
            f'Expected one admitted request and one busy response, got {[r[0] for r in responses]}')
    for code, data, headers, _ in responses:
        if code == 503:
            require(data.get('error',{}).get('code') == 'service_unavailable'
                    and data.get('error',{}).get('status') == 503
                    and data.get('detail') == 'Planner is busy. Please retry shortly.'
                    and headers.get('Retry-After') == '5', f'Not the expected busy response: {data}')
        else:
            check_plan(payload, data)
    return {'http_statuses':sorted(r[0] for r in responses), 'seconds': [r[3] for r in responses]}


def main():
    report = {'resource_limit_mib':512, 'cpu_limit':0.5, 'cases':[], 'status':'running'}
    current_case = 'readiness'
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    def write():
        OUTPUT.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    def record(name, details):
        report['cases'].append({'case':name, **details, 'memory':memory()})
        write()
        print(json.dumps(report['cases'][-1]), flush=True)
    try:
        wait_ready()
        report['initial_memory'] = memory()
        current_case = 'city_registry'
        cities, seconds = success('/cities')
        require({c['id'] for c in cities['cities']} == set(CITIES), 'Official city registry mismatch')
        record(current_case, {'seconds':seconds,'cities':list(CITIES)})
        for current_case, payload in city_cases():
            _, details = generation(payload)
            record(current_case, details)
        for i in range(1,3):
            current_case = f'seven_day_comfort_{i}'
            _, details = generation(complex_trip())
            record(current_case, details)
        crowded = complex_trip(1) | {'comfort': {'enabled':False},
                                   'daily':{'start':540,'end':1020},
                                   'arrival_minute':540,'departure_minute':1020}
        current_case = 'overbooked'
        original, details = generation(crowded, 'partial')
        record(current_case, details)
        current_case = 'alternatives'
        alternatives, elapsed = success('/itineraries/alternatives/from-incumbent?time_limit=5&max_attempts=3',
                                        {'trip':crowded,'visits':original['itinerary']})
        require(alternatives['status'] == 'alternatives_found' and alternatives['alternatives']
                and alternatives['requires_approval'], 'Expected validated alternatives requiring approval')
        candidates = alternatives['alternatives']
        require([a['rank'] for a in candidates] == list(range(1,len(candidates)+1)), 'Invalid ranks')
        original_context = TripContext.model_validate(crowded)
        seen = set()
        for candidate in candidates:
            require(candidate['requires_approval'], 'Candidate bypassed explicit approval')
            proposed = TripContext.model_validate(candidate['trip'])
            signature = json.dumps(proposed.model_dump(mode='json'), sort_keys=True)
            require(proposed != original_context and signature not in seen, 'Duplicate or unchanged alternative')
            seen.add(signature)
            require(all(proposed.selected.get(a) == 'must' for a,p in crowded['selected'].items() if p=='must'),
                    'Alternative removed a mandatory visit')
            verify_visits(candidate['trip'], candidate['result']['visits'], candidate['validation'])
        record(current_case, {'seconds':elapsed,'count':len(candidates)})
        candidate = candidates[0]
        approval = {'original_trip':crowded,'proposed_trip':candidate['trip'],
                    'visits':candidate['result']['visits'],'approved':False}
        current_case = 'approval_required'
        record(current_case, expected_error('/itineraries/approve', approval, 422))
        current_case = 'protected_preferences'
        altered = approval | {'approved':True, 'proposed_trip':candidate['trip'] | {'diet':'vegan'}}
        record(current_case, expected_error('/itineraries/approve', altered, 422))
        current_case = 'alternative_approved'
        approved, elapsed = success('/itineraries/approve', approval | {'approved':True})
        require(approved['status'] == 'approved', 'Approval not confirmed')
        require(TripContext.model_validate(approved['trip']) == TripContext.model_validate(candidate['trip']),
                'Approval changed proposed trip')
        verify_visits(approved['trip'], approved['itinerary'], approved['validation'])
        record(current_case, {'seconds':elapsed,'status':approved['status']})
        current_case = 'enrichment_original'
        enrichment_trip = trip(departure_date='2026-12-09', arrival_minute=480,
                              departure_minute=900, daily={'start':480,'end':900},
                              selected={'V01':'must'})
        initial, details = generation(enrichment_trip)
        record(current_case, details)
        current_case = 'enrichment_recommendations'
        base = {'trip':enrichment_trip, 'visits':initial['itinerary']}
        preview, elapsed = success('/itineraries/enrichment?online_weather=false&limit=3', base)
        choices = [r for group in preview['groups'] for r in group['recommendations']]
        require(preview['individually_validated'] and not preview['jointly_validated'] and choices,
                'Expected individually validated suggestions')
        chosen = choices[0]
        addition = chosen['visit']['activity_id']
        require(addition not in enrichment_trip['selected'] and 0 <= chosen['score'] <= 100,
                'Invalid recommended experience')
        record(current_case, {'seconds':elapsed,'suggestions':len(choices),'addition':addition,'score':chosen['score']})
        current_case = 'enrichment_duplicate_rejected'
        record(current_case, expected_error('/itineraries/enrichment/apply', base | {'additions':[addition,addition]}, 422))
        current_case = 'enrichment_joint_preview'
        applied, elapsed = success('/itineraries/enrichment/apply?online_weather=false', base | {'additions':[addition]})
        require(applied['status'] == 'preview', 'Joint enrichment preview failed')
        covered = verify_visits(applied['trip'], applied['plan']['itinerary'], applied['plan']['validation'])
        require(set(enrichment_trip['selected']) | {addition} <= covered, 'Original/added experience lost')
        require(applied['after']['experiences'] == applied['before']['experiences']+1,
                'Unexpected enrichment experience count')
        record(current_case, {'seconds':elapsed,'status':applied['status'],'before':applied['before'],'after':applied['after']})
        current_case = 'concurrency_admission'
        record(current_case, concurrent_case(complex_trip()))
        current_case = 'invalid_trip'
        record(current_case, expected_error(GENERATE, trip(selected={'NOT_AN_ACTIVITY':'must'}), 422))
        current_case = 'unknown_city'
        record(current_case, expected_error('/cities/notacity/activities', None, 404))
        current_case = 'recovery_generation'
        _, details = generation(trip())
        record(current_case, details)
        current_case = 'final_health'
        health, elapsed = success('/health')
        require(health['status'] == 'ok', 'Health check failed after load')
        record(current_case, {'seconds':elapsed,'status':'ok'})
        time.sleep(5)
        report['final_memory'] = memory()
        report['status'] = 'passed'
    except Exception as exc:
        report['status'] = 'failed'
        report['failed_case'] = current_case
        report['failure'] = str(exc)
        raise
    finally:
        write()
        print(f"COMPREHENSIVE STRESS: {report['status']} ({len(report['cases'])} completed cases)", flush=True)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
                summary.write(f"## Comprehensive cloud stress: {report['status']}\n\n")
                summary.write(f"Completed checks: {len(report['cases'])}\n\n")
                summary.write("| Case | Seconds | Result | Cumulative peak MiB |\n|---|---:|---|---:|\n")
                for row in report['cases']:
                    summary.write(f"| {row['case']} | {row.get('seconds','—')} | {row.get('status',row.get('http_status','pass'))} | {row['memory']['cumulative_peak_mib']} |\n")
                if report['status']=='failed':
                    summary.write(f"\nFailed case: {report.get('failed_case')}\n")
                if 'final_memory' in report:
                    summary.write(f"\nFinal current memory: {report['final_memory']['current_mib']} MiB; cumulative peak: {report['final_memory']['cumulative_peak_mib']} MiB.\n")


if __name__ == '__main__':
    main()
