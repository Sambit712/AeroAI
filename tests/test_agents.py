"""
test_agents.py — Unit + integration tests for all 5 agents (Phase 4).

Tests use mocking for all LLM calls so no API quota is consumed.
Each test verifies:
  - The correct LLM function is called (call_groq / call_gemini)
  - The output is a validated Pydantic model of the expected type
  - Fallback behaviour works when the LLM returns bad/empty JSON

Run with:  python -m pytest tests/test_agents.py -v
"""

from __future__ import annotations

import json
from unittest import mock

import pytest

from core.models import (
    TravelConstraints,
    DestinationResearchOutput,
    LogisticsOutput,
    BudgetOutput,
    ReviewOutput,
    FinalItinerary,
    BudgetBreakdown,
    CityResearch,
    DayPlan,
)


# ── Shared fixtures ────────────────────────────────────────────────────────────

@pytest.fixture
def sample_constraints():
    return TravelConstraints(
        destination="Japan",
        cities=["Tokyo", "Kyoto"],
        duration_days=5,
        budget_usd=3000.0,
        interests=["temples", "street food"],
        avoidances=["crowds"],
    )


@pytest.fixture
def sample_scraped():
    """Minimal scraped data dict — realistic structure, no network required."""
    return {
        "Tokyo": {
            "city": "Tokyo",
            "sections": {
                "see": [{"name": "Senso-ji", "description": "Old temple, visit before 9am", "crowd_hint": True}],
                "eat": [{"name": "Tsukiji Market", "description": "Fresh sushi", "crowd_hint": False}],
                "sleep": [{"name": "Shinjuku hotels", "description": "$120-180/night", "crowd_hint": False}],
                "get_in": [{"name": "Narita Airport", "description": "70km east", "crowd_hint": False}],
                "get_around": [{"name": "Suica IC card", "description": "Tap-to-ride", "crowd_hint": False}],
                "districts": [{"name": "Shinjuku", "description": "Shopping hub", "crowd_hint": False}],
                "budget": [{"name": "Meal", "description": "$8-30", "crowd_hint": False}],
                "drink": [],
            },
        },
        "Kyoto": {
            "city": "Kyoto",
            "sections": {
                "see": [{"name": "Fushimi Inari", "description": "Thousands of torii gates, quieter at dawn", "crowd_hint": True}],
                "eat": [{"name": "Nishiki Market", "description": "Street food stalls", "crowd_hint": False}],
                "sleep": [{"name": "Gion guesthouses", "description": "$80-150/night", "crowd_hint": False}],
                "get_in": [{"name": "Shinkansen from Tokyo", "description": "2h15m, ~$80", "crowd_hint": False}],
                "get_around": [{"name": "City bus", "description": "Day pass $5", "crowd_hint": False}],
                "districts": [{"name": "Gion", "description": "Geisha district", "crowd_hint": False}],
                "budget": [{"name": "Mid hotel", "description": "~$100/night", "crowd_hint": False}],
                "drink": [],
            },
        },
    }


@pytest.fixture
def sample_logistics():
    return LogisticsOutput(
        accommodation=[],
        inter_city_transport=[],
        daily_schedule=[
            DayPlan(day=1, city="Tokyo", morning="Senso-ji temple at dawn",
                    afternoon="Tsukiji Market", evening="Shinjuku dinner"),
            DayPlan(day=2, city="Tokyo", morning="Meiji Shrine",
                    afternoon="Harajuku", evening="Shibuya crossing"),
            DayPlan(day=3, city="Kyoto", morning="Fushimi Inari at sunrise",
                    afternoon="Nishiki Market", evening="Gion walk"),
            DayPlan(day=4, city="Kyoto", morning="Arashiyama bamboo",
                    afternoon="Philosopher's Path", evening="Pontocho"),
            DayPlan(day=5, city="Kyoto", morning="Kinkaku-ji",
                    afternoon="Shopping", evening="Departure"),
        ],
    )


