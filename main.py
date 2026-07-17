"""
main.py — End-to-End Pipeline for the AI Travel Planner (Phase 5).

Provides `run_pipeline(user_request)`, which:
  1. Parses constraints (Orchestrator)
  2. Scrapes Wikivoyage
  3. Runs Research, Logistics, Budget in parallel
  4. Synthesizes an initial itinerary (Orchestrator)
  5. Runs the Review loop (Gemini) up to MAX_REVIEW_RETRIES.
     - If APPROVED, returns the final itinerary.
     - If NEEDS_REVISION, re-synthesizes the itinerary with the feedback and retries.

Edge cases handled:
  EC-001 — Empty request check.
  EC-046/EC-047 — Asyncio loop collision check (runs nested if in Jupyter/IPython).
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys

# Configure logging early (EC-035)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

from rich.console import Console
from rich.panel import Panel

from config import settings
from agents.orchestrator import parse_constraints, synthesize_itinerary
from agents.review import run_review
from core.llm_clients import call_groq
from core.models import FinalItinerary, ReviewOutput
from core.runner import run_parallel_agents
from tools.wikivoyage_scraper import WikivoyageScraper

console = Console()


def re_synthesize(itinerary: FinalItinerary, revision_notes: list[str]) -> str:
    """
    Called when Review Agent returns NEEDS_REVISION.
    Asks the Orchestrator LLM to rewrite the itinerary incorporating the notes.
    """
    prompt = (
        "Revise the following itinerary based on these notes from the Review Agent:\n"
        + "\n".join(f"- {note}" for note in revision_notes)
        + "\n\nCurrent itinerary:\n"
        + itinerary.itinerary_text
    )
    try:
        result = call_groq(
            system_prompt="You are a travel itinerary editor. Output JSON: {\"itinerary_text\": \"...\"}",
            user_message=prompt,
            model=settings.GROQ_MODEL_ORCHESTRATOR,
            temperature=0.3,
        )
        return result.get("itinerary_text", itinerary.itinerary_text)
    except Exception as exc:
        logger.error("Orchestrator: re-synthesis LLM call failed: %s", exc)
        # On failure, return the unrevised text to avoid crashing the pipeline
        return itinerary.itinerary_text


def _get_async_loop():
    """
    EC-046 / EC-047: Safely gets or runs an asyncio loop.
    If the current loop is already running (e.g. inside Jupyter/IPython),
    we use nest_asyncio to allow asyncio.run(). Otherwise, we just use asyncio.run().
    """
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            import nest_asyncio
            nest_asyncio.apply()
            return loop
    except RuntimeError:
        pass
    return None


def run_pipeline(user_request: str) -> FinalItinerary:
    """
    The main execution flow.
    """
    if not user_request or len(user_request.strip()) < 5:
        # EC-001: Too short/empty
        raise ValueError("User request must be at least 5 characters.")

    console.print(Panel(f"[cyan]Request:[/] {user_request}", title="AI Travel Planner"))

    # Step 1: Parse constraints
    with console.status("[bold blue]Parsing constraints..."):
        constraints = parse_constraints(user_request)
    console.print(f"[green][OK][/] Going to {constraints.cities} for {constraints.duration_days} days. Budget: ${constraints.budget_usd:.0f}")

    # Step 2: Scrape Wikivoyage
    with console.status("[bold blue]Scraping Wikivoyage..."):
        scraper = WikivoyageScraper(
            cache_dir=settings.WIKIVOYAGE_CACHE_DIR,
            cache_ttl_hours=settings.WIKIVOYAGE_CACHE_TTL_HOURS,
        )
        scraped = scraper.scrape_cities(constraints.cities)
    console.print("[green][OK][/] Data scraped (and cached).")

    # Step 3: Parallel agents
    with console.status("[bold blue]Running Research, Logistics, and Budget agents in parallel..."):
        # EC-046/EC-047 handler for async execution
        if _get_async_loop():
            # We are in an already-running loop (e.g. Jupyter notebook)
            import nest_asyncio
            nest_asyncio.apply()
            research, logistics, budget = asyncio.run(run_parallel_agents(constraints, scraped))
        else:
            research, logistics, budget = asyncio.run(run_parallel_agents(constraints, scraped))
    console.print("[green][OK][/] Agent outputs generated.")

    # Step 4: Synthesize initial itinerary
    with console.status("[bold blue]Synthesizing itinerary..."):
        itinerary_text = synthesize_itinerary(constraints, research, logistics, budget)
        itinerary = FinalItinerary(
            constraints=constraints,
            research=research,
            logistics=logistics,
            budget=budget,
            review=ReviewOutput(validation_status="PENDING", checks={}, feedback="", revisions_required=[]),
            itinerary_text=itinerary_text,
        )
    console.print("[green][OK][/] Initial draft created.")

    # Step 5: Review loop
    console.print("\n[bold]Starting Review Process (Gemini)...[/]")
    for attempt in range(settings.MAX_REVIEW_RETRIES + 1):
        with console.status(f"[bold yellow]Review attempt {attempt + 1}..."):
            review = run_review(itinerary)
            itinerary.review = review

        if review.validation_status == "APPROVED":
            console.print("[bold green][OK] APPROVED![/]")
            break

        if attempt < settings.MAX_REVIEW_RETRIES:
            console.print(f"[bold red][ERR] NEEDS_REVISION:[/] {', '.join(review.revisions_required)}")
            with console.status("[bold blue]Re-synthesizing itinerary based on feedback..."):
                itinerary.itinerary_text = re_synthesize(itinerary, review.revisions_required)
        else:
            console.print("[bold yellow]⚠ Max retries reached. Returning best-effort plan.[/]")

    return itinerary


if __name__ == "__main__":
    req = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else (
        "Plan a 5-day trip to Japan. Tokyo + Kyoto. $3,000 budget. Love food and temples, hate crowds."
    )
    
    try:
        result = run_pipeline(req)
        console.print(Panel(result.itinerary_text, title="[bold green]Final Itinerary[/]"))
        
        b = result.budget.budget_breakdown
        console.print(f"\n[bold]Budget Estimate:[/] ${b.total_estimated_usd:.0f} / ${result.constraints.budget_usd:.0f}")
        console.print(f"[bold]Budget Status:[/] {result.budget.budget_status}")
        console.print(f"[bold]Review Status:[/] {result.review.validation_status}")
        
    except Exception as e:
        console.print(f"[bold red]Pipeline failed:[/] {e}")
