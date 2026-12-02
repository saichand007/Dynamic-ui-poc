"""
FastAPI app.  Run:  uvicorn app.main:app --reload --port 8000
API docs:          http://localhost:8000/docs
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db import Base, SessionLocal, engine
from .routes import ai, catalog, items, workflow_types
from .seed import seed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Creates tables on first start. In production use Alembic migrations instead.
    Base.metadata.create_all(engine)
    if os.getenv("SEED", "1") == "1":
        with SessionLocal() as db:
            seed(db)
    yield


app = FastAPI(title="Dynamic workflow UI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
for r in (catalog.router, workflow_types.router, items.router, ai.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True}