@pytest.fixture
def sample_budget():
    breakdown = BudgetBreakdown(
        accommodation_usd=800.0,
        inter_city_transport_usd=120.0,
        local_transport_usd=75.0,
        food_usd=350.0,
        activities_usd=200.0,
        buffer_usd=185.0,
        total_estimated_usd=1730.0,
    )
    return BudgetOutput(
        budget_breakdown=breakdown,
        budget_status="WITHIN_BUDGET",
        remaining_usd=1270.0,
        warnings=[],
        alternatives=[],
    )


@pytest.fixture
def sample_research():
    return DestinationResearchOutput(cities=[
        CityResearch(
            city="Tokyo",
            crowd_avoidance_tips=["Visit Senso-ji before 9am"],
        ),
        CityResearch(
            city="Kyoto",
            crowd_avoidance_tips=["Go to Fushimi Inari at dawn"],
        ),
    ])


@pytest.fixture
def sample_itinerary(sample_constraints, sample_research, sample_logistics, sample_budget):
    return FinalItinerary(
        constraints=sample_constraints,
        research=sample_research,
        logistics=sample_logistics,
        budget=sample_budget,
        review=ReviewOutput(
            validation_status="PENDING", checks={}, feedback="", revisions_required=[],
        ),
        itinerary_text="Day 1 — Tokyo: Visit Senso-ji early morning to avoid crowds...",
    )


# ── Orchestrator Agent ─────────────────────────────────────────────────────────

class TestOrchestratorAgent:
    def test_parse_constraints_success(self, sample_constraints):
        """parse_constraints() should return a validated TravelConstraints object."""
        from agents.orchestrator import parse_constraints

        mock_llm_response = {
            "destination": "Japan",
            "cities": ["Tokyo", "Kyoto"],
            "duration_days": 5,
            "budget_usd": 3000.0,
            "interests": ["temples", "street food"],
            "avoidances": ["crowds"],
        }

        with mock.patch("agents.orchestrator.call_groq", return_value=mock_llm_response):
            result = parse_constraints("5 days in Japan, Tokyo + Kyoto, $3000, love temples, hate crowds")

        assert isinstance(result, TravelConstraints)
        assert result.destination == "Japan"
        assert result.cities == ["Tokyo", "Kyoto"]
        assert result.duration_days == 5
        assert result.budget_usd == 3000.0

    def test_parse_constraints_bad_json_raises(self):
        """parse_constraints() should raise ConstraintParseError on LLM failure."""
        from agents.orchestrator import parse_constraints
        from core.models import ConstraintParseError

        with mock.patch("agents.orchestrator.call_groq", side_effect=Exception("LLM error")):
            with pytest.raises(ConstraintParseError):
                parse_constraints("Plan my trip")

    def test_parse_constraints_default_duration(self):
        """EC-003: duration_days=0 should default to 7."""
        from agents.orchestrator import parse_constraints

        mock_response = {
            "destination": "Japan",
            "cities": ["Tokyo"],
            "duration_days": 0,
            "budget_usd": 2000.0,
            "interests": [],
            "avoidances": [],
        }

        with mock.patch("agents.orchestrator.call_groq", return_value=mock_response):
            result = parse_constraints("Trip to Japan")
        assert result.duration_days == 7  # EC-003 validator fires

    def test_synthesize_itinerary_success(self, sample_constraints, sample_research, sample_logistics, sample_budget):
        """synthesize_itinerary() should return a non-empty string."""
        from agents.orchestrator import synthesize_itinerary

        with mock.patch("agents.orchestrator.call_groq",
                        return_value={"itinerary_text": "Day 1 — Tokyo: Visit temples early morning."}):
            result = synthesize_itinerary(sample_constraints, sample_research, sample_logistics, sample_budget)

        assert isinstance(result, str)
        assert len(result) > 10

    def test_synthesize_itinerary_fallback(self, sample_constraints, sample_research, sample_logistics, sample_budget):
        """synthesize_itinerary() should fall back to _fallback_itinerary on LLM failure."""
        from agents.orchestrator import synthesize_itinerary

        with mock.patch("agents.orchestrator.call_groq", side_effect=Exception("Network error")):
            result = synthesize_itinerary(sample_constraints, sample_research, sample_logistics, sample_budget)

        assert isinstance(result, str)
        assert "Japan" in result or "Day" in result  # fallback uses constraints/logistics


