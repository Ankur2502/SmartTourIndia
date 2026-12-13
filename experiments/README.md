# Phase 13.1 — Offline paired benchmark

Run from project root with the project Python:

    .\venv\Scripts\python.exe -m experiments.benchmark --repeats 3 --time-limit 10

Quick smoke test: add `--methods greedy --repeats 1` and a separate `--output experiments/smoke`.

Six fixed historical/synthetic trip configurations, four methods, identical catalogue, offline travel matrix and hard constraints per scenario. CP route optimizes weighted coverage then travel; CP experience adds preferred timing; CP context adds waiting, weather penalty and workload spread objectives. Offline weather is neutral, so this experiment cannot establish weather-aware benefits. The solver uses four workers; repeated runs may differ. The time limit is a solver budget, not a strict wall-clock cap. Greedy is not artificially delayed. Runtime includes generation and its internal validation but excludes shared data preparation and benchmark revalidation.

`runs.csv` records one row per run, including failures. Coverage counts selected experiences only, not generic meals/rests. Waiting is between consecutive visits minus travel; excludes day endpoints. Preference is the mean overlap score among scheduled experiences (neutral score for activities without preferred windows). Travel distance is an offline estimate including day endpoints. Invalid or unknown results have blank quality metrics; do not interpret these as zero. Violation count is the independent validator's error count on returned visits, not a proof of infeasibility. Compare validity rates as well as paired quality metrics, and report coverage alongside travel/preference. `metadata.json` records inputs and environment. Existing output files are overwritten; use a distinct output directory to preserve earlier runs.
