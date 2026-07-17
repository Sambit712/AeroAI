"""
currency_converter.py — Currency conversion utility.

Converts a monetary amount from a given currency to USD.
Used by the Orchestrator Agent when the user specifies a non-USD budget (EC-005).

Edge cases handled here:
  EC-005 — Non-USD currency: convert_to_usd() maps common currencies to USD.
  EC-041 — FX API unavailable: static rate table is the permanent fallback
           (no live API call is made in this implementation; add one in Phase 4 if needed).

Static rates are approximate as of 2025 — advise users to verify before booking (EC-052).
"""

import logging

logger = logging.getLogger(__name__)

# ── Static exchange rates → USD ────────────────────────────────────────────────
# EC-041: These rates are used when no live FX API is configured.
# Format: currency_code (ISO 4217 uppercase) → 1 unit in USD
_STATIC_RATES: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "JPY": 0.0067,
    "INR": 0.012,
    "AUD": 0.65,
    "CAD": 0.74,
    "CHF": 1.12,
    "CNY": 0.14,
    "KRW": 0.00073,
    "SGD": 0.74,
    "THB": 0.028,
    "MXN": 0.050,
    "BRL": 0.18,
    "AED": 0.27,
}


def convert_to_usd(amount: float, from_currency: str) -> float:
    """
    Convert `amount` in `from_currency` to USD using a static rate table.

    EC-005: Called by the Orchestrator when user specifies a non-USD budget.
    EC-041: Static table is the fallback when a live FX API is unavailable.

    Args:
        amount: Monetary value in the source currency.
        from_currency: ISO 4217 currency code (e.g., "EUR", "JPY").

    Returns:
        Equivalent value in USD, rounded to 2 decimal places.
        Returns `amount` unchanged if currency is unknown (with a warning).
    """
    code = from_currency.strip().upper()
    if code == "USD":
        return round(amount, 2)

    rate = _STATIC_RATES.get(code)
    if rate is None:
        logger.warning(
            "EC-041: Unknown currency '%s'. Returning amount unchanged (assumed USD). "
            "Add to _STATIC_RATES in tools/currency_converter.py.",
            code,
        )
        return round(amount, 2)

    usd = round(amount * rate, 2)
    logger.info(
        "EC-005: Converted %.2f %s → $%.2f USD (static rate: %s = %.4f USD).",
        amount, code, usd, code, rate,
    )
    return usd
