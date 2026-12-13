# Cloud continuous integration

The workflow runs on GitHub-hosted Ubuntu for pushes and pull requests targeting main, or manual dispatch. It installs the full test requirements, checks required libraries, runs pytest, builds the existing Dockerfile, and checks health, frontend and city discovery using a container with PORT=10000. Logs are printed and the container removed even on failure. No registry or deployment credentials are needed.

The job has a 20-minute timeout and cancels superseded runs on the same ref. Use standard hosted Linux runners within the account's included Actions allowance; check billing usage and disable paid overages before running. No paid runner is requested. The workflow does not deploy to Render. Configure deployment after the first successful run, and use Render's after-CI-checks option if available.

Open Actions in the repository to inspect each step. A smoke test is not a full itinerary or load test. The local baseline is 358 passing tests; Linux results may differ. No application source or datasets are changed by this patch.
