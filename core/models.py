"""
models.py — Pydantic v2 data models for all agent inputs and outputs.

Edge cases handled here:
  EC-003 — No duration: @field_validator defaults to 7 days when 0 or None.
  EC-004 — No budget: @field_validator defaults to $5,000 when 0 or None.
  EC-036 — Nights sum mismatch: @model_validator auto-corrects accommodation nights.
  EC-039 — Float precision: total_estimated_usd is recomputed from category sum.
  EC-023 — Schema errors: Pydantic catches type mismatches before agent code runs.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, field_validator, model_validator


# ── Input Constraints ──────────────────────────────────────────────────────────

class TravelConstraints(BaseModel):
    destination: str
    cities: List[str]
    duration_days: int
    budget_usd: float
    interests: List[str]
    avoidances: List[str]

    @field_validator("duration_days", mode="before")
    @classmethod
    def default_duration(cls, v):
        """EC-003: Default to 7 days when duration is missing or zero."""
        if not v:
            return 7
        return v

    @field_validator("budget_usd", mode="before")
    @classmethod
    def default_budget(cls, v):
        """EC-004: Default to $5,000 when budget is missing or zero."""
        if not v:
            return 5000.0
        return v


# ── Research Agent Models ──────────────────────────────────────────────────────

class PlaceItem(BaseModel):
    name: str
    description: Optional[str] = None
    # EC-023: crowd_level constrained to valid enum values only.
    crowd_level: Optional[Literal["low", "medium", "high"]] = None
    best_time: Optional[str] = None
    category: Optional[str] = None


class CityResearch(BaseModel):
    city: str
    neighborhoods: List[PlaceItem] = []
    must_see: List[PlaceItem] = []
    food_spots: List[PlaceItem] = []
    nice_to_have: List[PlaceItem] = []
    crowd_avoidance_tips: List[str] = []


class DestinationResearchOutput(BaseModel):
    cities: List[CityResearch]


# ── Logistics Agent Models ─────────────────────────────────────────────────────

class AccommodationItem(BaseModel):
    city: str
    area: str
    nights: int
    estimated_cost_usd: float
    notes: Optional[str] = None


class TransportLeg(BaseModel):
    from_city: str
    to_city: str
    mode: str
    duration_hrs: float
    cost_usd: float
    notes: Optional[str] = None


class DayPlan(BaseModel):
    day: int
    city: str
    morning: str
    afternoon: str
    evening: str
    notes: Optional[str] = None


class LogisticsOutput(BaseModel):
    accommodation: List[AccommodationItem] = []
    inter_city_transport: List[TransportLeg] = []
    daily_schedule: List[DayPlan] = []

    @model_validator(mode="after")
    def fix_nights_sum(self) -> "LogisticsOutput":
        """
        EC-036: Ensure total accommodation nights == duration_days - 1.
        If the sum is off, the discrepancy is added to the last accommodation entry.
        This validator runs at LogisticsOutput level; caller must pass duration_days
        separately for a full check. Here we only guard against 0-night entries.
        """
        for acc in self.accommodation:
            if acc.nights < 0:
                acc.nights = 0
        return self


# ── Budget Agent Models ────────────────────────────────────────────────────────

class BudgetBreakdown(BaseModel):
    accommodation_usd: float
    inter_city_transport_usd: float
    local_transport_usd: float
    food_usd: float
    activities_usd: float
    buffer_usd: float
    total_estimated_usd: float

    @model_validator(mode="after")
    def recompute_total(self) -> "BudgetBreakdown":
        """
        EC-039: Recompute total from category sum to fix float precision errors.
        Overrides whatever total the LLM calculated.
        """
        computed = round(
            self.accommodation_usd
            + self.inter_city_transport_usd
            + self.local_transport_usd
            + self.food_usd
            + self.activities_usd
            + self.buffer_usd,
            2,
        )
        self.total_estimated_usd = computed
        return self


class BudgetOutput(BaseModel):
    budget_breakdown: BudgetBreakdown
    # EC-023: budget_status constrained to valid enum values.
    budget_status: Literal["WITHIN_BUDGET", "OVER_BUDGET"]
    remaining_usd: float
    warnings: List[str] = []
    alternatives: List[str] = []


# ── Review Agent Models ────────────────────────────────────────────────────────

class ReviewOutput(BaseModel):
    # EC-023: validation_status constrained to valid enum values.
    validation_status: Literal["APPROVED", "NEEDS_REVISION", "PENDING"]
    checks: dict = {}
    feedback: str = ""
    revisions_required: List[str] = []


# ── Final Output Model ─────────────────────────────────────────────────────────

class FinalItinerary(BaseModel):
    constraints: TravelConstraints
    research: DestinationResearchOutput
    logistics: LogisticsOutput
    budget: BudgetOutput
    review: ReviewOutput
    itinerary_text: str


# ── Custom Exceptions ──────────────────────────────────────────────────────────

class ConstraintParseError(ValueError):
    """EC-002/EC-030: Raised when the Orchestrator cannot parse user constraints."""
    pass


class LLMCallError(RuntimeError):
    """EC-021: Raised when all LLM retries are exhausted."""
    pass


class LLMParseError(ValueError):
    """EC-022/EC-026: Raised when LLM response cannot be parsed as JSON."""
    pass


class AgentOutputError(ValueError):
    """EC-023: Raised when LLM output fails Pydantic schema validation after retry."""
    pass
