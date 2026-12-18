"""Deterministic synthetic MCP catalogs and routing queries for benchmarks.

The generator uses fixed word lists and arithmetic indexing so every run with
the same seed produces the same tool names, descriptions, and routing queries
without network access or real user data.
"""

from __future__ import annotations

import random
from typing import Any

_SERVERS = ("billing", "support", "analytics", "devops")
_VERBS = (
    "create",
    "fetch",
    "update",
    "delete",
    "search",
    "list",
    "export",
    "archive",
    "approve",
    "cancel",
    "schedule",
    "notify",
    "validate",
    "sync",
    "parse",
    "render",
    "publish",
    "clone",
    "assign",
    "merge",
)
_NOUNS = (
    "invoice",
    "customer",
    "ticket",
    "account",
    "document",
    "project",
    "calendar",
    "message",
    "payment",
    "database",
    "report",
    "workspace",
    "deployment",
    "repository",
    "incident",
    "campaign",
    "ledger",
    "package",
    "pipeline",
    "dashboard",
)


def _tool_spec(index: int, offset: int) -> tuple[str, str, str, str, str]:
    """Build one deterministic tool name, description, and query."""
    verb = _VERBS[(index + offset) % len(_VERBS)]
    noun = _NOUNS[((index + offset) // len(_VERBS)) % len(_NOUNS)]
    server = _SERVERS[index % len(_SERVERS)]
    module = f"module{index:04d}"
    name = f"{server}_{verb}_{noun}_{index:04d}"
    description = (
        f"{verb.capitalize()} the {noun} record for {server} using {module}. "
        f"Deterministic benchmark workflow variant {index:04d} for tool routing tests."
    )
    query = f"{verb} the {noun} record in {module}"
    return name, description, query, server, module


def _specs(tool_count: int, seed: int) -> list[tuple[str, str, str, str, str]]:
    if tool_count < 1:
        raise ValueError("tool_count must be a positive integer")
    offset = random.Random(seed).randrange(len(_VERBS))
    return [_tool_spec(index, offset) for index in range(tool_count)]


def generate_catalog(tool_count: int, seed: int = 42) -> dict[str, Any]:
    """Generate a deterministic multi-server MCP snapshot catalog."""
    tools: list[dict[str, Any]] = []
    for name, description, _query, server, _module in _specs(tool_count, seed):
        tools.append(
            {
                "name": name,
                "description": description,
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "identifier": {
                            "type": "string",
                            "description": f"Identifier for {name}.",
                        }
                    },
                    "required": ["identifier"],
                },
                "x-benchmark-server": server,
            }
        )
    return {
        "server_name": "benchmark-multi-server",
        "version": "1.0.0",
        "tools": tools,
    }


def generate_queries(
    tool_count: int,
    seed: int = 42,
    max_queries: int = 25,
) -> list[dict[str, str]]:
    """Generate deterministic routing queries with known expected tools."""
    if max_queries < 1:
        raise ValueError("max_queries must be a positive integer")
    specs = _specs(tool_count, seed)
    if len(specs) <= max_queries:
        selected = specs
    else:
        step = len(specs) / max_queries
        selected = [specs[int(i * step)] for i in range(max_queries)]
    return [
        {"query": query, "expected_tool": name}
        for name, _description, query, _server, _module in selected
    ]


def generate_dataset(
    tool_count: int,
    seed: int = 42,
    max_queries: int = 25,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Generate a snapshot catalog and matching routing queries."""
    return (
        generate_catalog(tool_count, seed=seed),
        generate_queries(tool_count, seed=seed, max_queries=max_queries),
    )
