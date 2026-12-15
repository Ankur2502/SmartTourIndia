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


def execute(path, query, body):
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
