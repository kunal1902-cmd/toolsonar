"""Unit tests for the Cursor/Claude Desktop mcpServers config reader plugin."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from toolsonar.engine import generate_snapshot
from toolsonar.readers.mcp_servers_config_reader import read_mcp_config


def test_reads_cursor_config_with_inline_tools(tmp_path: Path) -> None:
    config = {
        "mcpServers": {
            "docs-server": {
                "command": "python",
                "args": ["server.py"],
                "env": {"API_TOKEN": "synthetic-secret-token-value"},
                "version": "2.3.0",
                "tools": [
                    {
                        "name": "search_docs",
                        "description": "Search documentation pages by keyword.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                        },
                    }
                ],
            }
        }
    }
    path = tmp_path / "cursor_mcp.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = read_mcp_config(path)

    assert snapshot["server_name"] == "docs-server"
    assert snapshot["version"] == "2.3.0"
    assert len(snapshot["tools"]) == 1
    assert snapshot["tools"][0]["name"] == "search_docs"
    assert snapshot["tools"][0]["description"] == "Search documentation pages by keyword."
    assert "synthetic-secret-token-value" not in json.dumps(snapshot)


def test_claude_desktop_config_without_inline_tools_gets_placeholder(tmp_path: Path) -> None:
    config = {
        "mcpServers": {
            "filesystem": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem"],
                "env": {"PRIVATE_KEY": "synthetic-env-secret"},
            }
        }
    }
    path = tmp_path / "claude_desktop_config.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = read_mcp_config(path)

    assert snapshot["server_name"] == "filesystem"
    assert len(snapshot["tools"]) == 1
    placeholder = snapshot["tools"][0]
    assert "filesystem" in placeholder["name"]
    assert placeholder["inputSchema"] == {"type": "object", "properties": {}}
    serialized = json.dumps(snapshot)
    assert "synthetic-env-secret" not in serialized
    assert "PRIVATE_KEY" not in serialized


def test_multiple_servers_are_normalized(tmp_path: Path) -> None:
    config = {
        "mcpServers": {
            "alpha": {"command": "alpha-server"},
            "beta": {
                "command": "beta-server",
                "tools": [{"name": "beta_tool", "description": "Beta tool"}],
            },
        }
    }
    path = tmp_path / "multi.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = read_mcp_config(path)

    assert snapshot["server_name"] == "mcpServers"
    names = {tool["name"] for tool in snapshot["tools"]}
    assert names == {"alpha_server", "beta_tool"}


def test_generate_snapshot_auto_discovers_reader(tmp_path: Path) -> None:
    config = {
        "mcpServers": {
            "notes": {
                "command": "notes-server",
                "tools": [{"name": "create_note", "description": "Create a note."}],
            }
        }
    }
    path = tmp_path / "claude_mcp.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = generate_snapshot(path)

    assert snapshot["server_name"] == "notes"
    assert snapshot["tools"][0]["name"] == "create_note"
    assert snapshot["tools"][0]["inputSchema"] == {"type": "object", "properties": {}}


@pytest.mark.parametrize(
    "payload",
    [
        {"tools": [{"name": "not_config"}]},
        {"servers": {"vs_code": {"command": "server"}}},
        [{"name": "list_payload"}],
        {"unrelated": {"value": 1}},
    ],
)
def test_rejects_non_mcp_servers_json(tmp_path: Path, payload: object) -> None:
    path = tmp_path / "other.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="mcpServers"):
        read_mcp_config(path)
