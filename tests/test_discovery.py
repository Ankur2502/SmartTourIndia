from core.discovery import load_discovery

def test_metadata_coverage():
    m,c=load_discovery(); assert len(m)==24 and all(x['description'] for x in m.values())

def test_candidates_not_routable():
    _,c=load_discovery(); assert len(c)==6 and all(x['location_id'] is None for x in c)

def test_food_candidate():
    _,c=load_discovery(); assert any(x['name']=='Kashi Chat Bhandar' and x['food_id']=='F03' for x in c)
