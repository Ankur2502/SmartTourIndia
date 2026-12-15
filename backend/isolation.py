"""Bounded one-shot planning processes for the production API."""
import base64
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import time
from starlette.responses import Response, JSONResponse

logger = logging.getLogger('uvicorn.error')
PATHS = frozenset('/api/v1/itineraries/' + p for p in (
    'generate', 'alternatives', 'alternatives/from-incumbent', 'enrichment/apply'))
LIMIT = 400 * 1024 * 1024
TIMEOUT = 170


def memory_current():
    for path in ('/sys/fs/cgroup/memory.current', '/sys/fs/cgroup/memory/memory.usage_in_bytes'):
        try:
            return int(Path(path).read_text().strip())
        except (OSError, ValueError):
            pass
    return None


def unavailable(detail):
    return JSONResponse(status_code=503, content={'detail':detail,
        'error':{'code':'service_unavailable','status':503}})


def _execute(path, query, body, mode="solver", hints=None, deadline=None):
    payload = json.dumps({'path':path,'query':query,'body':base64.b64encode(body).decode()}).encode()
    env = dict(os.environ, SMARTTOUR_PRODUCTION='0', SMARTTOUR_SOLVER_WORKERS='1', SMARTTOUR_HYBRID_MODE=mode,
               SMARTTOUR_HINTS=json.dumps(hints or []))
    deadline = time.monotonic() + TIMEOUT if deadline is None else deadline
    peak = 0
    if (memory_current() or 0) >= LIMIT:
        return unavailable('Planner memory budget is currently unavailable.')
    try:
        with subprocess.Popen([sys.executable,'-m','backend.isolated_worker'],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env) as proc:
            try:
                pending = payload
                while True:
                    current = memory_current()
                    peak = max(peak, current or 0)
                    if current is not None and current >= LIMIT:
                        return unavailable('Planning exceeded the cloud memory safety budget. Try a smaller selection or shorter trip.')
                    if time.monotonic() >= deadline:
                        return unavailable('Planning exceeded the cloud execution budget. Please try a smaller selection.')
                    try:
                        output, _ = proc.communicate(input=pending, timeout=0.1)
                        break
                    except subprocess.TimeoutExpired:
                        pending = None
                if proc.returncode != 0:
                    return unavailable('Optimization worker stopped before returning a result.')
                result = json.loads(output)
                return Response(base64.b64decode(result['body']), status_code=result['status'], media_type='application/json')
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                logger.info('Isolated planner finished; sampled container peak %.1f MiB', peak / 1048576)
    except (OSError, ValueError, KeyError, TypeError):
        logger.exception('Isolated planner failed')
        return unavailable('Optimization worker could not return a response.')


def _candidate(response):
    if response.status_code != 200:
        return None
    try:
        data = json.loads(response.body)
        if (data['status'] in ('complete', 'partial') and data['validation']['valid'] is True
                and data['diagnosis']['validated'] is True and not data['diagnosis']['missing_mandatory']):
            return data
    except (ValueError, KeyError, TypeError):
        pass
    return None


def _prefer_bounded_search(body, candidate):
    """Conservative production routing rule; only bypass solver for complete plans."""
    if not candidate or candidate['status'] != 'complete':
        return False
    try:
        from datetime import date
        trip = json.loads(body)
        days = (date.fromisoformat(trip['departure_date'])-date.fromisoformat(trip['arrival_date'])).days+1
        return days >= 5 and len(trip['selected']) >= 12 and trip.get('comfort', {}).get('enabled', False)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def _alternative_payload(response):
    if response.status_code != 200:
        return None
    try:
        data = json.loads(response.body)
        if data['status'] == 'alternatives_found' and data['alternatives'] and all(
            a['validation']['valid'] is True and a['requires_approval'] is True
            for a in data['alternatives']):
            return data
        if data['status'] == 'complete' and data['diagnosis']['validated'] is True:
            return data
    except (ValueError, KeyError, TypeError):
        pass
    return None


