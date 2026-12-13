"""SmartTourIndia HTTP API foundation; no solver or network calls on startup."""
from fastapi import APIRouter, FastAPI

API_VERSION = 'v1'
app = FastAPI(title='SmartTourIndia API', version='0.1.0',
              description='Personalized, experience-aware tourist itinerary planning.')
router = APIRouter(prefix='/api/v1')

@app.get('/')
def root():
    return {'service': 'SmartTourIndia', 'api_version': API_VERSION, 'docs': '/docs'}

@router.get('/health', tags=['system'])
def health():
    return {'status': 'ok', 'service': 'SmartTourIndia', 'api_version': API_VERSION}

app.include_router(router)

from backend.discovery import router as discovery_router
app.include_router(discovery_router)

from backend.trips import router as trips_router
app.include_router(trips_router)

from backend.itineraries import router as itineraries_router
app.include_router(itineraries_router)

from backend.alternatives import router as alternatives_router
app.include_router(alternatives_router)

from backend.enrichment import router as enrichment_router
import backend.enrichment_apply  # register joint preview route
app.include_router(enrichment_router)

from backend.errors import install
install(app)

# Keep the existing API root intact; serve the UI on its own path.
from pathlib import Path
from fastapi.staticfiles import StaticFiles
app.mount('/app', StaticFiles(directory=Path(__file__).resolve().parent.parent / 'frontend', html=True), name='frontend')

from backend.production import install_production
install_production(app)
