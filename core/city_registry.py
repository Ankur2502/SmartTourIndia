"""Discover complete, explicitly registered city datasets."""
import json
from pathlib import Path
from core.data_loader import DATA

REQUIRED = frozenset(('locations','attractions','events','food','opening_hours','food_outlets','event_schedules','activity_metadata','outlet_candidates'))

def registered_cities(root=DATA, *, include_experimental=True):
    result = {}
    for folder in sorted(Path(root).iterdir(), key=lambda p: (p.name != 'varanasi', p.name)):
        if not folder.is_dir() or not folder.name.isascii() or not folder.name.isalpha() or not folder.name.islower():
            continue
        manifest = folder / 'city.json'
        if not manifest.is_file():
            continue
        row = json.loads(manifest.read_text(encoding='utf8'))
        if not isinstance(row, dict) or row.get('id') != folder.name or any(not isinstance(row.get(k),str) or not row[k].strip() for k in ('name','state','country')):
            raise ValueError(f'Invalid city manifest: {folder.name}')
        missing = sorted(n for n in REQUIRED if not (folder / (n+'.json')).is_file())
        if missing:
            raise ValueError(f'Incomplete city dataset {folder.name}: {missing}')
        experimental = row.get('experimental', False)
        if type(experimental) is not bool:
            raise ValueError(f'Invalid experimental flag: {folder.name}')
        if experimental and not include_experimental:
            continue
        result[folder.name] = {k:row[k] for k in ('id','name','state','country')}
    return result
