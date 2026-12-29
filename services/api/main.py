"""Nexova backend API.

Run locally:
    uv run uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from database import suppliers_table
import errors
from routes import auth, incident_manager, incidents, profiles, suppliers, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings()  # fail fast with a clear message if JWT_SECRET_KEY is missing
    # The directory must never start empty in a demo: seed on first start.
    if os.getenv("SEED_ON_STARTUP", "true").lower() == "true" and len(suppliers_table()) == 0:
        from seed import seed

        seed()
    yield


app = FastAPI(
    title="Nexova API",
    version="0.1.0",
    description="Backend services for the Nexova backoffice.",
    lifespan=lifespan,
)

allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001,http://localhost:3002").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(profiles.router)
app.include_router(incidents.router)
app.include_router(incident_manager.router)
errors.install(app)
app.include_router(suppliers.router)


@app.get("/api/v1/system/health", tags=["system"])
@app.get("/api/health", tags=["system"], include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}
