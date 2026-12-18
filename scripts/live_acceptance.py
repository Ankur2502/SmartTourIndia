"""Manual, bounded acceptance test for the real SmartTourIndia deployment."""
import argparse
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from core.data_loader import load_city
from core.trip_context import TripContext
from scripts.cloud_comprehensive_stress import (
    CITIES, GENERATE, check_plan, complex_trip, require, trip, verify_visits,
)

PRODUCTION = 'https://smarttourindia.onrender.com'
OUTPUT = Path('live-results')
TIMEOUT = 180


def checked_base(value):
    value = value.rstrip('/')
    if value == PRODUCTION:
        return value
    parsed = urlsplit(value)
    if (parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')
            and not parsed.path and not parsed.query and not parsed.fragment
            and not parsed.username and not parsed.password):
        return value
    raise ValueError('Only the configured SmartTourIndia deployment or local test server is allowed')


def decode_json(raw, content_type):
    require(content_type.split(';', 1)[0].strip().lower() == 'application/json',
            f'Expected JSON, got {content_type!r}')
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise AssertionError('Empty, truncated or invalid JSON response') from exc
    require(isinstance(value, dict), 'Expected JSON object')
    return value


def http(base, path, payload=None, timeout=TIMEOUT):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(base + path, data=data, headers={'Accept':'application/json',
                  'Content-Type':'application/json', 'User-Agent':'SmartTourIndia-Acceptance/1.0'})
    started = time.monotonic()
    try:
        response = urlopen(req, timeout=timeout)
    except HTTPError as exc:
        response = exc
    with response:
        raw = response.read()
        return response.code, raw, response.headers.get('Content-Type',''), time.monotonic()-started


def api(base, path, payload=None, expected=200):
    code, raw, content_type, elapsed = http(base, '/api/v1'+path, payload)
    require(code == expected, f'{path}: expected HTTP {expected}, received HTTP {code}')
    result = decode_json(raw, content_type)
    if expected >= 400:
        require(result.get('error',{}).get('status') == expected and 'detail' in result,
                f'{path}: missing structured error response')
    return result, {'seconds':round(elapsed,3), 'http_status':code}


def readiness(base):
    """Observe startup readiness; do not assume the host was actually cold."""
    started = time.monotonic()
    attempts = []
    for index in range(3):
        before = time.monotonic()
        try:
            code, raw, ctype, elapsed = http(base, '/api/v1/health', timeout=45)
            row = {'http_status':code, 'seconds':round(elapsed,3)}
            attempts.append(row)
            if code == 200:
                try:
                    data = decode_json(raw, ctype)
                    if data.get('status') == 'ok':
                        return {'seconds':round(time.monotonic()-started,3), 'attempts':attempts,
                                'observed_cold_start': 'not established'}
                    row['reason'] = 'Health not ready'
                except AssertionError as exc:
                    row['reason'] = str(exc)
            elif code not in (429,502,503,504):
                raise AssertionError(f'Readiness unexpected HTTP {code}')
        except (OSError, URLError) as exc:
            attempts.append({'seconds':round(time.monotonic()-before,3),
                             'reason':type(exc).__name__})
        if index < 2:
            time.sleep(3)
    raise AssertionError(f'Health not ready after three bounded attempts: {attempts}')


class Report:
    def __init__(self, base, directory=OUTPUT):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.current = 'initialization'
        self.data = {'base_url':base, 'status':'running', 'checks':[], 'warnings':[]}
        self.write()

    def write(self):
        (self.directory/'acceptance.json').write_text(json.dumps(self.data,indent=2)+'\n',encoding='utf-8')

    def begin(self, case):
        self.current = case
        print('CASE', case, flush=True)

    def record(self, **details):
        row = {'case':self.current, 'result':'pass', **details}
        self.data['checks'].append(row)
        self.write()
        print(json.dumps(row), flush=True)

    def warning(self, message):
        self.data['warnings'].append(message)
        self.write()
        print('WARNING:', message, flush=True)

    def finish(self, failure=None):
        self.data['status'] = 'failed' if failure else 'passed'
        if failure:
            self.data.update(failed_case=self.current, failure=str(failure))
        self.write()
        print(f"ACCEPTANCE: {self.data['status']} ({len(self.data['checks'])} checks)", flush=True)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:
                f.write(f"## Live acceptance: {self.data['status']}\n\n")
                f.write(f"Target: {self.data['base_url']}\n\nCompleted checks: {len(self.data['checks'])}\n\n")
                f.write('| Check | Seconds | Result |\n|---|---:|---|\n')
                for row in self.data['checks']:
                    f.write(f"| {row['case']} | {row.get('seconds','—')} | {row['result']} |\n")
                if failure:
                    f.write(f"\nFailed check: {self.current}\n")
                for warning in self.data['warnings']:
                    f.write(f"\n- {warning}\n")


