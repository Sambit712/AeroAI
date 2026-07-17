"""
orchestrator.py — Orchestrator Agent (Phase 4).

Responsibilities:
  1. parse_constraints(user_request) → TravelConstraints
     Calls Groq (llama-3.1-8b-instant) to convert natural language → structured JSON.
  2. synthesize_itinerary(constraints, research, logistics, budget) → str
     Calls Groq to weave all agent outputs into a human-readable itinerary paragraph.

Edge cases handled:
  EC-001 — Empty user request: guarded in main.py before this module is called.
  EC-002 — LLM cannot parse constraints: ConstraintParseError with user-facing message.
  EC-030 — Missing city names: prompts LLM to infer cities from the destination.
  EC-031 — Invalid budget format: prompt instructs currency conversion to USD.
  EC-032 — Ambiguous duration: prompt defaults to 7 days.
"""

from __future__ import annotations

import json
import logging
import os

from config import settings
from core.llm_clients import call_groq
from core.models import (
    ConstraintParseError,
    DestinationResearchOutput,
    LogisticsOutput,
    BudgetOutput,
    TravelConstraints,
)

logger = logging.getLogger(__name__)

# ── Load system prompt ─────────────────────────────────────────────────────────
_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "core", "prompts", "orchestrator.txt")

def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()

_SYSTEM_PROMPT = _load_prompt()


# ── parse_constraints ──────────────────────────────────────────────────────────

def parse_constraints(user_request: str) -> TravelConstraints:
    """
    Converts a natural-language travel request into a validated TravelConstraints object.

    EC-002: Wraps Pydantic/JSON failures in ConstraintParseError with a helpful message.
    EC-030: Prompt instructs LLM to infer cities when not explicitly stated.
    EC-031: Prompt instructs currency conversion to USD.
    EC-032: Prompt defaults to 7 days when duration is missing.
    """
    logger.info("Orchestrator: parsing constraints from user request...")

    try:
        raw = call_groq(
            system_prompt=_SYSTEM_PROMPT,
            user_message=user_request,
            model=settings.GROQ_MODEL_ORCHESTRATOR,
            temperature=0.1,  # Very low temp for structured extraction
        )
    except Exception as exc:
        raise ConstraintParseError(
            f"EC-002: Orchestrator LLM call failed while parsing constraints. "
            f"Details: {exc}"
        ) from exc

    try:
        constraints = TravelConstraints(**raw)
    except Exception as exc:
        raise ConstraintParseError(
            f"EC-002: Could not validate constraints from LLM output. "
            f"Raw output: {raw}. Error: {exc}"
        ) from exc

    logger.info(
        "Constraints parsed: destination=%s, cities=%s, days=%d, budget=$%.0f",
        constraints.destination, constraints.cities,
        constraints.duration_days, constraints.budget_usd,
    )
    return constraints


# ── synthesize_itinerary ───────────────────────────────────────────────────────

_SYNTHESIZE_SYSTEM = """You are a professional travel writer.
Given structured travel data (constraints, research, logistics, budget), 
write a clear, engaging, day-by-day travel itinerary in plain text.

Output ONLY valid JSON:
{"itinerary_text": string}

The itinerary_text must:
- Start with a one-line summary (destination, duration, budget).
- List each day with a heading (e.g. "Day 1 — Tokyo: Temples & Street Food").
- Include morning/afternoon/evening activities with brief crowd tips where relevant.
- End with a budget summary line.
- Be written in second-person ("you will visit...", "your hotel...").
- Never include raw JSON or code blocks inside the itinerary text.
"""


def synthesize_itinerary(
    constraints: TravelConstraints,
    research: DestinationResearchOutput,
    logistics: LogisticsOutput,
    budget: BudgetOutput,
) -> str:
    """
    Synthesizes all agent outputs into a human-readable itinerary string.
    Returns the itinerary_text string (not the full JSON wrapper).
    """
    logger.info("Orchestrator: synthesizing final itinerary...")

    payload = json.dumps({
        "constraints": constraints.model_dump(),
        "research": research.model_dump(),
        "logistics": logistics.model_dump(),
        "budget": budget.model_dump(),
    }, ensure_ascii=False)

    try:
        result = call_groq(
            system_prompt=_SYNTHESIZE_SYSTEM,
            user_message=payload,
            model=settings.GROQ_MODEL_ORCHESTRATOR,
            temperature=0.5,
        )
        return result.get("itinerary_text", "Itinerary synthesis failed.")
    except Exception as exc:
        logger.error("Orchestrator: synthesis LLM call failed: %s", exc)
        # Graceful fallback: build a minimal itinerary from the logistics data
        return _fallback_itinerary(constraints, logistics, budget)


def _fallback_itinerary(
    constraints: TravelConstraints,
    logistics: LogisticsOutput,
    budget: BudgetOutput,
) -> str:
    """
    EC-029 fallback: constructs a minimal plain-text itinerary from structured data
    if the synthesis LLM call fails.
    """
    lines = [
        f"AI Travel Planner — {constraints.destination} | "
        f"{constraints.duration_days} days | "
        f"Budget: ${constraints.budget_usd:.0f}",
        "",
    ]
    for day in logistics.daily_schedule:
        lines.append(f"Day {day.day} — {day.city}")
        lines.append(f"  Morning:   {day.morning}")
        lines.append(f"  Afternoon: {day.afternoon}")
        lines.append(f"  Evening:   {day.evening}")
        if day.notes:
            lines.append(f"  Note: {day.notes}")
        lines.append("")

    bd = budget.budget_breakdown
    lines.append(
        f"Budget: ${bd.total_estimated_usd:.0f} estimated / "
        f"${constraints.budget_usd:.0f} budget — "
        f"{budget.budget_status}"
    )
    return "\n".join(lines)
