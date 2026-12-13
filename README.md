# SmartTourIndia
A Personalized, Experience-Aware and Context-Aware Tourist Itinerary Optimization System.

A research prototype supporting Varanasi, Jaipur, Agra and Ayodhya. It combines sightseeing, culinary experiences and cultural events with personalized scheduling using Greedy and OR-Tools CP-SAT optimization.

## Local setup
Use Python 3.13 in a virtual environment. From the repository root:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Open http://127.0.0.1:8000/app/ . API documentation: `/docs`; health: `/api/v1/health`.

## Architecture
- `frontend`: HTML, CSS, JavaScript and Leaflet.
- `backend`: FastAPI discovery, generation, alternatives and enrichment endpoints.
- `core`: trip models, temporal constraints and independent validator.
- `algorithms`: greedy and CP-SAT scheduling, refinement and recommendations.
- `services`: routing, weather and culinary support.
- `data`: JSON city catalogues.
- `experiments`: benchmark runners and saved results.

## Production preparation
Set `SMARTTOUR_PRODUCTION=1` to redirect the root URL to the application and reject overlapping itinerary POST requests with HTTP 503. Use a single Uvicorn worker. This is process-local admission control, not distributed rate limiting or a hard execution timeout. Docker and Render configuration are subsequent steps. Do not commit secrets, virtual environments, caches or archives. Inspect `git status` before pushing; ignore rules do not untrack previously committed files.

## Reproduce experiments
Run from the repository root. Back up saved results before rerunning, as output files may be overwritten.

```powershell
.\venv\Scripts\python.exe -m experiments.benchmark --repeats 3 --time-limit 10
.\venv\Scripts\python.exe -m experiments.ablation --repeats 3 --time-limit 10
.\venv\Scripts\python.exe -m experiments.stress --repeats 3
.\venv\Scripts\python.exe -m experiments.cross_city --repeats 3 --time-limit 10
.\venv\Scripts\python.exe -m experiments.cross_city_analysis
```

## Limitations
Prototype opening hours, event schedules, costs and food locations require verification. The itinerary API uses offline routing estimates; map lines are not navigation directions. Offline experiments do not establish live weather benefits. Feasible solutions are not necessarily optimal. No real-user satisfaction study has been conducted. Public hosting capacity has not yet been tested.
