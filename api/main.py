"""
api/main.py — FastAPI backend wrapper for the AI Travel Planner pipeline (Phase 7).

Exposes a single POST /plan endpoint that calls the existing run_pipeline()
function and returns structured JSON to the frontend.

Run locally:
    uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

CORS is open for local development. Restrict allow_origins in production.
"""

from __future__ import annotations

import sys
import os

# Add project root to path so imports like `from main import run_pipeline` work
# regardless of where uvicorn is launched from.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from main import run_pipeline

# ── App ────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AeroAI Travel Planner API",
    description="Multi-agent AI travel planning powered by Groq and Gemini.",
    version="1.0.0",
)

# ── CORS ───────────────────────────────────────────────────────────────────────
# Allow all origins for local development.
# In production, restrict this to your Vercel domain.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Schemas ────────────────────────────────────────────────────────────────────

class PlanRequest(BaseModel):
    request: str

class PlanResponse(BaseModel):
    itinerary: str
    budget_total: float
    budget_limit: float
    budget_status: str
    budget_breakdown: dict
    review_status: str
    review_feedback: str

# ── Static Frontend ───────────────────────────────────────────────────────────
# Determine the frontend directory relative to this file's location.
_FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

# Mount the frontend folder so assets (CSS, JS) are reachable at /static/*
app.mount("/static", StaticFiles(directory=_FRONTEND_DIR), name="static")

# ── Routes ─────────────────────────────────────────────────────────────────────

@app.get("/")
def serve_frontend():
    """Serve the AeroAI frontend HTML."""
    return FileResponse(os.path.join(_FRONTEND_DIR, "index.html"))


@app.post("/plan", response_model=PlanResponse)
def plan_trip(body: PlanRequest):
    """
    Run the full multi-agent travel planning pipeline.

    Request body:
        { "request": "Plan me a 5-day trip to Dubai for $3000..." }

    Returns structured itinerary, budget breakdown, and review output.
    """
    if not body.request or not body.request.strip():
        raise HTTPException(status_code=422, detail="Trip request cannot be empty.")

    try:
        result = run_pipeline(body.request.strip())
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Pipeline error: {str(exc)}"
        )

    # Extract budget breakdown safely
    bd = result.budget.budget_breakdown
    breakdown = {
        "accommodation_usd": bd.accommodation_usd,
        "inter_city_transport_usd": bd.inter_city_transport_usd,
        "local_transport_usd": getattr(bd, "local_transport_usd", 0),
        "food_usd": bd.food_usd,
        "activities_usd": bd.activities_usd,
        "buffer_usd": bd.buffer_usd,
        "total_estimated_usd": bd.total_estimated_usd,
    }

    return PlanResponse(
        itinerary=result.itinerary_text,
        budget_total=bd.total_estimated_usd,
        budget_limit=result.constraints.budget_usd,
        budget_status=result.budget.budget_status,
        budget_breakdown=breakdown,
        review_status=result.review.validation_status,
        review_feedback=result.review.feedback or "",
    )
