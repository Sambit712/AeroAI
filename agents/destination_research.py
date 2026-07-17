"""
destination_research.py — Destination Research Agent (Phase 4).

Calls Groq (llama-3.3-70b-versatile) with the scraped Wikivoyage data and travel
constraints to produce a ranked list of places, food spots, and crowd-avoidance tips
per city.

Edge cases handled:
  EC-007 — Interest not found in scraped data: LLM supplements from general knowledge.
  EC-008 — Avoidance conflict: prompt instructs prioritisation/omission.
  EC-022 — LLM returns invalid JSON: call_groq handles extraction + retry.
  EC-023 — Schema mismatch: Pydantic validates before returning; falls back to empty model.
  EC-033 — Scraped data empty for a city: prompt accepts missing data and uses knowledge.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from config import settings
from core.llm_clients import call_groq
from core.models import (
    AgentOutputError,
    CityResearch,
    DestinationResearchOutput,
    PlaceItem,
    TravelConstraints,
)

logger = logging.getLogger(__name__)

_PROMPT_PATH = os.path.join(
    os.path.dirname(__file__), "..", "core", "prompts", "destination_research.txt"
)

def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()

_SYSTEM_PROMPT = _load_prompt()


def run_destination_research(
    constraints: TravelConstraints,
    scraped_data: dict[str, Any],
) -> DestinationResearchOutput:
    """
    Runs the Destination Research Agent.

    Args:
        constraints:  TravelConstraints from the Orchestrator.
        scraped_data: Dict of {city: city_data} from WikivoyageScraper.

    Returns:
        DestinationResearchOutput validated by Pydantic.

    On LLM/schema failure, returns an empty DestinationResearchOutput (EC-029 fallback).
    """
    logger.info("Destination Research Agent: starting for cities %s", constraints.cities)

    user_message = json.dumps({
        "constraints": constraints.model_dump(),
        "wikivoyage_data": scraped_data,
    }, ensure_ascii=False)

    try:
        raw = call_groq(
            system_prompt=_SYSTEM_PROMPT,
            user_message=user_message,
            model=settings.GROQ_MODEL_RESEARCH,
            temperature=0.3,
        )
    except Exception as exc:
        logger.error("Destination Research Agent: LLM call failed: %s", exc)
        return _empty_output(constraints.cities)

    # EC-023: Validate via Pydantic
    try:
        output = DestinationResearchOutput(**raw)
        logger.info(
            "Destination Research Agent: returned data for %d cities.",
            len(output.cities),
        )
        return output
    except Exception as exc:
        logger.error(
            "EC-023: Destination Research schema validation failed: %s. Raw: %s",
            exc, str(raw)[:300],
        )
        # Try to salvage individual city objects
        return _parse_best_effort(raw, constraints.cities)


def _empty_output(cities: list[str]) -> DestinationResearchOutput:
    """EC-029: Empty fallback with one CityResearch stub per city."""
    return DestinationResearchOutput(
        cities=[CityResearch(city=c) for c in cities]
    )


def _parse_best_effort(raw: dict, cities: list[str]) -> DestinationResearchOutput:
    """
    EC-023: Attempt to build DestinationResearchOutput city-by-city, skipping invalid entries.
    """
    city_list = raw.get("cities", [])
    parsed = []
    for item in city_list:
        try:
            parsed.append(CityResearch(**item))
        except Exception as exc:
            logger.warning("EC-023: Skipping invalid city research entry: %s", exc)

    # Ensure every requested city has at least an empty stub
    found = {c.city for c in parsed}
    for city in cities:
        if city not in found:
            parsed.append(CityResearch(city=city))

    return DestinationResearchOutput(cities=parsed)
