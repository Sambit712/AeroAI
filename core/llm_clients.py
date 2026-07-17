"""
llm_clients.py — LLM client wrappers for Groq and Google Gemini (Phase 3).

Public functions:
    call_groq(system_prompt, user_message, model)  -> dict
        Calls the Groq API in JSON-object mode with tenacity retry on rate limits.
        Returns a parsed dict. Raises LLMCallError after all retries, LLMParseError
        if JSON extraction ultimately fails.

    call_gemini(prompt)  -> str
        Calls the Gemini API. Returns the raw text response.
        JSON extraction from the response is left to the Review agent (EC-026).

Edge cases handled here:
  EC-021 — Groq rate limit (429):     tenacity retry with exponential backoff (1→2→4s).
  EC-022 — Groq non-JSON response:    regex JSON extraction, then temperature=0 retry.
  EC-024 — Groq model deprecated:     catches NotFoundError, falls back to GROQ_MODEL_FALLBACK.
  EC-025 — Gemini API failure:        single retry after 3s; returns APPROVED+warning on failure.
  EC-027 — Context window overflow:   catches BadRequestError, switches to 128k-context fallback.
  EC-028 — Missing API keys:          caught at config.py startup before this module loads.
"""

from __future__ import annotations

import json
import logging
import re
import time

from groq import (
    APIStatusError,
    BadRequestError,
    Groq,
    NotFoundError,
    RateLimitError,
)
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config import settings
from core.models import LLMCallError, LLMParseError

logger = logging.getLogger(__name__)

# ── Groq client (shared across all primary agents) ─────────────────────────────
groq_client = Groq(api_key=settings.GROQ_API_KEY)

# ── Gemini client (Review agent only) ─────────────────────────────────────────
from google import genai as google_genai

_gemini_client = google_genai.Client(api_key=settings.GEMINI_API_KEY)


# ── Groq call ─────────────────────────────────────────────────────────────────

@retry(
    retry=retry_if_exception_type(RateLimitError),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    stop=stop_after_attempt(3),
    reraise=False,
)
def _groq_chat(model: str, system_prompt: str, user_message: str, temperature: float) -> str:
    """
    Raw Groq call wrapped with tenacity retry on RateLimitError (EC-021).
    Returns raw response content string.
    Raises RateLimitError (caught by @retry), BadRequestError, NotFoundError, etc.
    """
    response = groq_client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        response_format={"type": "json_object"},
        temperature=temperature,
    )
    return response.choices[0].message.content