def api_cases(base, report):
    report.begin('first_readiness')
    ready = readiness(base)
    report.record(**ready)
    if ready['seconds'] > 60:
        report.warning('Initial readiness exceeded 60 seconds; review hosting startup behavior.')
    report.begin('official_city_registry')
    cities, timing = api(base, '/cities')
    require({c['id'] for c in cities['cities']} == set(CITIES), 'Official cities differ from local catalogue')
    report.record(**timing, cities=list(CITIES))
    report.begin('invalid_activity')
    _, timing = api(base, '/trips/validate', trip(selected={'NOT_AN_ACTIVITY':'must'}), 422)
    report.record(**timing)
    report.begin('unknown_city')
    _, timing = api(base, '/cities/notacity/activities', expected=404)
    report.record(**timing)
    report.begin('seven_day_comfort')
    payload = complex_trip()
    data, timing = api(base, GENERATE, payload)
    report.record(**timing, **check_plan(payload,data))
    if timing['seconds'] > 45:
        report.warning('Seven-day itinerary took over 45 seconds; inspect live response times.')


def browser_json(response):
    require(response.status == 200, f'{urlsplit(response.url).path}: HTTP {response.status}')
    return decode_json(response.body(), response.headers.get('content-type',''))


def matcher(path):
    return lambda response: urlsplit(response.url).path == '/api/v1'+path and response.request.method == 'POST'


def click_post(page, button, path):
    started = time.monotonic()
    with page.expect_response(matcher(path), timeout=190000) as info:
        button.click()
    response = info.value
    data = browser_json(response)
    payload = response.request.post_data_json
    return data, payload, {'seconds':round(time.monotonic()-started,3),'http_status':response.status}


def set_trip(page, payload):
    def clock(minutes):
        return f'{minutes//60:02}:{minutes%60:02}'
    for selector, value in (
        ('#arrival-date',payload['arrival_date']), ('#departure-date',payload['departure_date']),
        ('#arrival-time',clock(payload['arrival_minute'])), ('#departure-time',clock(payload['departure_minute'])),
        ('#daily-start',clock(payload['daily']['start'])), ('#daily-end',clock(payload['daily']['end'])),
        ('#food-budget',str(payload['food_budget']))):
        page.locator(selector).fill(value)
    page.locator('#hotel').select_option(payload['hotel_id'])
    page.locator('#mode').select_option(payload.get('mode','road'))
    page.locator('#diet').select_option(payload['diet'])
    page.locator('#comfort-enabled').set_checked(payload.get('comfort',{}).get('enabled',False))
    page.locator('#online-weather').set_checked(False)
    page.locator('#clear-selection').click()
    page.locator('#experience-kind').select_option('sightseeing')
    activities = load_city(payload['city'])[1]
    for aid, priority in payload['selected'].items():
        name = activities[aid].name
        page.get_by_label(f'Priority for {name}',exact=True).select_option(priority)


def check_request_trip(actual, expected):
    require(TripContext.model_validate(actual) == TripContext.model_validate(expected),
            'Browser sent different trip preferences')


def validate_form(page, expected):
    from playwright.sync_api import expect
    data, payload, timing = click_post(page,page.locator('#trip-fields button[type=submit]'),'/trips/validate')
    check_request_trip(payload,expected)
    check_request_trip(data['trip'],expected)
    require(data.get('valid') is True,'Browser trip validation not successful')
    expect(page.locator('#generate-itinerary')).to_be_enabled()
    expect(page.locator('#trip-status')).to_contain_text('Trip configuration validated')
    return timing


def rendered_plan(page):
    from playwright.sync_api import expect
    expect(page.locator('#itinerary-result')).to_contain_text('Independent validation passed.')
    expect(page.locator('#itinerary-result .timeline-entry').first).to_be_visible()


def wait_enrichment(page, response):
    from playwright.sync_api import expect
    data = browser_json(response)
    require(data.get('individually_validated') is True,'Recommendations not validated')
    expect(page.locator('#enrichment-status')).to_contain_text('eligible slack',timeout=10000)
    return data


