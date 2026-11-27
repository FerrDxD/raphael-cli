"""Unit tests for the screenplay exporter plugin.

Mocks JSON-RPC by calling ``handle_request`` directly with serialized request
strings. Covers handshake, fountain export, token validation, ping/shutdown.
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import pytest

# Make `screenplay` package importable when run directly from the plugin dir.
_PLUGIN_ROOT = Path(__file__).resolve().parents[1]
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from screenplay.exporter import handle_request  # noqa: E402


def _rpc(method: str, params: dict | None = None, rid: int = 1) -> str:
    return json.dumps(
        {"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}
    )


def _parse(response: str) -> dict:
    return json.loads(response)


def test_initialize_returns_capabilities() -> None:
    resp = _parse(handle_request(_rpc("initialize", rid=1)))
    assert resp["jsonrpc"] == "2.0"
    assert resp["id"] == 1
    assert "error" not in resp
    assert resp["result"]["capabilities"] == ["exporter.screenplay_fountain"]


def test_ping() -> None:
    resp = _parse(handle_request(_rpc("ping", rid=2)))
    assert resp["result"] == {"ok": True}


def test_shutdown() -> None:
    resp = _parse(handle_request(_rpc("shutdown", rid=3)))
    assert resp["result"] == {}


def test_unknown_method() -> None:
    resp = _parse(handle_request(_rpc("foo.bar", rid=4)))
    assert resp["error"]["code"] == -32601


def test_export_rejects_missing_token() -> None:
    resp = _parse(
        handle_request(
            _rpc(
                "exporter.screenplay_fountain",
                {"note": {"title": "T", "body": "Hello"}},
                rid=5,
            )
        )
    )
    assert resp["error"]["code"] == -32600


def test_export_rejects_empty_token() -> None:
    resp = _parse(
        handle_request(
            _rpc(
                "exporter.screenplay_fountain",
                {"_token": "", "note": {"title": "T", "body": "Hello"}},
                rid=6,
            )
        )
    )
    assert resp["error"]["code"] == -32600


def test_export_fountain_roundtrip() -> None:
    note = {
        "id": "n1",
        "title": "My Screenplay",
        "body": (
            "EXT. CITY STREET - NIGHT\n"
            "Rain falls on the pavement.\n"
            "\n"
            "JOHN\n"
            "Look at that.\n"
        ),
    }
    resp = _parse(
        handle_request(
            _rpc(
                "exporter.screenplay_fountain",
                {"_token": "abc-123", "note": note, "format": "fountain"},
                rid=7,
            )
        )
    )
    assert "error" not in resp
    result = resp["result"]
    assert result["mime_type"] == "text/x-fountain"
    assert result["filename"] == "screenplay.fountain"
    decoded = base64.b64decode(result["content_base64"]).decode("utf-8")
    assert "EXT. CITY STREET - NIGHT" in decoded
    assert "JOHN" in decoded
    assert "Look at that." in decoded


def test_export_unsupported_format() -> None:
    resp = _parse(
        handle_request(
            _rpc(
                "exporter.screenplay_fountain",
                {"_token": "abc", "note": {"title": "T", "body": "Hello"}, "format": "pdf"},
                rid=8,
            )
        )
    )
    assert resp["error"]["code"] == -32602
