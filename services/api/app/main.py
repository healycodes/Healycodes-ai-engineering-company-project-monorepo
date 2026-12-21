"""Nexova backend API.

Run locally:
    uv run uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import incidents

app = FastAPI(
    title="Nexova API",
    version="0.1.0",
    description="Backend services for the Nexova backoffice.",
)

allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(incidents.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
