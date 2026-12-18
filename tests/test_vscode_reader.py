"""Unit tests for the VS Code .vscode/mcp.json reader plugin."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from toolsonar.engine import generate_snapshot
from toolsonar.readers.vscode_reader import read_mcp_config


def test_reads_vscode_config_with_inline_tools(tmp_path: Path) -> None:
    config = {
        "servers": {
            "workspace-tools": {
                "type": "stdio",
                "command": "python",
                "args": ["workspace_server.py"],
                "env": {"ACCESS_TOKEN": "synthetic-access-token"},
                "version": "1.4.0",
                "tools": [
                    {
                        "name": "list_tasks",
                        "description": "List tasks in the current workspace.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"status": {"type": "string"}},
                        },
                    }
                ],
            }
        }
    }
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = read_mcp_config(path)

    assert snapshot["server_name"] == "workspace-tools"
    assert snapshot["version"] == "1.4.0"
    assert len(snapshot["tools"]) == 1
    assert snapshot["tools"][0]["name"] == "list_tasks"
    assert snapshot["tools"][0]["description"] == "List tasks in the current workspace."
    assert "synthetic-access-token" not in json.dumps(snapshot)


def test_vscode_config_without_inline_tools_gets_placeholder(tmp_path: Path) -> None:
    config = {
        "servers": {
            "remote-docs": {
                "type": "http",
                "url": "http://localhost:3000/mcp",
                "env": {"SECRET": "synthetic-env-secret"},
            }
        }
    }
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = read_mcp_config(path)

    assert snapshot["server_name"] == "remote-docs"
    assert len(snapshot["tools"]) == 1
    placeholder = snapshot["tools"][0]
    assert "remote-docs" in placeholder["name"]
    assert placeholder["inputSchema"] == {"type": "object", "properties": {}}
    serialized = json.dumps(snapshot)
    assert "synthetic-env-secret" not in serialized
    assert "http://localhost:3000/mcp" not in serialized


def test_vscode_config_with_multiple_servers(tmp_path: Path) -> None:
    config = {
        "servers": {
            "git": {"command": "git-mcp"},
            "issues": {
                "command": "issues-mcp",
                "tools": [{"name": "open_issue", "description": "Open an issue"}],
            },
        }
    }
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = read_mcp_config(path)

    assert snapshot["server_name"] == "vscode-mcp"
    assert {tool["name"] for tool in snapshot["tools"]} == {"git_server", "open_issue"}


def test_generate_snapshot_auto_discovers_vscode_reader(tmp_path: Path) -> None:
    config = {
        "servers": {
            "repo": {
                "command": "repo-server",
                "tools": [{"name": "search_repo", "description": "Search the repo."}],
            }
        }
    }
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    snapshot = generate_snapshot(path)

    assert snapshot["server_name"] == "repo"
    assert snapshot["tools"][0]["name"] == "search_repo"
    assert snapshot["tools"][0]["inputSchema"] == {"type": "object", "properties": {}}


@pytest.mark.parametrize(
    "payload",
    [
        {"tools": [{"name": "not_vscode"}]},
        {"mcpServers": {"cursor": {"command": "cursor-server"}}},
        {"servers": [{"name": "invalid_list"}]},
        {"unrelated": {}},
        [{"name": "list_payload"}],
    ],
)
def test_rejects_non_vscode_config(tmp_path: Path, payload: object) -> None:
    path = tmp_path / "other.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="servers"):
        read_mcp_config(path)
