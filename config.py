"""
config.py — Central configuration for the AI Travel Planner Multi-Agent System.

Loads all settings from the .env file using pydantic-settings.
All modules import the singleton `settings` object from here.

Edge cases handled here:
  EC-028 — Missing API keys at startup: raises a clear human-readable error.
  EC-024 — Groq model deprecated: GROQ_MODEL_FALLBACK used by llm_clients.py.
"""

from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Groq API (Primary Agents) ──────────────────────────────────────────────
    # EC-028: Both keys are required; pydantic-settings raises ValidationError if absent.
    GROQ_API_KEY: str
    GEMINI_API_KEY: str

    # ── Model Selections (per agent, overridable via .env) ────────────────────
    # EC-024: mixtral-8x7b-32768 is the preferred logistics model;
    #         GROQ_MODEL_FALLBACK is used if the primary model is unavailable.
    # Orchestrator: llama-3.1-8b-instant (free tier: 30 RPM, 6K TPM, 14.4K RPD, 500K tokens/day)
    GROQ_MODEL_ORCHESTRATOR: str = "llama-3.1-8b-instant"
    GROQ_MODEL_RESEARCH: str = "llama-3.3-70b-versatile"
    # EC-024: mixtral-8x7b-32768 is the preferred logistics model;
    #         GROQ_MODEL_FALLBACK is used if the primary model is unavailable.
    GROQ_MODEL_LOGISTICS: str = "mixtral-8x7b-32768"
    GROQ_MODEL_BUDGET: str = "llama-3.3-70b-versatile"
    # EC-024: Universal fallback for any deprecated/unavailable Groq model.
    GROQ_MODEL_FALLBACK: str = "llama-3.3-70b-versatile"
    # Review: gemini-1.5-flash (free tier: 15 RPM, 1M TPM, 1500 RPD)
    GEMINI_MODEL_REVIEW: str = "gemini-1.5-flash"

    # ── Wikivoyage Scraper ─────────────────────────────────────────────────────
    WIKIVOYAGE_API_URL: str = "https://en.wikivoyage.org/w/api.php"
    WIKIVOYAGE_CACHE_DIR: str = "./data/cache"
    # EC-015/EC-052: 24h TTL keeps cached data fresh enough for budget accuracy.
    WIKIVOYAGE_CACHE_TTL_HOURS: int = 24

    # ── Pipeline Settings ──────────────────────────────────────────────────────
    # EC-031: MAX_REVIEW_RETRIES hard-bounds the retry loop; prevents infinite loops.
    MAX_REVIEW_RETRIES: int = 2
    REQUEST_TIMEOUT_SECS: int = 30
    # EC-003: Default trip duration when user omits it.
    DEFAULT_DURATION_DAYS: int = 7
    # EC-004: Default budget (USD) when user omits it.
    DEFAULT_BUDGET_USD: float = 5000.0

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @model_validator(mode="after")
    def _validate_keys_present(self) -> "Settings":
        """EC-028: Provide a human-readable error for missing API keys."""
        if not self.GROQ_API_KEY or self.GROQ_API_KEY.startswith("gsk_..."):
            raise ValueError(
                "Missing or placeholder GROQ_API_KEY. "
                "Please set a real key in your .env file."
            )
        if not self.GEMINI_API_KEY or self.GEMINI_API_KEY.startswith("AIza..."):
            raise ValueError(
                "Missing or placeholder GEMINI_API_KEY. "
                "Please set a real key in your .env file."
            )
        return self


# Singleton — all modules import this
settings = Settings()
