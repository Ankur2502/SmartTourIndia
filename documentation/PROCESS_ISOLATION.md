# Production process isolation

Production-only admission control remains single-request. Generation, both alternative routes and enrichment apply execute in a fresh Python subprocess. The existing FastAPI routes and independent validation run unchanged inside that subprocess. Local development is unchanged. The worker is reaped after each request, including timeout and memory rejection.

The parent polls container cgroup memory approximately every 100 ms. At 400 MiB it terminates the worker and returns JSON HTTP 503. A 170-second wall-clock guard also returns 503. These are provisional engineering limits, not a hard memory guarantee: allocations can spike between samples, cgroup counters can be unavailable, and parent and child share the container limit. The worker uses one solver worker. No itinerary is fabricated on failure.

The existing advanced stress workflow should be retained unchanged. A resource rejection may make that workflow red; distinguish a controlled 503 with a healthy container from OOMKilled=true. The next phase must reduce model size and provide a validated fallback so large requests succeed, not merely fail safely. Compare memory.current after idle, memory.peak, final container state and coverage. Do not claim a fix until constrained Docker and live tests pass.
