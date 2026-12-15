import json
from datetime import date
from backend import isolation
from core.trip_context import TripContext
from core.data_loader import load_city
from services.routing import build_matrices
from algorithms.greedy import generate
from algorithms.adaptive_quality import improve, metrics
from starlette.responses import JSONResponse


def test_large_complete_candidate_skips_global_solver(monkeypatch):
    data={'status':'complete','validation':{'valid':True},'diagnosis':{'validated':True,'missing_mandatory':[]},'metrics':{},'warnings':[]}
    calls=[]
    def worker(*a,**kw):
        calls.append(kw['mode']); return JSONResponse(data)
    monkeypatch.setattr(isolation,'_execute',worker)
    body=json.dumps(dict(arrival_date='2026-12-09',departure_date='2026-12-15',selected={str(i):'must' for i in range(15)},comfort={'enabled':True})).encode()
    response=isolation.execute('/api/v1/itineraries/generate','',body)
    assert calls==['greedy']
    assert json.loads(response.body)['metrics']['optimization_method']=='adaptive_heuristic'
    assert not isolation._prefer_bounded_search(body,dict(data,status='partial'))


def test_local_search_preserves_validity_and_coverage():
    trip=TripContext(arrival_date=date(2026,12,9),departure_date=date(2026,12,11),arrival_minute=360,departure_minute=1260,daily={'start':360,'end':1260},hotel_id='L01',selected={'V01':'must','V02':'must','V03':'preferred','V04':'optional'},food_budget=5000)
    catalogue=load_city(); matrix=build_matrices(catalogue[0],trip.mode)
    initial=generate(trip,catalogue,matrix)
    assert initial['validation']['valid']
    rows,report,q=improve(trip,initial['visits'],catalogue,matrix,max_trials=100)
    assert report['valid']
    assert sorted(v.activity_id for v in rows)==sorted(v.activity_id for v in initial['visits'])
    assert q['adaptive_quality_score']>=metrics(trip,initial['visits'],catalogue,matrix,initial['validation'])['adaptive_quality_score']
    assert q['adaptive_trials']<=100
    assert q["travel_minutes"] <= metrics(trip,initial["visits"],catalogue,matrix,initial["validation"])["travel_minutes"]
