"""
review.py — Review Agent (Phase 4).

Calls Google Gemini (gemini-2.5-flash) to independently validate the synthesized
itinerary against 6 quality criteria (duration, city coverage, budget, interests,
crowd avoidance, travel realism).

Gemini does NOT support JSON response mode natively, so we use regex extraction
to pull the JSON object from its markdown-formatted text response (EC-026).

Edge cases handled:
  EC-025 — Gemini API failure: call_gemini() retries + returns APPROVED fallback.
  EC-026 — JSON wrapped in markdown code block: _extract_json() strips fences.
  EC-027 — Review prompt too long: we summarize the itinerary instead of passing raw JSON.
  EC-023 — Schema mismatch: Pydantic validates; PENDING fallback on failure.
  EC-043 — Review always NEEDS_REVISION: max retries enforced in main.py, not here.
  EC-044 — Review criteria impossible to satisfy: warnings added to review.feedback.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from core.llm_clients import call_gemini
from core.models import FinalItinerary, ReviewOutput

logger = logging.getLogger(__name__)

_PROMPT_PATH = os.path.join(
    os.path.dirname(__file__), "..", "core", "prompts", "review.txt"
)

def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()

_SYSTEM_PROMPT = _load_prompt()


def run_review(itinerary: FinalItinerary) -> ReviewOutput:
    """
    Runs the Review Agent against the fully synthesized itinerary.

    Args:
        itinerary: FinalItinerary (constraints + research + logistics + budget + itinerary_text).

    Returns:
        ReviewOutput with validation_status, checks, feedback, revisions_required.
        On Gemini failure (EC-025), call_gemini() returns a fallback APPROVED response.
        On schema failure (EC-023), returns a PENDING ReviewOutput with a warning.
    """
    logger.info("Review Agent: validating itinerary...")

    prompt = _build_review_prompt(itinerary)

    raw_text = call_gemini(prompt)

    # EC-026: extract JSON from Gemini's markdown-wrapped response
    raw_dict = _extract_json(raw_text)

    if raw_dict is None:
        logger.error(
            "EC-026: Could not extract JSON from Gemini review response. "
            "Returning PENDING fallback. Raw (first 300): %s", raw_text[:300],
        )
        return ReviewOutput(
            validation_status="PENDING",
            checks={},
            feedback=(
                "Review Agent could not parse Gemini response (EC-026). "
                "Itinerary returned without final validation."
            ),
            revisions_required=[],
        )

    # EC-023: Pydantic validation
    try:
        review = ReviewOutput(**raw_dict)
        logger.info(
            "Review Agent: status=%s, checks=%s",
            review.validation_status, review.checks,
        )
        return review
    except Exception as exc:
        logger.error(
            "EC-023: Review schema validation failed: %s. Raw dict: %s",
            exc, str(raw_dict)[:300],
        )
        return ReviewOutput(
            validation_status="PENDING",
            checks=raw_dict.get("checks", {}),
            feedback=raw_dict.get("feedback", f"Schema validation failed: {exc}"),
            revisions_required=raw_dict.get("revisions_required", []),
        )


# ── Helpers ────────────────────────────────────────────────────────────────────

def _build_review_prompt(itinerary: FinalItinerary) -> str:
    """
    Builds the full review prompt.

    EC-027: To avoid context overflow on Gemini's free tier, we pass a summarized
    payload rather than the full raw JSON of every agent output.
    """
    constraints = itinerary.constraints
    budget = itinerary.budget.budget_breakdown

    # Summarized day schedule (shorter than full logistics JSON)
    schedule_lines = []
    for day in itinerary.logistics.daily_schedule:
        schedule_lines.append(
            f"Day {day.day} ({day.city}): {day.morning} / {day.afternoon} / {day.evening}"
        )
    schedule_text = "\n".join(schedule_lines) if schedule_lines else "No schedule generated."

    # Research summary
    research_lines = []
    for city_data in itinerary.research.cities:
        items = [item.name for item in city_data.must_see[:3]]
        research_lines.append(f"{city_data.city}: must-see={items}, tips={city_data.crowd_avoidance_tips[:2]}")
    research_text = "\n".join(research_lines) if research_lines else "No research data."

    payload_text = f"""
CONSTRAINTS:
- Destination: {constraints.destination}
- Cities: {', '.join(constraints.cities)}
- Duration: {constraints.duration_days} days
- Budget (USD): ${constraints.budget_usd:.0f}
- Interests: {', '.join(constraints.interests)}
- Avoidances: {', '.join(constraints.avoidances)}

DAILY SCHEDULE:
{schedule_text}

RESEARCH SUMMARY:
{research_text}

BUDGET SUMMARY:
- Total estimated: ${budget.total_estimated_usd:.0f}
- Status: {itinerary.budget.budget_status}
- Remaining: ${itinerary.budget.remaining_usd:.0f}

ITINERARY TEXT:
{itinerary.itinerary_text}
""".strip()

    return f"{_SYSTEM_PROMPT}\n\n---\n\nValidate the following travel plan:\n\n{payload_text}"


def _extract_json(text: str) -> dict | None:
    """
    EC-026: Extracts a JSON object from Gemini's text response.

    Handles three common patterns:
      1. ```json ... ```  — markdown code fence with language tag
      2. ``` ... ```      — plain code fence
      3. Raw { ... }      — direct JSON in the text (no fence)
    """
    if not text:
        return None

    # Pattern 1 & 2: code fence
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1))
        except json.JSONDecodeError:
            pass

    # Pattern 3: raw JSON object anywhere in the text
    json_match = re.search(r"\{.*\}", text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    return None
