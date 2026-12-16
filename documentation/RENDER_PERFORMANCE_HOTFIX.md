# Phase 15.2.7.1 — Render performance hotfix

## Observed failure

The live acceptance suite received a successful HTTP response with an undetermined seven-day plan (solver UNKNOWN, no validated coverage). A subsequent Render log showed the isolation memory guard reaching 400.3 MiB and returning HTTP 503 after 63.63 seconds, while health checks continued to succeed.

The exact reason the heuristic did not produce a usable candidate in the failing live request was not logged by the old implementation. Slow heuristic computation is a credible contributing factor, not a confirmed explanation of every failure. Profiling the same fixture locally identified repeated trip-invariant validation calculations as a substantial avoidable cost.

## Changes

- The independent validator builds its per-day windows, endpoints, permissible rest identifiers and required meal mappings once per validation call. It uses the same rules and performs no cross-request caching. Previously these constants were recomputed for every visit. The comfort heuristic also reuses an already-computed validation result during rest repair rather than validating the identical trial twice.
- The resource-intensive classification retains the five-to-seven-day, twelve-or-more-activities, comfort-enabled threshold. The initial heuristic worker for these requests receives up to 60 seconds rather than 25 seconds within the existing overall deadline. If a large heuristic request returns a resource-related 503, the API does not escalate immediately to the heavier global model; it returns the structured error. A validated full plan still bypasses CP-SAT as before; a validated partial plan is still eligible for the previous solver/fallback logic. Non-large requests retain the 25-second heuristic budget.
- Isolation logs now name the worker mode, outcome, elapsed time and sampled memory. They distinguish deadline and memory rejection from HTTP/solver outcomes.
- The 400 MiB safety threshold, 512 MiB target container, overall 170-second deadline, mandatory visits, meal/rest/workload checks, public API contract and frontend are unchanged. No invalid or unproven itinerary is labelled complete or optimal.

## Local verification

Measured the deterministic seven-day, fifteen-sight comfort heuristic three times before and after the hotfix on the same local environment:

| Metric | Before | After |
|---|---:|---:|
| Mean heuristic runtime (seconds) | 4.053 | 1.039 |
| Valid schedule | yes | yes |
| Scheduled rows (including meals and rests) | 39 | 39 |

All six schedule payload hashes were identical. These are local heuristic measurements, not Render latency measurements. In a separate differential test, 350 validator reports across 14 fixtures (including deliberately invalid schedules) matched before and after exactly. Focused regression: 74 passed, 5 skipped, 17 subtests passed. The full solver suite and resource-constrained cloud tests must still run in GitHub Actions. A local actual isolated child process also returned a complete validated 15/15 itinerary; memory sampling alone was mocked because the local environment is not the target Docker cgroup.

## Deploy and verify

1. Extract all files to the repository root, preserving paths. Commit and push to main. Wait for the usual CI and Render deployment to finish successfully. If automatic deployment is disabled, deploy this latest commit manually.
2. Run the separate, manually triggered **SmartTourIndia Low CPU Regression** workflow. It executes the exact seven-day comfort fixture twice in a Docker container limited to 0.1 CPU, 512 MiB and no additional swap. This is a deliberately more restrictive synthetic CPU quota than the earlier 0.5-CPU test, not a claim about the exact Render free-tier CPU allocation. It verifies full selected coverage, independent validation, adaptive heuristic routing, strict resource configuration and zero OOM/restarts.
3. Read the job summary and retain the low-CPU evidence artifact. Then run **SmartTourIndia Live Acceptance** again against the live deployment. Review the reported coverage and runtime plus Render logs for the worker's mode/outcome. Do not run the two manual suites at the same time as a live demo.

Both manual workflows use the available GitHub Actions allowance. They do not keep the live service awake or add paid resources. The hotfix is not marked live-validated until the live acceptance scenario actually passes.
