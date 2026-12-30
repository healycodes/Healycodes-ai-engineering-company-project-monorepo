"""Nexova backend API.

Run locally:
    uv run uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from config import get_settings
from database import create_tables, inventory_configured, suppliers_table
import errors
from reporting.router import router as reporting_router
from routers import agent, inventory, knowledge, rfp, tasks, telemetry
from agent.runs import get_agent
from rfp.stream import Listener
from routes import auth, incident_manager, incidents, profiles, suppliers, users
from telemetry import events as telemetry_events

log = logging.getLogger("nexova.api")


def start_inventory(with_seed: bool) -> None:
    """Prepare the Supabase tables. The rest of the API still works if Supabase is down."""
    if not inventory_configured():
        log.warning("DATABASE_URL is not set: /inventory and /telemetry answer 503.")
        return
    try:
        create_tables()
        if with_seed:
            from inventory.seed import seed_if_empty

            seed_if_empty()
    except OperationalError:
        # The error text can include the database address, so it is not logged.
        log.error("Could not connect to the inventory database. Check DATABASE_URL.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()  # fail fast with a clear message if JWT_SECRET_KEY is missing
    # The directory must never start empty in a demo: seed on first start.
    with_seed = os.getenv("SEED_ON_STARTUP", "true").lower() == "true"
    if with_seed and len(suppliers_table()) == 0:
        from seed import seed

        seed()
    start_inventory(with_seed)
    get_agent()  # builds and checks the graph: a mistake in it stops the API here, not in front of a person
    app.state.rfp_listener = Listener()
    yield
    await app.state.rfp_listener.close()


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
    # navigator.sendBeacon always sends in "credentials" mode. Login uses a header, never cookies.
    allow_credentials=True,
    expose_headers=["Content-Disposition"],
)

app.middleware("http")(telemetry_events.watch_requests)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(profiles.router)
app.include_router(incidents.router)
app.include_router(incident_manager.router)
errors.install(app)
app.include_router(suppliers.router)
app.include_router(inventory.router)
app.include_router(telemetry.router)
app.include_router(reporting_router)
app.include_router(tasks.router)
app.include_router(knowledge.router)
app.include_router(agent.router)
app.include_router(rfp.router)


@app.get("/api/v1/system/health", tags=["system"])
@app.get("/api/health", tags=["system"], include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}
