"""Offline regression checks for the deployment acceptance harness."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import live_acceptance as live
from scripts.cloud_comprehensive_stress import trip


class LiveAcceptanceTests(unittest.TestCase):
    def test_target_guard(self):
        self.assertEqual(live.checked_base(live.PRODUCTION+'/'),live.PRODUCTION)
        self.assertEqual(live.checked_base('http://127.0.0.1:8123'),'http://127.0.0.1:8123')
        for target in ('https://example.org','http://smarttourindia.onrender.com',
                       'https://smarttourindia.onrender.com.evil.test',
                       'http://localhost:8123/path','http://user@localhost:8123'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                live.checked_base(target)

    def test_json_contract(self):
        self.assertEqual(live.decode_json(b'{"status":"ok"}','application/json; charset=utf-8'),{'status':'ok'})
        for raw,ctype in ((b'', 'application/json'),(b'{"status":','application/json'),
                          (b'[]','application/json'),(b'{}','text/html')):
            with self.subTest(raw=raw,ctype=ctype), self.assertRaises(AssertionError):
                live.decode_json(raw,ctype)

    def test_readiness_retries_transient_html(self):
        with patch.object(live,'http',side_effect=[
            (503,b'<html>starting</html>','text/html',1.0),
            (200,b'{"status":"ok"}','application/json',0.2),
        ]) as request, patch.object(live.time,'sleep'):
            ready=live.readiness(live.PRODUCTION)
            self.assertEqual(request.call_count,2)
            self.assertEqual([x['http_status'] for x in ready['attempts']],[503,200])
            self.assertEqual(ready['observed_cold_start'],'not established')

    def test_readiness_bounded(self):
        with patch.object(live,'http',return_value=(503,b'', 'text/html',1.0)) as request, patch.object(live.time,'sleep'):
            with self.assertRaisesRegex(AssertionError,'three bounded attempts'):
                live.readiness(live.PRODUCTION)
            self.assertEqual(request.call_count,3)

    def test_readiness_permanent_failure_not_retried(self):
        with patch.object(live,'http',return_value=(404,b'{}','application/json',0.1)) as request:
            with self.assertRaisesRegex(AssertionError,'unexpected HTTP 404'):
                live.readiness(live.PRODUCTION)
            request.assert_called_once()

    def test_planning_post_not_retried(self):
        with patch.object(live,'http',return_value=(503,b'{}','application/json',0.1)) as request:
            with self.assertRaisesRegex(AssertionError,'received HTTP 503'):
                live.api(live.PRODUCTION,live.GENERATE,trip())
            request.assert_called_once()

    def test_structured_errors(self):
        payload=b'{"detail":"Invalid","error":{"status":422,"code":"invalid_request"}}'
        with patch.object(live,'http',return_value=(422,payload,'application/json',0.1)):
            _,timing=live.api(live.PRODUCTION,'/trips/validate',{},422)
            self.assertEqual(timing['http_status'],422)
        with patch.object(live,'http',return_value=(422,b'{"detail":"Invalid"}','application/json',0.1)):
            with self.assertRaisesRegex(AssertionError,'structured error'):
                live.api(live.PRODUCTION,'/trips/validate',{},422)

    def test_trip_comparison(self):
        payload=trip()
        from core.trip_context import TripContext
        canonical=TripContext.model_validate(payload).model_dump(mode='json')
        live.check_request_trip(canonical,payload)
        with self.assertRaisesRegex(AssertionError,'different trip'):
            live.check_request_trip(canonical|{'mode':'walking'},payload)

    def test_failure_report_contains_completed_checks(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(live.os.environ,{'GITHUB_STEP_SUMMARY':''}):
            report=live.Report(live.PRODUCTION,Path(d))
            report.begin('completed')
            report.record(seconds=1)
            report.begin('failure')
            report.finish(AssertionError('Test failed'))
            saved=json.loads((Path(d)/'acceptance.json').read_text())
            self.assertEqual(saved['status'],'failed')
            self.assertEqual(saved['failed_case'],'failure')
            self.assertEqual(len(saved['checks']),1)


if __name__=='__main__':
    unittest.main()
