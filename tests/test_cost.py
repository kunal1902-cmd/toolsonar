"""Unit tests for offline model-pricing cost estimation and xray cost output."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from toolsonar.cli import app
from toolsonar.cost import (
    DAYS_PER_MONTH,
    DEFAULT_CALLS_PER_DAY,
    DEFAULT_MODEL,
    MODEL_PRICES_PER_MILLION,
    estimate_monthly_cost,
)

runner = CliRunner()


def test_estimate_monthly_cost_uses_defaults() -> None:
    tokens = 1_000
    expected = (
        tokens
        * DEFAULT_CALLS_PER_DAY
        * DAYS_PER_MONTH
        / 1_000_000
        * MODEL_PRICES_PER_MILLION[DEFAULT_MODEL]
    )
    assert estimate_monthly_cost(tokens) == pytest.approx(expected)


def test_estimate_monthly_cost_known_models_and_case_insensitivity() -> None:
    tokens = 2_000_000
    calls_per_day = 50

    cost = estimate_monthly_cost(tokens, calls_per_day, "gpt-4o")
    expected = (
        tokens
        * calls_per_day
        * DAYS_PER_MONTH
        / 1_000_000
        * MODEL_PRICES_PER_MILLION["gpt-4o"]
    )
    assert cost == pytest.approx(expected)
    assert estimate_monthly_cost(tokens, calls_per_day, "GPT-4O") == pytest.approx(expected)
    assert estimate_monthly_cost(tokens, calls_per_day, "claude-sonnet") > 0
    assert estimate_monthly_cost(tokens, calls_per_day, "gemini-2.5-pro") > 0


def test_estimate_monthly_cost_zero_token_and_zero_call_edge_cases() -> None:
    assert estimate_monthly_cost(0, 100, "gpt-4o") == 0.0
    assert estimate_monthly_cost(100_000, 0, "gpt-4o") == 0.0


def test_estimate_monthly_cost_rejects_unknown_model() -> None:
    with pytest.raises(ValueError, match="Unknown model 'not-a-model'"):
        estimate_monthly_cost(1000, 10, "not-a-model")


def test_estimate_monthly_cost_rejects_negative_inputs() -> None:
    with pytest.raises(ValueError, match="tokens must be non-negative"):
        estimate_monthly_cost(-1, 10, "gpt-4o")
    with pytest.raises(ValueError, match="calls_per_day must be non-negative"):
        estimate_monthly_cost(1000, -1, "gpt-4o")


def test_cli_xray_displays_monthly_cost_with_flags() -> None:
    result = runner.invoke(
        app,
        [
            "xray",
            "examples/demo_v1.json",
            "--model",
            "claude-sonnet",
            "--calls-per-day",
            "25",
        ],
    )
    assert result.exit_code == 0
    assert "Est. Monthly Cost" in result.output
    assert "Estimated Monthly Cost:" in result.output
    assert "claude-sonnet" in result.output
    assert "25 calls/day" in result.output


def test_cli_xray_rejects_unknown_model() -> None:
    result = runner.invoke(
        app,
        ["xray", "examples/demo_v1.json", "--model", "unknown-model"],
    )
    assert result.exit_code == 1
    assert "Unknown model" in result.output
