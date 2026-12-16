# Phase 15.2.6.3.6 — Comprehensive cloud stress

This test-only patch follows Phase 15.2.6.3.5. It adds a manually triggered GitHub Actions workflow and leaves the existing CI, Dockerfile, API, algorithms, city datasets and UI unchanged.

## Run

1. Extract the ZIP into the SmartTourIndia repository root, retaining subdirectories including the hidden `.github` folder.
2. Commit the four new files and push to the default branch (`main`).
3. Open the repository's **Actions** tab, select **SmartTourIndia Comprehensive Stress**, click **Run workflow**, select `main`, then click **Run workflow** again.
4. Open the run and inspect the job summary and the **smarttourindia-comprehensive-stress** artifact. The JSON report records completed checks with timing, validation and cumulative memory data; logs and container state are also retained for seven days.

No local Docker or running laptop is required. No external routing/weather requests are made by the probes. The test uses an isolated GitHub-hosted Docker container, not the deployed public service. The workflow is manual so it does not consume additional runner minutes on every push; it uses the repository's available Actions allowance. The existing normal CI still runs on pushes.

## Coverage and pass criteria

The workflow builds the same production Docker image and starts one instance with a hard 512 MiB memory allocation, no additional swap and 0.5 CPU. It asserts these limits from Docker and cgroup v2, verifies the official city registry, and performs 25 named checks:

- Four supported cities: Varanasi, Jaipur, Agra and Ayodhya. Each has a two-day road trip and a two-day walking trip with sightseeing and vegetarian food; the walking trip includes an event where available in the catalogue.
- Two repeated seven-day, 15-sight comfort trips (meals, rest and daily workload).
- Deliberately overbooked trip requiring a valid partial plan, followed by ranked alternatives from the existing itinerary.
- Alternative rejection without consent, rejection of a protected diet change, and successful explicit approval.
- A short itinerary with spare time, recommendations, duplicate-addition rejection, and independently validated joint enrichment preview.
- Two overlapping planner requests: one accepted and one structured HTTP 503 busy response with Retry-After. Unknown activity and unknown city return structured 422 and 404 responses respectively, followed by a successful new itinerary and healthy service.

Every expected successful plan must include all mandatory visits, satisfy the expected full or partial coverage, and pass a separate invocation of the independent validator on the runner. The validator uses the same offline catalogue and routing model, not live travel conditions. The test checks consistency of coverage, food cost and workload. A memory failure, restart, OOM event, missing cgroup counters, invalid response, unmet assertion or unhandled HTTP failure makes the workflow fail.

The cgroup peak is cumulative for the container lifetime, not a per-request peak. Final current memory is sampled after a five-second idle period. The existing 400 MiB planner safety guard is unchanged; the workflow checks the actual hard limit and OOM counters rather than claiming every workload will stay under 400 MiB. The concurrency test exercises busy admission, not a deliberately forced OOM.

Enrichment approval remains a client-side choice: the API returns a validated preview and does not persist or commit it. The cloud test verifies the preview, not browser click handling. The workflow does not prove all itineraries are optimal, that external travel information is accurate, or that Render can never fail. It is a reproducible simulation of the configured resource constraints.

## Local verification

Run the lightweight fixture and assertion tests from the repository root:

```bash
python -m unittest discover -s tests -p test_cloud_comprehensive_stress.py -v
```

The live Docker suite runs through the manual workflow. No successful constrained-cloud run is claimed until that workflow reports a pass. Fixed offline test dates are intentional and make repeated execution comparable.
