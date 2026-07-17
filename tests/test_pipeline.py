"""
test_pipeline.py — Integration tests for the main pipeline (Phase 6).

Tests the retry loop, end-to-end execution flow, and budget overrun handling.
Mocks out all LLM and network calls.
"""

from __future__ import annotations

import pytest
from unittest import mock

from core.models import (
    FinalItinerary,
    ReviewOutput,
    BudgetOutput,
    BudgetBreakdown,
    TravelConstraints,
)


@pytest.fixture
def mock_pipeline_dependencies():
    """Mocks all the heavy lifting in run_pipeline."""
    with mock.patch("main.parse_constraints") as m_parse, \
         mock.patch("main.WikivoyageScraper") as m_scraper, \
         mock.patch("main.run_parallel_agents") as m_parallel, \
         mock.patch("main.synthesize_itinerary") as m_synth:
         
        # Setup basic mock returns
        m_parse.return_value = TravelConstraints(
            destination="Japan", cities=["Tokyo"], duration_days=3,
            budget_usd=1000.0, interests=[], avoidances=[]
        )
        
        m_scraper.return_value.scrape_cities.return_value = {"Tokyo": {}}
        
        from core.models import DestinationResearchOutput, LogisticsOutput
        
        m_parallel.return_value = (
            DestinationResearchOutput(cities=[]),
            LogisticsOutput(accommodation=[], inter_city_transport=[], daily_schedule=[]),
            BudgetOutput(
                budget_breakdown=BudgetBreakdown(
                    accommodation_usd=100, inter_city_transport_usd=0,
                    local_transport_usd=50, food_usd=100, activities_usd=50,
                    buffer_usd=30, total_estimated_usd=330
                ),
                budget_status="WITHIN_BUDGET",
                remaining_usd=670.0,
                warnings=[], alternatives=[]
            )
        )
        
        m_synth.return_value = "Draft itinerary text."
        
        yield {
            "parse": m_parse,
            "scraper": m_scraper,
            "parallel": m_parallel,
            "synth": m_synth
        }


def test_full_pipeline_success(mock_pipeline_dependencies):
    """Test that a standard successful run returns APPROVED FinalItinerary."""
    from main import run_pipeline
    
    # Mock Review to approve immediately
    with mock.patch("main.run_review") as m_review:
        m_review.return_value = ReviewOutput(
            validation_status="APPROVED", checks={},
            feedback="Looks great", revisions_required=[]
        )
        
        result = run_pipeline("Plan a trip to Japan")
        
        assert isinstance(result, FinalItinerary)
        assert result.review.validation_status == "APPROVED"
        assert result.itinerary_text == "Draft itinerary text."
        m_review.assert_called_once()


def test_pipeline_retry_loop_success(mock_pipeline_dependencies):
    """Test that the pipeline retries when review fails, and succeeds on attempt 2."""
    from main import run_pipeline
    
    # Needs revision on attempt 1, Approved on attempt 2
    mock_reviews = [
        ReviewOutput(
            validation_status="NEEDS_REVISION", checks={},
            feedback="Too expensive", revisions_required=["Make it cheaper"]
        ),
        ReviewOutput(
            validation_status="APPROVED", checks={},
            feedback="Better now", revisions_required=[]
        ),
    ]
    
    with mock.patch("main.run_review", side_effect=mock_reviews) as m_review, \
         mock.patch("main.re_synthesize", return_value="Revised itinerary text.") as m_resynth:
         
        result = run_pipeline("Plan a trip to Japan")
        
        assert isinstance(result, FinalItinerary)
        assert result.review.validation_status == "APPROVED"
        assert result.itinerary_text == "Revised itinerary text."
        assert m_review.call_count == 2
        m_resynth.assert_called_once()


def test_pipeline_max_retries_exceeded(mock_pipeline_dependencies):
    """Test that the pipeline returns best-effort if max retries are exceeded."""
    from main import run_pipeline
    from config import settings
    
    # Always needs revision
    always_fail = ReviewOutput(
        validation_status="NEEDS_REVISION", checks={},
        feedback="Still bad", revisions_required=["Fix it"]
    )
    
    with mock.patch("main.run_review", return_value=always_fail) as m_review, \
         mock.patch("main.re_synthesize", return_value="Tried my best.") as m_resynth:
         
        result = run_pipeline("Plan a trip to Japan")
        
        assert isinstance(result, FinalItinerary)
        assert result.review.validation_status == "NEEDS_REVISION"  # Returns whatever the last state was
        assert result.itinerary_text == "Tried my best."
        assert m_review.call_count == settings.MAX_REVIEW_RETRIES + 1
        assert m_resynth.call_count == settings.MAX_REVIEW_RETRIES
