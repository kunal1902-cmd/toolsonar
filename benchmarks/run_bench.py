"""Offline routing accuracy and latency benchmark harness for ToolSonar."""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks.datasets.synthetic import generate_dataset
from toolsonar.engine import _PositiveBM25, _tokenize, scan_tool_soup

DEFAULT_TOOL_COUNTS = (10, 50, 200)
DEFAULT_SEED = 42
DEFAULT_MAX_QUERIES = 25
SOUP_THRESHOLD = 0.65


def _p95(values: list[float]) -> float:
    """Return the nearest-rank 95th percentile for a latency sample."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[index]


def _evaluate_catalog(
    tool_count: int,
    seed: int,
    max_queries: int,
) -> dict[str, Any]:
    snapshot, queries = generate_dataset(
        tool_count,
        seed=seed,
        max_queries=max_queries,
    )
    tools = snapshot["tools"]
    name_to_index = {tool["name"]: index for index, tool in enumerate(tools)}

    bm25 = _PositiveBM25(
        [_tokenize(f"{tool['name']} {tool.get('description', '')}") for tool in tools]
    )

    latencies_ms: list[float] = []
    top1_hits = 0
    top3_hits = 0
    reciprocal_ranks: list[float] = []

    for item in queries:
        start = time.perf_counter()
        scores = bm25.get_scores(_tokenize(item["query"]))
        ranked = sorted(
            range(len(tools)),
            key=lambda index: float(scores[index]),
            reverse=True,
        )
        latencies_ms.append((time.perf_counter() - start) * 1000.0)

        expected_index = name_to_index[item["expected_tool"]]
        rank = ranked.index(expected_index) + 1
        if rank == 1:
            top1_hits += 1
        if rank <= 3:
            top3_hits += 1
        reciprocal_ranks.append(1.0 / rank)

    query_count = len(queries)
    total_pairs = len(tools) * (len(tools) - 1) // 2
    with tempfile.TemporaryDirectory() as tmp_dir:
        snapshot_path = Path(tmp_dir) / f"benchmark_{tool_count}.json"
        snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
        flagged_pairs = scan_tool_soup(snapshot_path, threshold=SOUP_THRESHOLD)

    soup_fpr = len(flagged_pairs) / total_pairs if total_pairs else 0.0
    mean_latency = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0

    return {
        "tool_count": tool_count,
        "query_count": query_count,
        "top1_accuracy": round(top1_hits / query_count, 4),
        "top3_accuracy": round(top3_hits / query_count, 4),
        "mrr": round(sum(reciprocal_ranks) / query_count, 4),
        "soup_false_positive_rate": round(soup_fpr, 6),
        "soup_flagged_pairs": len(flagged_pairs),
        "soup_total_pairs": total_pairs,
        "p95_latency_ms": round(_p95(latencies_ms), 4),
        "mean_latency_ms": round(mean_latency, 4),
    }


def run_benchmark(
    tool_counts: Sequence[int] | None = None,
    seed: int = DEFAULT_SEED,
    max_queries: int = DEFAULT_MAX_QUERIES,
) -> dict[str, Any]:
    """Run the deterministic benchmark across all requested catalog sizes."""
    counts = list(tool_counts) if tool_counts is not None else list(DEFAULT_TOOL_COUNTS)
    if not counts:
        raise ValueError("at least one tool count is required")
    if any(count < 1 for count in counts):
        raise ValueError("tool counts must be positive integers")

    results = [
        _evaluate_catalog(count, seed=seed, max_queries=max_queries)
        for count in counts
    ]
    return {
        "benchmark": "toolsonar-routing",
        "seed": seed,
        "soup_threshold": SOUP_THRESHOLD,
        "results": results,
    }


def format_json(report: dict[str, Any]) -> str:
    """Serialize a benchmark report as deterministic pretty-printed JSON."""
    return json.dumps(report, indent=2, sort_keys=True)


def format_markdown(report: dict[str, Any]) -> str:
    """Render a benchmark report as a Markdown summary table."""
    lines = [
        "# ToolSonar Routing Benchmark",
        "",
        (
            f"Deterministic offline synthetic benchmark (seed {report['seed']}, "
            f"soup threshold {report['soup_threshold']})."
        ),
        "",
        "| Tools | Queries | Top-1 | Top-3 | MRR | Soup FPR | p95 Latency (ms) |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in report["results"]:
        lines.append(
            "| {tool_count} | {query_count} | {top1:.2%} | {top3:.2%} | {mrr:.4f} | "
            "{fpr:.2%} | {p95:.4f} |".format(
                tool_count=row["tool_count"],
                query_count=row["query_count"],
                top1=row["top1_accuracy"],
                top3=row["top3_accuracy"],
                mrr=row["mrr"],
                fpr=row["soup_false_positive_rate"],
                p95=row["p95_latency_ms"],
            )
        )
    return "\n".join(lines)


def _parse_tool_counts(raw: str) -> list[int]:
    try:
        counts = [int(part.strip()) for part in raw.split(",") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "--tool-counts must be comma-separated positive integers"
        ) from exc
    if not counts or any(count < 1 for count in counts):
        raise argparse.ArgumentTypeError(
            "--tool-counts must be comma-separated positive integers"
        )
    return counts


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the benchmark harness."""
    parser = argparse.ArgumentParser(
        description="Run ToolSonar's offline routing and latency benchmark."
    )
    parser.add_argument(
        "--tool-counts",
        type=_parse_tool_counts,
        default=list(DEFAULT_TOOL_COUNTS),
        help="Comma-separated synthetic catalog sizes (default: 10,50,200).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Deterministic synthetic dataset seed (default: 42).",
    )
    parser.add_argument(
        "--queries",
        type=int,
        default=DEFAULT_MAX_QUERIES,
        help="Maximum routing queries per catalog (default: 25).",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Report output format (default: markdown).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Shortcut for --format json.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the report to.",
    )
    args = parser.parse_args(argv)

    report = run_benchmark(
        tool_counts=args.tool_counts,
        seed=args.seed,
        max_queries=args.queries,
    )
    output_format = "json" if args.json else args.format
    rendered = format_json(report) if output_format == "json" else format_markdown(report)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")

    sys.stdout.write(rendered + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
