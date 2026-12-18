"""FastAPI entrypoint serving the AccessUA Nigeria REST API and frontend SPA."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import APP_NAME, APP_VERSION, FRONTEND_DIR, cors_origins
from backend.database import init_db
from backend.routers import analytics, audits, notes
from backend.services import analytics_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=APP_NAME,
    description=(
        "Inclusive Tech & Universal Access Analytics API for secondary microdata "
        "(DHS / WB DDH / NBS NLSS) using Washington Group disability identifiers, "
        "plus Nsukka/Enugu facility readiness auditing."
    ),
    version=APP_VERSION,
    lifespan=lifespan,
)

_origins = cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    # Browsers reject credentials with a wildcard origin, so only allow them
    # when explicit origins are configured.
    allow_credentials="*" not in _origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["meta"])
def health_check():
    status = analytics_service.get_data_status()
    return {
        "status": "ok",
        "service": APP_NAME,
        "version": APP_VERSION,
        "data_mode": status["mode"],
        "microdata_records": status["record_count"],
    }


app.include_router(analytics.router)
app.include_router(notes.router)
app.include_router(audits.router)

# The SPA is mounted last so it never shadows /api or /docs.
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