# ── Destination Research Agent ─────────────────────────────────────────────────

class TestDestinationResearchAgent:
    def test_run_destination_research_success(self, sample_constraints, sample_scraped):
        """run_destination_research() should return a DestinationResearchOutput."""
        from agents.destination_research import run_destination_research

        mock_response = {
            "cities": [
                {
                    "city": "Tokyo",
                    "neighborhoods": [{"name": "Shinjuku", "description": "Busy hub", "crowd_level": "high"}],
                    "must_see": [{"name": "Senso-ji", "description": "Ancient temple", "best_time": "early morning", "category": "temple"}],
                    "food_spots": [{"name": "Tsukiji Market", "description": "Fresh sushi", "category": "market"}],
                    "nice_to_have": [],
                    "crowd_avoidance_tips": ["Visit Senso-ji before 9am"],
                },
                {
                    "city": "Kyoto",
                    "neighborhoods": [{"name": "Gion", "description": "Geisha district", "crowd_level": "medium"}],
                    "must_see": [{"name": "Fushimi Inari", "description": "Torii gates", "best_time": "dawn", "category": "landmark"}],
                    "food_spots": [{"name": "Nishiki Market", "description": "Street food", "category": "market"}],
                    "nice_to_have": [],
                    "crowd_avoidance_tips": ["Go at sunrise"],
                },
            ]
        }

        with mock.patch("agents.destination_research.call_groq", return_value=mock_response):
            result = run_destination_research(sample_constraints, sample_scraped)

        assert isinstance(result, DestinationResearchOutput)
        assert len(result.cities) == 2
        assert result.cities[0].city == "Tokyo"
        assert len(result.cities[0].must_see) == 1
        assert result.cities[0].must_see[0].name == "Senso-ji"

    def test_run_destination_research_llm_failure_returns_empty(self, sample_constraints, sample_scraped):
        """EC-029: LLM failure should return empty DestinationResearchOutput."""
        from agents.destination_research import run_destination_research

        with mock.patch("agents.destination_research.call_groq", side_effect=Exception("API down")):
            result = run_destination_research(sample_constraints, sample_scraped)

        assert isinstance(result, DestinationResearchOutput)
        assert len(result.cities) == 2  # one stub per city
        assert result.cities[0].must_see == []


# ── Logistics Agent ────────────────────────────────────────────────────────────

