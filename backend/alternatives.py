"""Bounded alternative search and explicit, stateless approval."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from core.trip_context import TripContext, Visit
from core.validator import validate
from backend.trips import validate_trip
from backend.discovery import catalogue
from services.routing import build_matrices
from algorithms.planner import plan
from backend.alternative_budget import solver_options

router = APIRouter(prefix='/api/v1', tags=['alternatives'])

@router.post('/itineraries/alternatives')
def alternatives(trip: TripContext, time_limit: int = Query(5, ge=1, le=10),
                 max_attempts: int = Query(5, ge=1, le=10),
                 max_alternatives: int = Query(3, ge=1, le=5)):
    validate_trip(trip)
    data = catalogue(trip.city)
    matrix = build_matrices(data[0], trip.mode)
    try:
        output = plan(trip, catalogue=data, matrices=matrix, context=True,
                      time_limit=time_limit, max_attempts=max_attempts,
                      max_alternatives=max_alternatives, **solver_options())
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.split('.')[0] == 'ortools':
            raise HTTPException(503, detail='Optimization engine unavailable: install OR-Tools') from exc
        raise
    return output

class IncumbentRequest(BaseModel):
    trip: TripContext
    visits: list[Visit] = Field(max_length=200)

@router.post('/itineraries/alternatives/from-incumbent')
def alternatives_from_incumbent(request: IncumbentRequest, time_limit: int = Query(10, ge=1, le=30),
                                max_attempts: int = Query(3, ge=1, le=10)):
    from backend.enrichment_apply import metrics
    trip = request.trip
    validate_trip(trip)
    data = catalogue(trip.city)
    matrix = build_matrices(data[0], trip.mode)
    report = validate(trip, request.visits, catalogue=data, matrices=matrix)
    if not report['valid']:
        raise HTTPException(422, detail='Original itinerary failed revalidation')
    result = dict(metrics(trip, request.visits, data, matrix), status='FEASIBLE', visits=request.visits, validation=report)
    return plan(trip, catalogue=data, matrices=matrix, context=True, time_limit=time_limit,
                max_attempts=max_attempts, max_alternatives=3, original_result=result, **solver_options())

class Approval(BaseModel):
    original_trip: TripContext
    proposed_trip: TripContext
    visits: list[Visit] = Field(max_length=200)
    approved: bool = False

@router.post('/itineraries/approve')
def approve(request: Approval):
    if not request.approved:
        raise HTTPException(422, detail='Explicit approval required')
    original, proposed = request.original_trip, request.proposed_trip
    validate_trip(original)
    validate_trip(proposed)
    # Only the existing relaxation/reduction dimensions may change.
    allowed = {'selected','departure_date','daily','pace','food_budget','allow_shortening'}
    before, after = original.model_dump(), proposed.model_dump()
    if any(before[k] != after[k] for k in before.keys()-allowed):
        raise HTTPException(422, detail='Protected trip requirements changed')
    if any(original.selected.get(k)!=v for k,v in proposed.selected.items()) or any(proposed.selected.get(k)!='must' for k,v in original.selected.items() if v=='must'):
        raise HTTPException(422, detail='Activity priorities or mandatory activities changed')
    data = catalogue(proposed.city)
    matrix = build_matrices(data[0], proposed.mode)
    report = validate(proposed, request.visits, catalogue=data, matrices=matrix)
    if not report['valid']:
        raise HTTPException(422, detail={'message':'Proposed itinerary failed validation','validation':report})
    return {'status':'approved','trip':proposed,'itinerary':request.visits,'validation':report,
            'changes':{k:{'before':before[k],'after':after[k]} for k in before if before[k]!=after[k]}}
