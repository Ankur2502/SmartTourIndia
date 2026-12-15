"""Opt-in single-process admission control for public deployment."""
import os
import logging
from time import monotonic

logger = logging.getLogger("uvicorn.error")
from threading import BoundedSemaphore
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from backend.isolation import PATHS, execute


def install_production(app):
    gate = BoundedSemaphore(1)

    @app.middleware('http')
    async def admission(request, call_next):
        if os.getenv('SMARTTOUR_PRODUCTION') != '1':
            return await call_next(request)
        if request.method == 'GET' and request.url.path == '/':
            from fastapi.responses import RedirectResponse
            return RedirectResponse('/app/', status_code=307)
        if request.method != 'POST' or not request.url.path.startswith('/api/v1/itineraries/'):
            return await call_next(request)
        if not gate.acquire(blocking=False):
            return JSONResponse(status_code=503, headers={'Retry-After': '5'}, content={
                'detail': 'Planner is busy. Please retry shortly.',
                'error': {'code': 'service_unavailable', 'status': 503}})
        started = monotonic()
        logger.info("Planning request started: %s", request.url.path)
        try:
            if request.url.path in PATHS:
                response = await run_in_threadpool(execute, request.url.path, request.url.query, await request.body())
            else:
                response = await call_next(request)
            logger.info("Planning request finished: %s HTTP %s %.2fs", request.url.path, response.status_code, monotonic() - started)
            return response
        except Exception:
            logger.exception("Planning request failed: %s after %.2fs", request.url.path, monotonic() - started)
            raise
        finally:
            gate.release()
