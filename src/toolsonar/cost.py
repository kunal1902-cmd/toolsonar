"""Offline model-pricing cost estimator for ToolSonar token footprints."""

from __future__ import annotations

DAYS_PER_MONTH = 30
DEFAULT_MODEL = "gpt-4o"
DEFAULT_CALLS_PER_DAY = 1000

# Input-token prices in USD per 1 million tokens. Kept local and deterministic
# so cost estimates work completely offline with zero external API calls.
MODEL_PRICES_PER_MILLION: dict[str, float] = {
    "gpt-4o": 2.50,
    "gpt-4o-mini": 0.15,
    "gpt-4.1": 2.00,
    "gpt-4.1-mini": 0.40,
    "claude-sonnet": 3.00,
    "claude-opus": 15.00,
    "claude-haiku": 0.80,
    "gemini-2.5-pro": 1.25,
    "gemini-2.5-flash": 0.30,
}

# Convenience alias for callers that want to adjust or inspect the price table.
MODEL_PRICING = MODEL_PRICES_PER_MILLION


def estimate_monthly_cost(
    tokens: int,
    calls_per_day: int = DEFAULT_CALLS_PER_DAY,
    model: str = DEFAULT_MODEL,
) -> float:
    """Estimate monthly input-token spend for a tool schema footprint.

    Args:
        tokens: Total input tokens sent per API call (for example, the total
            context footprint reported by ``toolsonar xray``).
        calls_per_day: Estimated number of API calls made each day.
        model: Model pricing tier from ``MODEL_PRICES_PER_MILLION``.

    Returns:
        Estimated monthly cost in USD over a 30-day month.
    """
    if tokens < 0:
        raise ValueError("tokens must be non-negative")
    if calls_per_day < 0:
        raise ValueError("calls_per_day must be non-negative")

    model_key = model.strip().lower() if isinstance(model, str) else ""
    if model_key not in MODEL_PRICES_PER_MILLION:
        supported = ", ".join(sorted(MODEL_PRICES_PER_MILLION))
        raise ValueError(f"Unknown model '{model}'. Supported models: {supported}")

    if tokens == 0 or calls_per_day == 0:
        return 0.0

    monthly_tokens = tokens * calls_per_day * DAYS_PER_MONTH
    price_per_million = MODEL_PRICES_PER_MILLION[model_key]
    return (monthly_tokens / 1_000_000) * price_per_million
