"""Consistent error metadata, preserving existing detail payloads."""
import logging
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)
CODES = {400:'bad_request',404:'not_found',405:'method_not_allowed',422:'invalid_request',503:'service_unavailable'}

def response(status, detail, code, headers=None):
    return JSONResponse(status_code=status, content=jsonable_encoder({
        'detail': detail, 'error': {'code': code, 'status': status}}), headers=headers)

async def http_error(request: Request, exc: HTTPException):
    return response(exc.status_code, exc.detail, CODES.get(exc.status_code,'http_error'), exc.headers)

async def validation_error(request: Request, exc: RequestValidationError):
    # Do not echo raw submitted values or exception objects.
    detail = [{k:e[k] for k in ('loc','msg','type') if k in e} for e in exc.errors()]
    return response(422, detail, 'request_validation_failed')

async def unexpected_error(request: Request, exc: Exception):
    logger.error('Unhandled API error', exc_info=(type(exc),exc,exc.__traceback__))
    return response(500, 'Internal server error', 'internal_error')

def install(app):
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(Exception, unexpected_error)