class TestLogisticsAgent:
    def test_run_logistics_success(self, sample_constraints, sample_scraped):
        """run_logistics() should return a validated LogisticsOutput."""
        from agents.logistics import run_logistics

        mock_response = {
            "accommodation": [
                {"city": "Tokyo", "area": "Shinjuku", "nights": 2, "estimated_cost_usd": 150.0, "notes": "Central location"},
                {"city": "Kyoto", "area": "Gion", "nights": 2, "estimated_cost_usd": 120.0, "notes": "Near temples"},
            ],
            "inter_city_transport": [
                {"from_city": "Tokyo", "to_city": "Kyoto", "mode": "Shinkansen", "duration_hrs": 2.25, "cost_usd": 80.0, "notes": "Book in advance"},
            ],
            "daily_schedule": [
                {"day": 1, "city": "Tokyo", "morning": "Senso-ji", "afternoon": "Tsukiji", "evening": "Shinjuku", "notes": ""},
                {"day": 2, "city": "Tokyo", "morning": "Meiji Shrine", "afternoon": "Harajuku", "evening": "Shibuya", "notes": ""},
                {"day": 3, "city": "Kyoto", "morning": "Fushimi Inari at dawn", "afternoon": "Nishiki", "evening": "Gion", "notes": ""},
                {"day": 4, "city": "Kyoto", "morning": "Arashiyama", "afternoon": "Philosopher's Path", "evening": "Pontocho", "notes": ""},
                {"day": 5, "city": "Kyoto", "morning": "Kinkaku-ji", "afternoon": "Free time", "evening": "Departure", "notes": ""},
            ],
        }

        with mock.patch("agents.logistics.call_groq", return_value=mock_response):
            result = run_logistics(sample_constraints, sample_scraped)

        assert isinstance(result, LogisticsOutput)
        assert len(result.daily_schedule) == 5
        assert len(result.accommodation) == 2
        assert result.accommodation[0].city == "Tokyo"

    def test_run_logistics_llm_failure_returns_fallback(self, sample_constraints, sample_scraped):
        """EC-029: LLM failure should return a minimal proportional schedule."""
        from agents.logistics import run_logistics

        with mock.patch("agents.logistics.call_groq", side_effect=Exception("API down")):
            result = run_logistics(sample_constraints, sample_scraped)

        assert isinstance(result, LogisticsOutput)
        # Should have 5 day plans (matching duration_days)
        assert len(result.daily_schedule) == 5

    def test_run_logistics_single_city(self, sample_scraped):
        """EC-011: Single-city trip should have empty inter_city_transport."""
        from agents.logistics import run_logistics

        single_city_constraints = TravelConstraints(
            destination="Japan",
            cities=["Tokyo"],
            duration_days=3,
            budget_usd=1500.0,
            interests=["temples"],
            avoidances=[],
        )

        mock_response = {
            "accommodation": [{"city": "Tokyo", "area": "Shinjuku", "nights": 2, "estimated_cost_usd": 150.0, "notes": ""}],
            "inter_city_transport": [],
            "daily_schedule": [
                {"day": 1, "city": "Tokyo", "morning": "Senso-ji", "afternoon": "Tsukiji", "evening": "Shinjuku", "notes": ""},
                {"day": 2, "city": "Tokyo", "morning": "Meiji Shrine", "afternoon": "Harajuku", "evening": "Shibuya", "notes": ""},
                {"day": 3, "city": "Tokyo", "morning": "Ueno Park", "afternoon": "Akihabara", "evening": "Dinner", "notes": ""},
            ],
        }

        with mock.patch("agents.logistics.call_groq", return_value=mock_response):
            result = run_logistics(single_city_constraints, sample_scraped)

        assert result.inter_city_transport == []


# ── Budget Agent ───────────────────────────────────────────────────────────────

class TestBudgetAgent:
    def test_run_budget_success(self, sample_constraints, sample_scraped):
        """run_budget() should return a BudgetOutput with a recomputed total."""
        from agents.budget import run_budget

        mock_response = {
            "budget_breakdown": {
                "accommodation_usd": 800.0,
                "inter_city_transport_usd": 120.0,
                "local_transport_usd": 75.0,
                "food_usd": 350.0,
                "activities_usd": 200.0,
                "buffer_usd": 185.0,
                "total_estimated_usd": 9999.99,  # LLM arithmetic error — should be overridden
            },
            "budget_status": "WITHIN_BUDGET",
            "remaining_usd": 1270.0,
            "warnings": [],
            "alternatives": [],
        }

        with mock.patch("agents.budget.call_groq", return_value=mock_response):
            result = run_budget(sample_constraints, sample_scraped)

        assert isinstance(result, BudgetOutput)
        # EC-039: total should be recomputed, not 9999.99
        expected_total = 800 + 120 + 75 + 350 + 200 + 185
        assert result.budget_breakdown.total_estimated_usd == expected_total

    def test_run_budget_over_budget(self, sample_scraped):
        """EC-038: OVER_BUDGET should be correctly set when total exceeds budget."""
        from agents.budget import run_budget

        tight_constraints = TravelConstraints(
            destination="Japan",
            cities=["Tokyo"],
            duration_days=5,
            budget_usd=500.0,  # Very tight budget
            interests=["temples"],
            avoidances=[],
        )

        mock_response = {
            "budget_breakdown": {
                "accommodation_usd": 600.0,
                "inter_city_transport_usd": 0.0,
                "local_transport_usd": 75.0,
                "food_usd": 175.0,
                "activities_usd": 100.0,
                "buffer_usd": 113.0,
                "total_estimated_usd": 1063.0,
            },
            "budget_status": "OVER_BUDGET",
            "remaining_usd": -563.0,
            "warnings": ["Accommodation exceeds 56% of budget."],
            "alternatives": ["Stay in a hostel to save $200+."],
        }

        with mock.patch("agents.budget.call_groq", return_value=mock_response):
            result = run_budget(tight_constraints, sample_scraped)

        assert result.budget_status == "OVER_BUDGET"
        assert result.remaining_usd < 0

    def test_run_budget_llm_failure_returns_fallback(self, sample_constraints, sample_scraped):
        """EC-029: LLM failure should return a conservative estimate fallback."""
        from agents.budget import run_budget

        with mock.patch("agents.budget.call_groq", side_effect=Exception("API down")):
            result = run_budget(sample_constraints, sample_scraped)

        assert isinstance(result, BudgetOutput)
        assert result.budget_breakdown.total_estimated_usd > 0


