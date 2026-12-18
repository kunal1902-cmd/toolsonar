"""Smoke tests for the offline synthetic benchmark harness."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_BENCH = ROOT / "benchmarks" / "run_bench.py"


def _run_bench(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RUN_BENCH), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_benchmark_json_smoke() -> None:
    result = _run_bench(
        "--tool-counts",
        "8",
        "--queries",
        "6",
        "--seed",
        "7",
        "--format",
        "json",
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)

    assert payload["benchmark"] == "toolsonar-routing"
    assert payload["seed"] == 7
    assert len(payload["results"]) == 1

    row = payload["results"][0]
    assert row["tool_count"] == 8
    assert row["query_count"] == 6
    assert 0.0 <= row["top1_accuracy"] <= 1.0
    assert 0.0 <= row["top3_accuracy"] <= 1.0
    assert row["top3_accuracy"] >= row["top1_accuracy"]
    assert 0.0 <= row["mrr"] <= 1.0
    assert 0.0 <= row["soup_false_positive_rate"] <= 1.0
    assert row["p95_latency_ms"] >= 0.0
    assert row["soup_total_pairs"] == 28


def test_benchmark_markdown_smoke_and_determinism() -> None:
    first = _run_bench("--tool-counts", "5,10", "--queries", "5", "--seed", "11")
    second = _run_bench("--tool-counts", "5,10", "--queries", "5", "--seed", "11")

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert "Top-1" in first.stdout
    assert "Top-3" in first.stdout
    assert "MRR" in first.stdout
    assert "p95 Latency (ms)" in first.stdout
    assert "| 5 | 5 |" in first.stdout
    assert "| 10 | 5 |" in first.stdout

    first_json = _run_bench(
        "--tool-counts",
        "5,10",
        "--queries",
        "5",
        "--seed",
        "11",
        "--json",
    )
    second_json = _run_bench(
        "--tool-counts",
        "5,10",
        "--queries",
        "5",
        "--seed",
        "11",
        "--json",
    )
    assert first_json.returncode == 0, first_json.stderr
    assert second_json.returncode == 0, second_json.stderr
    rows_a = json.loads(first_json.stdout)["results"]
    rows_b = json.loads(second_json.stdout)["results"]
    for row_a, row_b in zip(rows_a, rows_b):
        for key in (
            "tool_count",
            "query_count",
            "top1_accuracy",
            "top3_accuracy",
            "mrr",
            "soup_false_positive_rate",
            "soup_flagged_pairs",
        ):
            assert row_a[key] == row_b[key]
