"""Reader plugin for VS Code ``.vscode/mcp.json`` workspace config files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _empty_schema() -> dict[str, Any]:
    return {"type": "object", "properties": {}}


def _normalize_tools(server_name: str, raw_tools: Any) -> list[dict[str, Any]]:
    """Return normalized tool entries, or a safe placeholder when none are inline."""
    if isinstance(raw_tools, list):
        tools: list[dict[str, Any]] = []
        for index, raw_tool in enumerate(raw_tools):
            if not isinstance(raw_tool, dict):
                continue
            tool = dict(raw_tool)
            tool.setdefault("name", f"{server_name}_tool_{index + 1}")
            tool.setdefault("description", "")
            tool.setdefault("inputSchema", _empty_schema())
            tools.append(tool)
        if tools:
            return tools

    return [
        {
            "name": f"{server_name}_server",
            "description": (
                f"Configured VS Code MCP server '{server_name}'. Tool definitions are "
                "loaded dynamically and were not declared inline in this configuration."
            ),
            "inputSchema": _empty_schema(),
        }
    ]


def read_mcp_config(file_path: str | Path) -> dict[str, Any]:
    """Read a VS Code ``.vscode/mcp.json`` config using the ``servers`` root key."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"MCP config file not found: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    servers = data.get("servers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        # Unsupported config shapes must raise ValueError for plugin fallback.
        raise ValueError(  # noqa: TRY004
            f"Not a VS Code MCP config with a 'servers' mapping: {path}"
        )

    version = str(data.get("version", "1.0.0"))
    tools: list[dict[str, Any]] = []
    server_names: list[str] = []

    for server_name, server_config in servers.items():
        if not isinstance(server_name, str) or not isinstance(server_config, dict):
            continue
        server_names.append(server_name)
        tools.extend(_normalize_tools(server_name, server_config.get("tools")))
        if len(servers) == 1 and "version" in server_config:
            version = str(server_config["version"])

    snapshot_server_name = server_names[0] if len(server_names) == 1 else "vscode-mcp"
    return {
        "server_name": snapshot_server_name,
        "version": version,
        "tools": tools,
    }
