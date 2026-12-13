from unittest.mock import Mock
import requests
from core.data_loader import load_city
from services.online_routing import route_matrix

def locations():
    loc,*_=load_city(); return dict(list(loc.items())[:2])

def provider():
    s=Mock(); s.get.return_value.json.return_value={'code':'Ok','distances':[[0,1200],[1400,0]],'durations':[[0,61],[121,0]]}; return s

def test_online(tmp_path):
    s=provider(); loc=locations(); a,b=sorted(loc); m=route_matrix(loc,online=True,cache_dir=tmp_path,session=s,buffer_minutes=2)
    assert m['source']=='osrm_driving' and m['minutes'][a][b]==4 and m['minutes'][b][a]==5 and m['minutes'][a][a]==0
    assert m['distance_km'][a][b]==1.2

def test_cache(tmp_path):
    s=provider(); loc=locations(); route_matrix(loc,online=True,cache_dir=tmp_path,session=s)
    assert route_matrix(loc,online=True,cache_dir=tmp_path,session=s)['routing_status']=='cache_hit'; assert s.get.call_count==1

def test_timeout(tmp_path):
    s=provider(); s.get.side_effect=requests.Timeout(); assert route_matrix(locations(),online=True,cache_dir=tmp_path,session=s)['routing_status']=='offline_fallback'

def test_missing_route(tmp_path):
    s=provider(); s.get.return_value.json.return_value['durations'][0][1]=None
    assert route_matrix(locations(),online=True,cache_dir=tmp_path,session=s)['source']=='offline_estimate'

def test_walking(tmp_path):
    s=provider(); assert route_matrix(locations(),mode='walking',online=True,cache_dir=tmp_path,session=s)['source']=='offline_estimate'; s.get.assert_not_called()

def test_offline(tmp_path):
    s=provider(); assert route_matrix(locations(),cache_dir=tmp_path,session=s)['routing_status']=='offline_requested'; s.get.assert_not_called()
