import json
import shutil
import pytest
from core.city_registry import registered_cities, REQUIRED
from core.data_loader import DATA, load_city

def test_existing_city():
    assert registered_cities()['varanasi']['name'] == 'Varanasi'
    assert load_city('varanasi')[0]

def test_dynamic_registration(tmp_path):
    folder = tmp_path / 'sample'
    shutil.copytree(DATA / 'varanasi', folder)
    (folder / 'city.json').write_text(json.dumps(dict(id='sample',name='Sample',state='Test',country='India')))
    assert list(registered_cities(tmp_path)) == ['sample']
    assert load_city('sample',tmp_path)[1]

def test_unregistered_folder_ignored(tmp_path):
    (tmp_path / 'draft').mkdir()
    assert registered_cities(tmp_path) == {}

def test_incomplete_dataset_rejected(tmp_path):
    folder = tmp_path / 'sample'; folder.mkdir()
    (folder / 'city.json').write_text(json.dumps(dict(id='sample',name='Sample',state='Test',country='India')))
    with pytest.raises(ValueError,match='Incomplete'): registered_cities(tmp_path)

def test_mismatched_manifest_rejected(tmp_path):
    folder = tmp_path / 'sample'; folder.mkdir()
    (folder / 'city.json').write_text(json.dumps(dict(id='other',name='Sample',state='Test',country='India')))
    with pytest.raises(ValueError,match='Invalid city manifest'): registered_cities(tmp_path)
