from html.parser import HTMLParser
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / 'frontend'

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'a' and attrs.get('href', '').startswith('#'):
            self.links.append(attrs['href'][1:])

def test_navigation_targets_and_unique_ids():
    page = Page()
    page.feed((FRONTEND / 'index.html').read_text(encoding='utf-8'))
    assert len(page.ids) == len(set(page.ids))
    assert set(page.links) <= set(page.ids)
    assert {'planner', 'experiences', 'preferences', 'itinerary-panel'} <= set(page.links)

def test_responsive_styles_and_accessibility_hooks():
    css = (FRONTEND / 'styles.css').read_text(encoding='utf-8')
    html = (FRONTEND / 'index.html').read_text(encoding='utf-8')
    assert '@media (max-width:600px)' in css
    assert 'prefers-reduced-motion:reduce' in css
    assert '.skip-link:focus' in css
    assert 'aria-label="Planner sections"' in html
    assert 'name="viewport"' in html

def test_existing_integration_mounts_preserved():
    page = Page()
    page.feed((FRONTEND / 'index.html').read_text(encoding='utf-8'))
    assert {'trip-form','generate-itinerary','itinerary-result','enrichment-results','route-map','route-day','online-weather'} <= set(page.ids)