def browser_cases(base, report, executable=None):
    from playwright.sync_api import sync_playwright, expect
    report.begin('browser_startup')
    with sync_playwright() as playwright:
        args = {'headless':True}
        if executable:
            args['executable_path'] = executable
        browser = playwright.chromium.launch(**args)
        context = browser.new_context(viewport={'width':1366,'height':900},
                                      locale='en-IN', timezone_id='Asia/Kolkata')
        # No tile/image traffic or unrelated external requests. Allow the actual Leaflet CDN.
        def route_request(route):
            url = urlsplit(route.request.url)
            if (url.scheme, url.netloc) == (urlsplit(base).scheme,urlsplit(base).netloc):
                route.continue_()
            elif url.scheme == 'https' and url.netloc == 'unpkg.com' and url.path.startswith('/leaflet@1.9.4/'):
                route.continue_()
            else:
                route.abort()
        context.route('**/*',route_request)
        page = context.new_page()
        page.set_default_timeout(15000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        try:
            started = time.monotonic()
            response = page.goto(base+'/app/',wait_until='domcontentloaded',timeout=60000)
            require(response and response.ok,'Browser could not load application')
            expect(page.locator('#city')).to_be_enabled(timeout=60000)
            expect(page.locator('#trip-fields')).to_have_js_property('disabled', False, timeout=60000)
            expect(page.locator('#status')).to_contain_text('Planning service connected',timeout=60000)
            require(set(page.locator('#city option').evaluate_all('(els)=>els.map(e=>e.value)')) == set(CITIES),
                    'Browser city dropdown differs from official registry')
            report.record(seconds=round(time.monotonic()-started,3))
            report.begin('browser_city_switching')
            started = time.monotonic()
            for city in ('jaipur','agra','ayodhya','varanasi'):
                page.locator('#city').select_option(city)
                expect(page.locator('#trip-fields')).to_have_js_property('disabled', False, timeout=45000)
                cat = load_city(city)
                sight = sorted(a.id for a in cat[1].values() if a.kind=='sightseeing')[0]
                expect(page.get_by_label('Priority for '+cat[1][sight].name,exact=True)).to_be_visible()
                require(cat[1][sight].location_ids[0] in page.locator('#hotel option').evaluate_all('(els)=>els.map(e=>e.value)'),
                        f'{city}: missing accommodation reference')
                expect(page.locator('#selection-count')).to_have_text('0 selected')
                page.get_by_label('Priority for '+cat[1][sight].name,exact=True).select_option('must')
            report.record(seconds=round(time.monotonic()-started,3), cities=list(CITIES))
            report.begin('browser_trip_validation')
            small = trip(departure_date='2026-12-09', arrival_minute=480, departure_minute=900,
                         daily={'start':480,'end':900}, selected={'V01':'must'},comfort={'enabled':False})
            set_trip(page,small)
            report.record(**validate_form(page,small))
            report.begin('browser_generate')
            with page.expect_response(matcher('/itineraries/enrichment'),timeout=240000) as en:
                plan, submitted, timing = click_post(page,page.locator('#generate-itinerary'),'/itineraries/generate')
                check_request_trip(submitted,small)
                details = check_plan(submitted,plan)
                rendered_plan(page)
                expect(page.locator('#generation-status')).to_have_text('Planning request completed.')
                report.record(**timing,**details)
                report.begin('browser_recommendations')
            wait_enrichment(page,en.value)
            cards = page.locator('#enrichment-results .enrichment-card')
            require(cards.count()>0,'No recommendations in known spare-time scenario')
            report.record(suggestions=cards.count())
            report.begin('browser_route')
            expect(page.locator('#route-panel')).to_be_visible()
            if page.evaluate('Boolean(window.L)'):
                expect(page.locator('#route-map .leaflet-marker-icon').first).to_be_visible()
                report.record(map_markers=page.locator('#route-map .leaflet-marker-icon').count(),tiles='not tested')
            else:
                expect(page.locator('#route-status')).to_contain_text('Map library unavailable')
                report.warning('Leaflet CDN unavailable; graceful map fallback verified. Tile rendering not tested.')
                report.record(map_markers=0, fallback=True,tiles='not tested')
            page.locator('#itinerary-panel').screenshot(path=str(report.directory/'itinerary.png'))
            report.begin('browser_enrichment_keep_original')
            original_text = page.locator('#itinerary-result').inner_text()
            checkbox = cards.first.locator('input[data-activity-id]')
            addition = checkbox.get_attribute('data-activity-id')
            checkbox.check()
            preview_button = page.get_by_role('button',name='Preview enriched itinerary',exact=True)
            enriched, sent, timing = click_post(page,preview_button,'/itineraries/enrichment/apply')
            require(sent['additions']==[addition] and enriched['status']=='preview','Expected joint preview of selected addition')
            covered = verify_visits(enriched['trip'],enriched['plan']['itinerary'],enriched['plan']['validation'])
            require({'V01',addition}<=covered,'Enriched plan lost a required experience')
            keep = page.get_by_role('button',name='Keep original',exact=True)
            expect(keep).to_be_visible()
            require(page.locator('#itinerary-result').inner_text()==original_text,'Preview mutated original itinerary')
            keep.click()
            expect(keep).to_have_count(0)
            require(page.locator('#itinerary-result').inner_text()==original_text,'Keep original changed itinerary')
            report.record(**timing,addition=addition)
            report.begin('browser_enrichment_accept')
            enriched, _, timing = click_post(page,preview_button,'/itineraries/enrichment/apply')
            require(enriched['status']=='preview','Second joint preview failed')
            verify_visits(enriched['trip'],enriched['plan']['itinerary'],enriched['plan']['validation'])
            accept = page.get_by_role('button',name='Accept enriched itinerary',exact=True)
            with page.expect_response(matcher('/itineraries/enrichment'),timeout=190000) as en2:
                accept.click()
                rendered_plan(page)
                expect(page.locator('#itinerary-result')).to_contain_text(load_city('varanasi')[1][addition].name)
            wait_enrichment(page,en2.value)
            report.record(**timing,addition=addition)
            report.begin('browser_overbooked_generation')
            crowded = complex_trip(1) | {'comfort':{'enabled':False},'daily':{'start':540,'end':1020},
                                        'arrival_minute':540,'departure_minute':1020}
            set_trip(page,crowded)
            validate_form(page,crowded)
            partial, submitted, timing = click_post(page,page.locator('#generate-itinerary'),'/itineraries/generate')
            check_request_trip(submitted,crowded)
            details = check_plan(submitted,partial,'partial')
            rendered_plan(page)
            expect(page.locator('#itinerary-result')).to_contain_text('Some selected experiences omitted')
            report.record(**timing,**details)
            report.begin('browser_alternatives')
            original_timeline = page.locator('#itinerary-result > .timeline-day').first.inner_text()
            output, sent, timing = click_post(page,page.get_by_role('button',name='Find alternatives',exact=True),
                                             '/itineraries/alternatives/from-incumbent')
            check_request_trip(sent['trip'],crowded)
            require(sent['visits']==partial['itinerary'],'Alternative search did not use original itinerary')
            require(output['status']=='alternatives_found' and output['alternatives'],'No alternatives returned')
            for candidate in output['alternatives']:
                require(candidate['requires_approval'],'Alternative lacks approval requirement')
                verify_visits(candidate['trip'],candidate['result']['visits'],candidate['validation'])
                require(all(candidate['trip']['selected'].get(a)=='must' for a in ('V01','V02')),
                        'Mandatory experiences removed or downgraded')
            expect(page.get_by_role('button',name='Approve this alternative',exact=True).first).to_be_visible()
            require(page.locator('#itinerary-result > .timeline-day').first.inner_text()==original_timeline,
                    'Alternative search mutated original timeline')
            report.record(**timing,alternatives=len(output['alternatives']))
            page.locator('#itinerary-result').screenshot(path=str(report.directory/'alternatives.png'))
            report.begin('browser_alternative_approval')
            with page.expect_response(matcher('/itineraries/enrichment'),timeout=190000) as en3:
                approved, sent, timing = click_post(page,page.get_by_role('button',name='Approve this alternative',exact=True).first,
                                                    '/itineraries/approve')
                require(sent['approved'] is True and approved['status']=='approved','Approval failed')
                check_request_trip(sent['original_trip'],crowded)
                check_request_trip(approved['trip'],sent['proposed_trip'])
                verify_visits(approved['trip'],approved['itinerary'],approved['validation'])
                expect(page.locator('#generation-status')).to_contain_text('Alternative approved and independently validated')
                rendered_plan(page)
            wait_enrichment(page,en3.value)
            report.record(**timing)
            report.begin('browser_mobile_layout')
            page.set_viewport_size({'width':390,'height':844})
            page.locator('#itinerary-panel').scroll_into_view_if_needed()
            expect(page.locator('#itinerary-result .timeline-entry').first).to_be_visible()
            viewport = page.evaluate('({width:innerWidth,scrollWidth:document.documentElement.scrollWidth})')
            require(viewport['scrollWidth']<=viewport['width']+2,f'Mobile horizontal overflow: {viewport}')
            page.screenshot(path=str(report.directory/'mobile.png'))
            require(not errors,f'Uncaught browser errors: {errors}')
            report.record(**viewport,uncaught_errors=len(errors))
        except Exception:
            try:
                page.screenshot(path=str(report.directory/'failure.png'),timeout=10000)
            except Exception as screenshot_error:
                report.warning(f'Failure screenshot could not be captured: {type(screenshot_error).__name__}')
            raise
        finally:
            context.close()
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',default=PRODUCTION)
    parser.add_argument('--chromium-executable',help='Optional executable for local test only')
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args = parser.parse_args()
    base = checked_base(args.base_url)
    if args.chromium_executable and base == PRODUCTION:
        parser.error('Custom browser executable is only allowed for local testing.')
    report = Report(base,args.output)
    try:
        api_cases(base,report)
        browser_cases(base,report,args.chromium_executable)
        report.begin('final_health')
        health,timing=api(base,'/health')
        require(health['status']=='ok','Service not healthy after acceptance tests')
        report.record(**timing)
    except Exception as exc:
        report.finish(exc)
        raise
    else:
        report.finish()


if __name__ == '__main__':
    main()
