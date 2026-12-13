from test_greedy import trip
from core.data_loader import load_city
from core.trip_context import Visit
from core.rest_planning import rest_ids
from services.routing import build_matrices
from algorithms.comfort_quality import improve_comfort, route_metrics


def fixture():
    t=trip(selected={}, comfort={'enabled':True,'enforce_rest':True,'meals':{},'max_continuous_minutes':120})
    cat=load_city(); matrix=build_matrices(cat[0],t.mode)
    for a,row in matrix['minutes'].items():
        for b in row: row[b]=0 if a==b else 10
    d=t.days()[0]
    v=Visit(activity_id=rest_ids(t,d)[0],location_id='L12',day=d,start=500,end=520)
    return t,cat,matrix,v


def test_relocate_rest_without_changing_time():
    t,c,m,v=fixture(); rows,report=improve_comfort(t,[v],c,m)
    assert report['valid'] and rows[0].location_id==t.hotel_id
    assert (rows[0].start,rows[0].end)==(v.start,v.end)
    assert route_metrics(t,rows,m)[0]==0 and route_metrics(t,[v],m)[0]==20
    assert v.location_id=='L12'


def test_invalid_input_not_modified():
    t,c,m,v=fixture(); v=v.model_copy(update={'end':510})
    rows,report=improve_comfort(t,[v],c,m)
    assert not report['valid'] and rows==[v]


def test_preserve_catalogue_visit():
    t,c,m,v=fixture(); t.selected={'V01':'must'}; t.comfort.max_continuous_minutes=300
    a=c[1]['V01']; attraction=Visit(activity_id=a.id,location_id=a.location_ids[0],day=v.day,start=600,end=600+a.recommended_duration)
    rows,report=improve_comfort(t,[v,attraction],c,m)
    assert report['valid'] and attraction in rows
    assert route_metrics(t,rows,m)[0]<=route_metrics(t,[v,attraction],m)[0]