def _alternative_search(path, query, body):
    deadline = time.monotonic() + TIMEOUT
    cheap = _execute(path, query, body, mode='alternative_greedy', deadline=min(deadline, time.monotonic()+35))
    if cheap.status_code == 422:
        return cheap
    saved = _alternative_payload(cheap)
    if saved is not None:
        if saved['status'] == 'complete':
            return cheap
        try:
            from datetime import date
            request = json.loads(body)
            trip = request['trip'] if path.endswith('/from-incumbent') else request
            days = (date.fromisoformat(trip['departure_date'])-date.fromisoformat(trip['arrival_date'])).days+1
            if days >= 5 and len(trip['selected']) >= 12 and trip.get('comfort', {}).get('enabled'):
                saved['search_warning'] = 'Resource-intensive trip: validated heuristic alternatives returned without global optimization.'
                return JSONResponse(saved)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    # The cheap stage is isolated and fully reaped before starting CP-SAT.
    optimized = _execute(path, query, body, deadline=deadline)
    if saved is None or optimized.status_code not in (200, 503):
        return optimized
    other = _alternative_payload(optimized)
    if other is not None and other['status'] == 'complete':
        return optimized
    if saved['status'] == 'complete':
        return cheap
    if other is None:
        saved['search_warning'] = 'Retained validated alternatives from the heuristic stage; solver did not return usable alternatives.'
        return JSONResponse(saved)
    # Merge independently validated candidates using the existing ranking policy.
    from urllib.parse import parse_qs
    limit = 3 if path.endswith('/from-incumbent') else int(parse_qs(query).get('max_alternatives', ['3'])[0])
    def key(a):
        m = a['ranking_metrics']
        return (m['preferred_removed'], m['optional_removed'], m['extra_days'], m['extra_budget_inr'],
                len(m['changed_fields']), m['daily_window_change_minutes'],
                m['travel_minutes'] if m['travel_minutes'] is not None else float('inf'),
                m['food_cost_inr'] if m['food_cost_inr'] is not None else float('inf'))
    rows = sorted(other['alternatives'] + saved['alternatives'], key=key)
    seen = set(); merged = []
    for a in rows:
        signature = json.dumps(a['trip'], sort_keys=True)
        if signature not in seen:
            seen.add(signature); merged.append(dict(a, rank=len(merged)+1))
        if len(merged) >= limit:
            break
    other['alternatives'] = merged
    other['heuristic_searches'] = saved['searches']
    return JSONResponse(other)


def execute(path, query, body):
    if path in ('/api/v1/itineraries/alternatives', '/api/v1/itineraries/alternatives/from-incumbent'):
        return _alternative_search(path, query, body)
    if path != '/api/v1/itineraries/generate':
        return _execute(path, query, body)
    deadline = time.monotonic() + TIMEOUT
    fallback = _execute(path, query, body, mode='greedy', deadline=min(deadline, time.monotonic()+25))
    candidate = _candidate(fallback)
    if fallback.status_code == 422:
        return fallback
    if _prefer_bounded_search(body, candidate):
        candidate['metrics']['optimization_method'] = 'adaptive_heuristic'
        candidate['warnings'].append('Complete validated heuristic itinerary; global CP-SAT skipped for resource-intensive trip. Optimality not proven.')
        return JSONResponse(candidate)
    optimized = _execute(path, query, body, hints=candidate['itinerary'] if candidate else None, deadline=deadline)
    if candidate is None:
        return optimized
    result = _candidate(optimized)
    if result is not None and result['metrics']['weighted_coverage'] >= candidate['metrics']['weighted_coverage']:
        return optimized
    if optimized.status_code not in (200, 503):
        return optimized
    candidate['metrics']['optimization_method'] = 'greedy_fallback'
    candidate['warnings'].append('Validated heuristic itinerary returned; CP-SAT did not produce a usable solution with equal or higher weighted coverage.')
    return JSONResponse(candidate)
