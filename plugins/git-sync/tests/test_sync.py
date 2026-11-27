"""Unit tests for the git-sync plugin.

Covers JSON-RPC handshake, capability token enforcement, and sync
operations (status, push, pull) with mocked subprocess. No real git
binary or network is required.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest import mock

import pytest

# Make the git_sync package importable when run directly: pytest ...
ROOT = Path(__file__).resolve().parents[1]  # plugins/git-sync
sys.path.insert(0, str(ROOT))

from git_sync.sync import handle_request  # noqa: E402


def _rpc(method: str, params: dict | None = None, req_id: str = "t-1") -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}


def _call(line: str) -> dict | None:
    resp = handle_request(line)
    if resp is None:
        return None
    return json.loads(resp)


# ---------------------------------------------------------------------------
# Handshake
# ---------------------------------------------------------------------------


def test_initialize_handshake_returns_capability() -> None:
    resp = _call(json.dumps(_rpc("initialize")))
    assert resp is not None
    assert resp["jsonrpc"] == "2.0"
    assert resp["id"] == "t-1"
    assert resp.get("error") is None
    assert "sync.git_sync" in resp["result"]["capabilities"]


def test_ping_and_shutdown() -> None:
    resp = _call(json.dumps(_rpc("ping")))
    assert resp is not None
    assert resp["result"]["ok"] is True

    resp = _call(json.dumps(_rpc("shutdown")))
    assert resp is not None
    assert resp["result"] == {}


def test_unknown_method() -> None:
    resp = _call(json.dumps(_rpc("not.a.real.method")))
    assert resp is not None
    assert resp.get("error") is not None
    assert resp["error"]["code"] == -32601


# ---------------------------------------------------------------------------
# Token validation
# ---------------------------------------------------------------------------


def test_missing_token_is_rejected() -> None:
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {
                    "vault_state": {"vault_path": "."},
                    "operation": "status",
                    "_token": "",
                },
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is not None
    assert "token" in resp["error"]["message"].lower()


def test_token_missing_key_is_rejected() -> None:
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {"vault_state": {"vault_path": "."}, "operation": "status"},
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is not None
    assert "token" in resp["error"]["message"].lower()


# ---------------------------------------------------------------------------
# Sync operations (subprocess mocked)
# ---------------------------------------------------------------------------


@mock.patch("git_sync.sync.subprocess.run")
def test_status_operation(mock_run: mock.MagicMock) -> None:
    mock_run.return_value = mock.MagicMock(
        returncode=0, stdout=" M note_a.md\n?? note_b.md\n", stderr=""
    )
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {
                    "vault_state": {"vault_path": "/tmp/vault"},
                    "operation": "status",
                    "_token": "valid-token",
                },
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is None
    result = resp["result"]
    assert result["success"] is True
    assert result["synced_count"] == 2
    assert result["conflicts"] == []
    assert result["error"] is None
    assert mock_run.call_args[0][0] == ["git", "status", "--porcelain"]
    # cwd normalizes path separators per platform
    assert str(mock_run.call_args[1]["cwd"]) == str(Path("/tmp/vault"))


@mock.patch("git_sync.sync.subprocess.run")
def test_push_operation(mock_run: mock.MagicMock) -> None:
    # git add, git commit, git push all succeed
    mock_run.return_value = mock.MagicMock(returncode=0, stdout="", stderr="")
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {
                    "vault_state": {"vault_path": "/tmp/vault"},
                    "operation": "push",
                    "_token": "valid-token",
                },
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is None
    result = resp["result"]
    assert result["success"] is True
    assert result["synced_count"] == 1
    assert result["conflicts"] == []
    assert result["error"] is None


@mock.patch("git_sync.sync.subprocess.run")
def test_pull_operation(mock_run: mock.MagicMock) -> None:
    mock_run.return_value = mock.MagicMock(
        returncode=0, stdout="Already up to date.", stderr=""
    )
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {
                    "vault_state": {"vault_path": "/tmp/vault"},
                    "operation": "pull",
                    "_token": "valid-token",
                },
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is None
    result = resp["result"]
    assert result["success"] is True
    assert result["synced_count"] == 1


@mock.patch("git_sync.sync.subprocess.run")
def test_pull_conflict(mock_run: mock.MagicMock) -> None:
    mock_run.return_value = mock.MagicMock(
        returncode=1,
        stdout="CONFLICT (content): Merge conflict in note.md",
        stderr="Automatic merge failed; fix conflicts and commit.",
    )
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {
                    "vault_state": {"vault_path": "/tmp/vault"},
                    "operation": "pull",
                    "_token": "valid-token",
                },
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is None
    result = resp["result"]
    assert result["success"] is False
    assert result["error"] is not None
    assert result["conflicts"]
    assert "note.md" in result["conflicts"][0]


@mock.patch("git_sync.sync.subprocess.run")
def test_resolve_operation(mock_run: mock.MagicMock) -> None:
    mock_run.return_value = mock.MagicMock(returncode=0, stdout="", stderr="")
    resp = _call(
        json.dumps(
            _rpc(
                "sync.git_sync",
                {
                    "vault_state": {"vault_path": "/tmp/vault"},
                    "operation": "resolve",
                    "_token": "valid-token",
                },
            )
        )
    )
    assert resp is not None
    assert resp.get("error") is None
    result = resp["result"]
    assert result["success"] is True
    # resolve is a no-op in MVP; no git invoked
    mock_run.assert_not_called()


def test_sync_result_json_serializable() -> None:
    """Confirm SyncResult-shaped dict round-trips through JSON."""
    result = {
        "success": True,
        "synced_count": 3,
        "conflicts": [],
        "error": None,
    }
    payload = json.dumps(result)
    assert json.loads(payload) == result
