from core.data_loader import load_city

def test_catalogue():
    l,a,h,e,o=load_city(); assert len(l)==20 and len(a)==24

def test_season():
    _,a,*_=load_city(); assert 12 in a['F02'].available_months and 6 not in a['F02'].available_months

def test_shared_location():
    _,a,*_=load_city(); assert a['E01'].location_ids==a['V02'].location_ids

def test_multiple_outlets():
    _,a,*_=load_city(); assert len(a['F04'].location_ids)>1

def test_event_buffer():
    _,a,_,e,_=load_city(); assert e['E01']['arrival_buffer']+e['E01']['event_duration']==a['E01'].recommended_duration
