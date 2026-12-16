# Phase 15.2.7 — Live deployment acceptance

This patch follows Phase 15.2.6.3.6 (Comprehensive Stress). It adds a manually triggered live acceptance workflow, without modifying the planner, frontend, Docker configuration, city catalogue, or existing CI workflows.

## Procedure

1. Extract the ZIP into the existing repository root, including the hidden `.github` directory.
2. Commit and push the four new files to `main`.
3. Confirm the latest application deployment is healthy in Render before running the workflow. The workflow targets the fixed public URL https://smarttourindia.onrender.com and does not deploy or modify it.
4. In GitHub Actions, select **SmartTourIndia Live Acceptance**, select **Run workflow**, choose `main`, and run.
5. Open the job summary and download **smarttourindia-live-acceptance** from the artifacts section. Evidence includes `acceptance.json` and browser screenshots (where captured). They are retained for seven days.

No local Docker, local server, personal API key or added hosting subscription is required. The manual GitHub-hosted workflow consumes the repository's available Actions allowance. It runs one test at a time, does not periodically wake the platform, and does not simulate a traffic flood on the public service. Do not run multiple acceptance workflows simultaneously or conduct this test while demonstrating the application to another user.

## Expected checks

The workflow contains nine fast harness regression tests and 18 named live checks:

| Area | Live checks |
|---|---|
| Service availability | Initial readiness observation and final health |
| API contract | Official city registry, structured invalid activity (422), unsupported city (404) |
| Long trip | Seven-day comfort itinerary with 15 selected experiences, independently validated |
| Browser | App startup and all four city switches (Varanasi, Jaipur, Agra, Ayodhya); correct catalogue and cleared selections |
| Planning | Submit and validate the trip through the real form; generate and display a validated itinerary |
| Enrichment | Display recommendations, preview one addition, keep original, then accept a newly validated preview |
| Route | Display route markers if Leaflet loads, or confirm the documented graceful fallback |
| Alternatives | Generate a valid partial plan for an overbooked trip; compare candidates; explicitly approve a validated candidate |
| Responsive | Verify mobile-width itinerary rendering, no horizontal page overflow and no uncaught JavaScript errors |

The browser uses real inputs, clicks, deployment responses and DOM assertions. It does not mock the application backend in the GitHub workflow. The runner independently validates returned visits against the repository's catalogue and offline routing model, including mandatory coverage, food cost and workload. Enrichment acceptance is a frontend state change rather than server-side persistence.

The first readiness check permits up to three 45-second read attempts (with a brief gap) for transient service startup, including malformed or empty startup responses. No planning POST is automatically repeated by the harness. The browser's existing read-only retry policy is left unchanged. Readiness is measured from the actual request; this cannot prove a true cold start because the service may already be warm. A manual check after natural inactivity can separately observe the first browser load without forcing downtime or continuously pinging the service.

The test uses fixed offline dates and no live weather or online routing. Third-party map tiles and enrichment images are deliberately blocked to avoid unnecessary network traffic; Leaflet CDN loading and route markers are checked if available. Tile rendering, external weather availability and real travel conditions are outside the scope. A missing Leaflet library is recorded as a warning only if the UI gracefully retains the itinerary. The workflow does not measure the live server's RAM or prove unlimited capacity. Memory evidence is from the separate constrained-container stress workflow.

The workflow fails on an unexpected HTTP response, invalid JSON, failed independent validation, missing required UI state, startup timeout, or a detectable uncaught browser error. It records timings, not a service-level guarantee; readiness above 60 seconds and the seven-day request above 45 seconds are advisory warnings.

## Local testing

Run:
```bash
python -m unittest discover -s tests -p test_live_acceptance.py -v
```

The test harness depends on the prior comprehensive stress fixture/validator module. For local-only debugging, it accepts an HTTP loopback target and optional local Chromium executable:

```bash
python -m scripts.live_acceptance --base-url http://127.0.0.1:8000
```

This requires a running local instance and a Playwright Chromium installation. The GitHub workflow installs the browser itself. It is the authoritative verification on the real Render host.
