"""Discovery metadata; unverified named outlets are not routing nodes."""
import json
from .data_loader import DATA, load_city
from pathlib import Path

def load_discovery(city='varanasi', root=DATA):
    _, activities, *_ = load_city(city, root)
    def read(name):
        return json.loads((Path(root)/city/(name+'.json')).read_text(encoding='utf8'))
    metadata, candidates = read('activity_metadata'), read('outlet_candidates')
    if set(metadata)!=set(activities): raise ValueError('Metadata coverage mismatch')
    if any(not m['description'].strip() for m in metadata.values()): raise ValueError('Missing description')
    if len({c['id'] for c in candidates})!=len(candidates): raise ValueError('Duplicate candidate')
    for c in candidates:
        if c['food_id'] not in activities or activities[c['food_id']].kind!='food': raise ValueError('Invalid food reference')
        if c['location_id'] is not None: raise ValueError('Candidate must not be a routing node')
    return metadata,candidates

if __name__=='__main__':
    m,c=load_discovery()
    print(f'Activity descriptions: {len(m)}')
    print(f'Unverified named outlet candidates: {len(c)}')
    print('Discovery validation passed. No new verified routing locations.')
