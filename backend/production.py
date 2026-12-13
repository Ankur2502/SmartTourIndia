"""Opt-in single-process admission control for public deployment."""
import os
from threading import BoundedSemaphore
from fastapi.responses import JSONResponse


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
        try:
            return await call_next(request)
        finally:
            gate.release()
