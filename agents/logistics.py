"""
logistics.py — Logistics Agent (Phase 4).

Calls Groq (mixtral-8x7b-32768) with constraints, Wikivoyage data, and the
Destination Research output to produce accommodation, inter-city transport,
and a day-by-day schedule.

Edge cases handled:
  EC-009 — No transport data in Wikivoyage: LLM estimates from general knowledge.
  EC-011 — Single city trip: inter_city_transport returns [].
  EC-022 — Invalid JSON: call_groq handles extraction + retry.
  EC-023 — Schema mismatch: Pydantic validates; best-effort fallback on failure.
  EC-036 — Night sum mismatch: LogisticsOutput model_validator auto-corrects negatives.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from config import settings
from core.llm_clients import call_groq
from core.models import (
    DestinationResearchOutput,
    DayPlan,
    LogisticsOutput,
    TravelConstraints,
)

logger = logging.getLogger(__name__)

_PROMPT_PATH = os.path.join(
    os.path.dirname(__file__), "..", "core", "prompts", "logistics.txt"
)

def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()

_SYSTEM_PROMPT = _load_prompt()


def run_logistics(
    constraints: TravelConstraints,
    scraped_data: dict[str, Any],
    research: DestinationResearchOutput | None = None,
) -> LogisticsOutput:
    """
    Runs the Logistics Agent.

    Args:
        constraints:  TravelConstraints from the Orchestrator.
        scraped_data: Dict of {city: city_data} from WikivoyageScraper.
        research:     Optional DestinationResearchOutput to include in the user message
                      so the logistics agent knows which sites to schedule.

    Returns:
        LogisticsOutput validated by Pydantic.

    On LLM/schema failure, returns a minimal LogisticsOutput with basic day stubs.
    """
    logger.info("Logistics Agent: starting for %d days, cities=%s",
                constraints.duration_days, constraints.cities)

    payload: dict[str, Any] = {
        "constraints": constraints.model_dump(),
        "wikivoyage_data": {
            city: {
                "get_in": scraped_data.get(city, {}).get("sections", {}).get("get_in", []),
                "get_around": scraped_data.get(city, {}).get("sections", {}).get("get_around", []),
                "sleep": scraped_data.get(city, {}).get("sections", {}).get("sleep", []),
            }
            for city in constraints.cities
        },
    }
    if research:
        payload["research"] = research.model_dump()

    user_message = json.dumps(payload, ensure_ascii=False)

    try:
        raw = call_groq(
            system_prompt=_SYSTEM_PROMPT,
            user_message=user_message,
            model=settings.GROQ_MODEL_LOGISTICS,
            temperature=0.3,
        )
    except Exception as exc:
        logger.error("Logistics Agent: LLM call failed: %s", exc)
        return _empty_logistics(constraints)

    # EC-023: Validate via Pydantic
    try:
        output = LogisticsOutput(**raw)
        logger.info(
            "Logistics Agent: %d accommodation entries, %d transport legs, %d day plans.",
            len(output.accommodation), len(output.inter_city_transport),
            len(output.daily_schedule),
        )
        return output
    except Exception as exc:
        logger.error(
            "EC-023: Logistics schema validation failed: %s. Raw: %s",
            exc, str(raw)[:300],
        )
        return _parse_best_effort(raw, constraints)


def _empty_logistics(constraints: TravelConstraints) -> LogisticsOutput:
    """EC-029: Minimal fallback schedule — one day plan per day, city distributed evenly."""
    n_cities = len(constraints.cities)
    days_per_city = constraints.duration_days // max(n_cities, 1)
    remainder = constraints.duration_days % max(n_cities, 1)

    day_plans = []
    day_num = 1
    for i, city in enumerate(constraints.cities):
        city_days = days_per_city + (1 if i < remainder else 0)
        for _ in range(city_days):
            day_plans.append(DayPlan(
                day=day_num, city=city,
                morning="Explore city centre",
                afternoon="Visit local attractions",
                evening="Dinner at a local restaurant",
                notes="Fallback schedule — Logistics Agent failed (EC-029).",
            ))
            day_num += 1

    return LogisticsOutput(
        accommodation=[],
        inter_city_transport=[],
        daily_schedule=day_plans,
    )


def _parse_best_effort(raw: dict, constraints: TravelConstraints) -> LogisticsOutput:
    """EC-023: Build LogisticsOutput from whatever partial data was returned."""
    from core.models import AccommodationItem, TransportLeg

    accommodation = []
    for item in raw.get("accommodation", []):
        try:
            accommodation.append(AccommodationItem(**item))
        except Exception:
            pass

    transport = []
    for item in raw.get("inter_city_transport", []):
        try:
            transport.append(TransportLeg(**item))
        except Exception:
            pass

    schedule = []
    for item in raw.get("daily_schedule", []):
        try:
            schedule.append(DayPlan(**item))
        except Exception:
            pass

    if not schedule:
        return _empty_logistics(constraints)

    return LogisticsOutput(
        accommodation=accommodation,
        inter_city_transport=transport,
        daily_schedule=schedule,
    )