def call_groq(
    system_prompt: str,
    user_message: str,
    model: str,
    temperature: float = 0.3,
) -> dict:
    """
    Calls Groq API and returns a parsed JSON dict.

    Handles:
      EC-021 — RateLimitError: tenacity retries with exponential backoff (1→2→4s).
      EC-022 — Non-JSON response: regex extraction, then retry at temperature=0.
      EC-024 — Model unavailable: falls back to settings.GROQ_MODEL_FALLBACK.
      EC-027 — Context overflow: falls back to llama-3.3-70b-versatile (128k context).

    Args:
        system_prompt: System instruction for the LLM.
        user_message:  User-turn content (usually a JSON data payload).
        model:         Groq model ID to use (from settings).
        temperature:   Sampling temperature (default 0.3 for structured output).

    Returns:
        Parsed dict from LLM JSON response.

    Raises:
        LLMCallError:  If all retries are exhausted (rate limit) or API is unavailable.
        LLMParseError: If JSON cannot be extracted even after a temperature=0 retry.
    """
    effective_model = model

    for attempt in range(2):  # attempt 0 = normal; attempt 1 = temperature=0 retry
        try:
            raw = _groq_chat(
                model=effective_model,
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=0.0 if attempt == 1 else temperature,
            )
        except RateLimitError as exc:
            # All tenacity retries exhausted
            raise LLMCallError(
                f"EC-021: Groq rate limit exhausted for model '{effective_model}'. "
                f"Details: {exc}"
            ) from exc

        except NotFoundError:
            # EC-024: model has been deprecated
            if effective_model == settings.GROQ_MODEL_FALLBACK:
                raise LLMCallError(
                    f"EC-024: Fallback model '{effective_model}' also unavailable. "
                    "Please update GROQ_MODEL_FALLBACK in config."
                )
            logger.warning(
                "EC-024: Model '%s' unavailable. Falling back to '%s'.",
                effective_model, settings.GROQ_MODEL_FALLBACK,
            )
            effective_model = settings.GROQ_MODEL_FALLBACK
            continue  # retry with the fallback model

        except BadRequestError as exc:
            err_msg = str(exc).lower()
            # EC-024: Groq returns 400 Bad Request with 'model_decommissioned' instead of 404
            if "model_decommissioned" in err_msg or "decommissioned" in err_msg:
                if effective_model == settings.GROQ_MODEL_FALLBACK:
                    raise LLMCallError(
                        f"EC-024: Fallback model '{effective_model}' also decommissioned. "
                        "Please update GROQ_MODEL_FALLBACK in config."
                    ) from exc
                logger.warning(
                    "EC-024: Model '%s' is decommissioned. Falling back to '%s'.",
                    effective_model, settings.GROQ_MODEL_FALLBACK,
                )
                effective_model = settings.GROQ_MODEL_FALLBACK
                continue
                
            # EC-027: context window overflow
            if "context length" in err_msg or "maximum context" in err_msg:
                fallback = "llama-3.3-70b-versatile"
                if effective_model == fallback:
                    raise LLMCallError(
                        f"EC-027: Context overflow even on 128k fallback model. "
                        "Please truncate input further."
                    ) from exc
                logger.warning(
                    "EC-027: Context overflow with model '%s'. "
                    "Switching to '%s' (128k context).",
                    effective_model, fallback,
                )
                effective_model = fallback
                continue
            raise LLMCallError(f"Groq BadRequestError: {exc}") from exc

        except APIStatusError as exc:
            raise LLMCallError(f"Groq API error: {exc}") from exc

        # ── JSON extraction ────────────────────────────────────────────────────
        if raw is None:
            if attempt == 0:
                logger.warning("EC-022: Groq returned None. Retrying at temperature=0.")
                continue
            raise LLMParseError("EC-022: Groq returned None on both attempts.")

        # Fast path: direct JSON parse
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        # EC-022: try to extract a JSON object via regex
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        if attempt == 0:
            logger.warning(
                "EC-022: Could not parse JSON from Groq response. "
                "Retrying at temperature=0. Raw: %s", raw[:200],
            )
            continue

        # All attempts failed
        raise LLMParseError(
            f"EC-022: Failed to parse JSON from Groq response after 2 attempts. "
            f"Raw (first 300 chars): {raw[:300]}"
        )

    # Should never reach here, but satisfies type checkers
    raise LLMCallError("EC-022: call_groq exhausted all attempts without returning.")


# ── Gemini call ────────────────────────────────────────────────────────────────

def call_gemini(prompt: str) -> str:
    """
    Calls the Gemini API (Review agent only) and returns the raw text response.

    JSON extraction from the response text is handled by the Review agent
    via `_extract_json_from_text()` (EC-026).

    Handles:
      EC-025 — Gemini API failure: one retry after 3 seconds.
                On second failure, returns a fallback APPROVED string with a warning
                so the pipeline can still produce output.

    Args:
        prompt: Full prompt to send to Gemini (system + user content combined).

    Returns:
        Raw text response string from Gemini.
    """
    model_id = settings.GEMINI_MODEL_REVIEW

    for attempt in range(2):
        try:
            response = _gemini_client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=google_genai.types.GenerateContentConfig(
                    temperature=0.2,
                ),
            )
            return response.text

        except Exception as exc:  # noqa: BLE001
            exc_str = str(exc)
            if attempt == 0:
                logger.warning(
                    "EC-025: Gemini API error on attempt 1: %s. Retrying in 3s...",
                    exc_str[:200],
                )
                time.sleep(3)
                continue

            # EC-025: Both attempts failed — return a fallback APPROVED so the
            # pipeline doesn't crash; the warning is visible in the final output.
            logger.error(
                "EC-025: Gemini API unavailable after retry: %s. "
                "Returning fallback APPROVED review.",
                exc_str[:200],
            )
            return (
                '{"validation_status": "APPROVED", "checks": {}, '
                '"feedback": "Review Agent unavailable — itinerary returned without '
                'final validation (EC-025).", "revisions_required": []}'
            )

    # Unreachable, but satisfies type checkers
    return '{"validation_status": "APPROVED", "checks": {}, "feedback": "EC-025 fallback.", "revisions_required": []}'
