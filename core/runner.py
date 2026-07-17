"""
runner.py — Async parallel agent runner (Phase 3).

Concurrently runs the three independent sub-agents (Destination Research,
Logistics, Budget) using asyncio.gather() + loop.run_in_executor().

Why parallel?
    The three agents are I/O-bound (each makes one Groq API call) and have
    no data dependencies on each other — only on the shared `constraints` and
    `scraped_data` inputs. Running them in parallel cuts total agent-execution
    latency by ~2/3 compared to sequential execution.

Public functions:
    run_parallel_agents(constraints, scraped_data)
        Awaitable. Returns (DestinationResearchOutput, LogisticsOutput, BudgetOutput).

Edge cases handled here:
  EC-029 — Partial agent failure: uses return_exceptions=True so one agent crashing
            does not cancel the other two. Failing agent returns an empty default model.
  EC-046 — Asyncio loop already running (Jupyter / IPython): detected at call site
            in main.py; runner itself is a plain coroutine and is compatible with both
            asyncio.run() and loop.run_until_complete().
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from core.models import (
    DestinationResearchOutput,
    LogisticsOutput,
    BudgetOutput,
    BudgetBreakdown,
    TravelConstraints,
    CityResearch,
)

logger = logging.getLogger(__name__)


# ── Default (empty) outputs used when an agent fails (EC-029) ─────────────────

def _default_research(cities: list[str]) -> DestinationResearchOutput:
    """EC-029: Empty research output used when Destination Research Agent fails."""
    return DestinationResearchOutput(
        cities=[CityResearch(city=c) for c in cities]
    )


def _default_logistics() -> LogisticsOutput:
    """EC-029: Empty logistics output used when Logistics Agent fails."""
    return LogisticsOutput(accommodation=[], inter_city_transport=[], daily_schedule=[])


def _default_budget(budget_usd: float) -> BudgetOutput:
    """EC-029: Empty budget output used when Budget Agent fails."""
    return BudgetOutput(
        budget_breakdown=BudgetBreakdown(
            accommodation_usd=0.0,
            inter_city_transport_usd=0.0,
            local_transport_usd=0.0,
            food_usd=0.0,
            activities_usd=0.0,
            buffer_usd=0.0,
            total_estimated_usd=0.0,
        ),
        budget_status="WITHIN_BUDGET",
        remaining_usd=budget_usd,
        warnings=["Budget Agent failed to run. Estimates unavailable (EC-029)."],
        alternatives=[],
    )


# ── Parallel runner ────────────────────────────────────────────────────────────

async def run_parallel_agents(
    constraints: TravelConstraints,
    scraped_data: dict[str, Any],
) -> tuple[DestinationResearchOutput, LogisticsOutput, BudgetOutput]:
    """
    Concurrently runs the three independent sub-agents using asyncio + ThreadPoolExecutor.

    Each agent is a synchronous function (it makes blocking Groq API calls) so we
    offload them to threads via loop.run_in_executor(), keeping the asyncio event
    loop unblocked.

    Args:
        constraints:  Parsed TravelConstraints from the Orchestrator.
        scraped_data: Dict of {city_name: city_data_dict} from WikivoyageScraper.

    Returns:
        A 3-tuple: (DestinationResearchOutput, LogisticsOutput, BudgetOutput).
        On partial failure (EC-029), the failing agent's slot is filled with an empty
        default model so the pipeline can continue with degraded output.
    """
    # Import here (not at module level) to avoid circular imports when agents
    # import from core.
    from agents.destination_research import run_destination_research
    from agents.logistics import run_logistics
    from agents.budget import run_budget

    loop = asyncio.get_event_loop()

    # EC-029: return_exceptions=True ensures all three tasks complete even if one raises.
    results = await asyncio.gather(
        loop.run_in_executor(None, run_destination_research, constraints, scraped_data),
        loop.run_in_executor(None, run_logistics, constraints, scraped_data),
        loop.run_in_executor(None, run_budget, constraints, scraped_data),
        return_exceptions=True,
    )

    research_result, logistics_result, budget_result = results

    # ── Handle partial failures (EC-029) ──────────────────────────────────────
    if isinstance(research_result, Exception):
        logger.error(
            "EC-029: Destination Research Agent failed: %s. "
            "Using empty fallback for research output.",
            research_result,
        )
        research_result = _default_research(constraints.cities)

    if isinstance(logistics_result, Exception):
        logger.error(
            "EC-029: Logistics Agent failed: %s. "
            "Using empty fallback for logistics output.",
            logistics_result,
        )
        logistics_result = _default_logistics()

    if isinstance(budget_result, Exception):
        logger.error(
            "EC-029: Budget Agent failed: %s. "
            "Using empty fallback for budget output.",
            budget_result,
        )
        budget_result = _default_budget(constraints.budget_usd)

    return research_result, logistics_result, budget_result
