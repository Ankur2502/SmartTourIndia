import pytest
from core.data_loader import load_city
from core.models import Location
from services.routing import build_matrices,haversine_km,with_custom_location,nearest_locations

def test_distance():
    a=Location(id='a',name='A',latitude=0,longitude=0)
    b=Location(id='b',name='B',latitude=0,longitude=1)
    assert haversine_km(a,b)==pytest.approx(111.195,rel=.001)

def test_matrix():
    l,*_=load_city(); m=build_matrices(l)
    assert len(m['minutes'])==20
    for i in l:
        assert set(m['minutes'][i])==set(l)
        for j in l:
            assert m['minutes'][i][j]==m['minutes'][j][i]
            assert (m['minutes'][i][j]==0)==(i==j)

def test_modes():
    l,*_=load_city(); w=build_matrices(l,'walking'); r=build_matrices(l,'road')
    assert w['minutes']['L01']['L11']>r['minutes']['L01']['L11']

def test_buffer():
    l,*_=load_city(); a=build_matrices(l); b=build_matrices(l,buffer_minutes=3)
    assert b['minutes']['L01']['L02']==a['minutes']['L01']['L02']+3
    assert b['minutes']['L01']['L01']==0

def test_custom():
    l,*_=load_city(); h=Location(id='hotel',name='Hotel',latitude=25.3,longitude=83.0)
    x=with_custom_location(l,h); assert len(x)==21 and len(l)==20
    assert build_matrices(x)['minutes']['hotel']['L01']>0
    with pytest.raises(ValueError): with_custom_location(x,h)

def test_nearest():
    l,*_=load_city(); m=build_matrices(l); ids=nearest_locations('L01',m,3)
    assert len(ids)==3 and 'L01' not in ids
    assert [m['minutes']['L01'][j] for j in ids]==sorted(m['minutes']['L01'][j] for j in ids)

def test_invalid():
    with pytest.raises(ValueError): build_matrices({},'plane')
    with pytest.raises(ValueError): build_matrices({},buffer_minutes=-1)