# ── Review Agent ───────────────────────────────────────────────────────────────

class TestReviewAgent:
    def test_run_review_approved(self, sample_itinerary):
        """run_review() should return APPROVED when all checks pass."""
        from agents.review import run_review

        mock_gemini_response = json.dumps({
            "validation_status": "APPROVED",
            "checks": {
                "duration": "PASS",
                "city_coverage": "PASS",
                "budget": "PASS",
                "interests": "PASS",
                "crowd_avoidance": "PASS",
                "travel_realism": "PASS",
            },
            "feedback": "Itinerary is well-structured and meets all criteria.",
            "revisions_required": [],
        })

        with mock.patch("agents.review.call_gemini", return_value=mock_gemini_response):
            result = run_review(sample_itinerary)

        assert isinstance(result, ReviewOutput)
        assert result.validation_status == "APPROVED"
        assert result.revisions_required == []

    def test_run_review_needs_revision(self, sample_itinerary):
        """run_review() should return NEEDS_REVISION when any check fails."""
        from agents.review import run_review

        mock_gemini_response = json.dumps({
            "validation_status": "NEEDS_REVISION",
            "checks": {
                "duration": "PASS",
                "city_coverage": "PASS",
                "budget": "FAIL",
                "interests": "PASS",
                "crowd_avoidance": "PASS",
                "travel_realism": "PASS",
            },
            "feedback": "Total estimated cost exceeds budget by $200.",
            "revisions_required": ["Reduce accommodation cost by $200 — switch to guesthouse."],
        })

        with mock.patch("agents.review.call_gemini", return_value=mock_gemini_response):
            result = run_review(sample_itinerary)

        assert result.validation_status == "NEEDS_REVISION"
        assert len(result.revisions_required) == 1

    def test_run_review_json_in_markdown_fence(self, sample_itinerary):
        """EC-026: Review agent should extract JSON from markdown code fences."""
        from agents.review import run_review

        fenced_response = """
Sure! Here's my review:

```json
{
  "validation_status": "APPROVED",
  "checks": {"duration": "PASS", "city_coverage": "PASS", "budget": "PASS", "interests": "PASS", "crowd_avoidance": "PASS", "travel_realism": "PASS"},
  "feedback": "All checks passed.",
  "revisions_required": []
}
```
"""
        with mock.patch("agents.review.call_gemini", return_value=fenced_response):
            result = run_review(sample_itinerary)

        assert result.validation_status == "APPROVED"

    def test_run_review_unparseable_returns_pending(self, sample_itinerary):
        """EC-026: Completely unparseable Gemini response returns PENDING fallback."""
        from agents.review import run_review

        with mock.patch("agents.review.call_gemini", return_value="Sorry, I cannot validate this."):
            result = run_review(sample_itinerary)

        assert result.validation_status == "PENDING"
