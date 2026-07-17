"""
budget.py — Budget Agent (Phase 4).

Calls Groq (llama-3.3-70b-versatile) with constraints, Wikivoyage budget data,
and the Logistics output to produce a categorized budget breakdown.

The BudgetBreakdown model_validator (EC-039) recomputes the total from the
category sum, overriding whatever the LLM calculated.

Edge cases handled:
  EC-004 — No budget provided: TravelConstraints defaults to $5,000.
  EC-005 — Non-USD budget: Orchestrator converts to USD before this agent runs.
  EC-038 — Over-budget plan: warns and provides actionable alternatives.
  EC-039 — Float precision: BudgetBreakdown.recompute_total() validator corrects total.
  EC-040 — Missing cost data: LLM estimates from general knowledge.
  EC-022 — Invalid JSON: call_groq handles extraction + retry.
  EC-023 — Schema mismatch: Pydantic validates; safe fallback returned.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from config import settings
from core.llm_clients import call_groq
from core.models import (
    BudgetBreakdown,
    BudgetOutput,
    LogisticsOutput,
    TravelConstraints,
)

logger = logging.getLogger(__name__)

_PROMPT_PATH = os.path.join(
    os.path.dirname(__file__), "..", "core", "prompts", "budget.txt"
)

def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()

_SYSTEM_PROMPT = _load_prompt()


def run_budget(
    constraints: TravelConstraints,
    scraped_data: dict[str, Any],
    logistics: LogisticsOutput | None = None,
) -> BudgetOutput:
    """
    Runs the Budget Agent.

    Args:
        constraints:  TravelConstraints from the Orchestrator.
        scraped_data: Dict of {city: city_data} from WikivoyageScraper.
        logistics:    Optional LogisticsOutput to source accommodation/transport costs from.

    Returns:
        BudgetOutput validated by Pydantic (total_estimated_usd is recomputed).

    On LLM/schema failure, returns a conservative estimate fallback.
    """
    logger.info(
        "Budget Agent: starting. Budget=$%.0f, %d days, cities=%s",
        constraints.budget_usd, constraints.duration_days, constraints.cities,
    )

    payload: dict[str, Any] = {
        "constraints": constraints.model_dump(),
        "wikivoyage_budget_data": {
            city: scraped_data.get(city, {}).get("sections", {}).get("budget", [])
            for city in constraints.cities
        },
    }
    if logistics:
        payload["logistics_costs"] = {
            "accommodation": [a.model_dump() for a in logistics.accommodation],
            "inter_city_transport": [t.model_dump() for t in logistics.inter_city_transport],
        }

    user_message = json.dumps(payload, ensure_ascii=False)

    try:
        raw = call_groq(
            system_prompt=_SYSTEM_PROMPT,
            user_message=user_message,
            model=settings.GROQ_MODEL_BUDGET,
            temperature=0.2,  # Very low for arithmetic accuracy
        )
    except Exception as exc:
        logger.error("Budget Agent: LLM call failed: %s", exc)
        return _conservative_fallback(constraints)

    # EC-023: Validate via Pydantic (EC-039 recompute fires inside BudgetBreakdown)
    try:
        output = BudgetOutput(**raw)
        logger.info(
            "Budget Agent: total=$%.0f, status=%s",
            output.budget_breakdown.total_estimated_usd, output.budget_status,
        )
        return output
    except Exception as exc:
        logger.error(
            "EC-023: Budget schema validation failed: %s. Raw: %s",
            exc, str(raw)[:300],
        )
        return _conservative_fallback(constraints)


def _conservative_fallback(constraints: TravelConstraints) -> BudgetOutput:
    """
    EC-029/040: Conservative fallback budget using simple per-day estimates.
    Estimates: $100/night accommodation, $15/day local transport,
               $35/day food, $20/day activities, 12% buffer.
    """
    days = constraints.duration_days
    cities = len(constraints.cities)

    acc = round(100.0 * (days - 1), 2)
    transport = round(50.0 * max(cities - 1, 0), 2)  # $50 per inter-city leg
    local = round(15.0 * days, 2)
    food = round(35.0 * days, 2)
    activities = round(20.0 * days, 2)
    subtotal = acc + transport + local + food + activities
    buffer = round(subtotal * 0.12, 2)
    total = round(subtotal + buffer, 2)

    breakdown = BudgetBreakdown(
        accommodation_usd=acc,
        inter_city_transport_usd=transport,
        local_transport_usd=local,
        food_usd=food,
        activities_usd=activities,
        buffer_usd=buffer,
        total_estimated_usd=total,  # will be recomputed by model_validator anyway
    )

    over = total > constraints.budget_usd
    warnings = ["Budget Agent failed — using conservative estimates (EC-029)."]
    if over:
        warnings.append(f"Estimated total ${total:.0f} exceeds budget ${constraints.budget_usd:.0f}.")

    return BudgetOutput(
        budget_breakdown=breakdown,
        budget_status="OVER_BUDGET" if over else "WITHIN_BUDGET",
        remaining_usd=round(constraints.budget_usd - total, 2),
        warnings=warnings,
        alternatives=["Consider budget hostels to reduce accommodation costs."] if over else [],
    )
