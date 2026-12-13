from test_free_time import setup, D
from algorithms.nearby_experiences import discover_candidates
from core.trip_context import Visit
import pytest


def test_discovers_all_kinds():
    t,c,m=setup(departure_minute=1200)
    rows=discover_candidates(t,[],c,m,max_extra_travel=None)
    assert {c[1][r.activity_id].kind for r in rows} == {'food','event','sightseeing'}


def test_excludes_selected_and_scheduled():
    t,c,m=setup(selected={'V01':'must','V02':'optional'},departure_minute=900)
    v=Visit(activity_id='V01',location_id='L01',day=D,start=600,end=600+c[1]['V01'].recommended_duration)
    rows=discover_candidates(t,[v],c,m,max_extra_travel=None)
    assert rows and not {'V01','V02'} & {r.activity_id for r in rows}


def test_both_legs_and_slack():
    t,c,m=setup(departure_location='L01')
    rows=discover_candidates(t,[],c,m,max_extra_travel=None)
    r=next(r for r in rows if r.location_id not in {'L01','L12'})
    assert r.additional_travel_minutes==20
    assert r.earliest_start==500
    assert r.latest_start==700-r.duration
    assert r.remaining_slack_minutes==r.slot.slack_minutes-r.duration-20


def test_detour_cap():
    t,c,m=setup()
    rows=discover_candidates(t,[],c,m,max_extra_travel=0)
    assert rows and all(r.location_id=='L12' for r in rows)


def test_too_short():
    t,c,m=setup(departure_minute=490)
    assert not discover_candidates(t,[],c,m,min_minutes=1,max_extra_travel=None)


def test_multiple_locations():
    t,c,m=setup(departure_minute=1200)
    rows=discover_candidates(t,[],c,m,max_extra_travel=None)
    for aid,a in c[1].items():
        assert {r.location_id for r in rows if r.activity_id==aid}==set(a.location_ids)


def test_invalid_cap():
    t,c,m=setup()
    with pytest.raises(ValueError): discover_candidates(t,[],c,m,max_extra_travel=-1)
