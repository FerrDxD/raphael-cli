"""Unit tests for the academic-cite synthesizer plugin.

Tests the JSON-RPC 2.0 interface over stdio without spawning a real
subprocess: calls ``handle_request`` directly with serialized requests.
Covers handshake, token validation, APA vs IEEE output, and method-not-found.
"""

from __future__ import annotations

import json

from academic_cite.synthesizer import handle_request


def _rpc(method: str, params: dict | None = None, rid: int = 1) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})


def _parse(response: str) -> dict:
    return json.loads(response)


NOTES = [
    {
        "id": "note-1",
        "title": "The psychology of memory",
        "body": "Memory encodes, stores, and retrieves information.",
        "source": "RAPHAEL vault",
        "created_at": "2026-01-15T00:00:00",
    },
    {
        "id": "note-2",
        "title": "Attention and cognition",
        "body": "Selective attention filters sensory input.",
        "source": "journal of cognition",
        "created_at": "2025-03-10T00:00:00",
    },
]


def test_initialize_handshake_returns_both_capabilities() -> None:
    resp = _parse(handle_request(_rpc("initialize")))
    assert resp["jsonrpc"] == "2.0"
    assert resp["id"] == 1
    assert "error" not in resp
    caps = resp["result"]["capabilities"]
    assert "synthesizer.academic_cite_apa" in caps
    assert "synthesizer.academic_cite_ieee" in caps


def test_synthesize_apa_requires_token() -> None:
    # missing token
    resp = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_apa",
                {"notes": NOTES, "title": "Synthesis"},
            )
        )
    )
    assert resp["error"]["code"] == -32600
    assert "token" in resp["error"]["message"].lower()

    # empty token
    resp = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_apa",
                {"_token": "", "notes": NOTES, "title": "Synthesis"},
            )
        )
    )
    assert resp["error"]["code"] == -32600


def test_synthesize_ieee_requires_token() -> None:
    resp = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_ieee",
                {"notes": NOTES, "title": "Synthesis"},
            )
        )
    )
    assert resp["error"]["code"] == -32600
    assert "token" in resp["error"]["message"].lower()


def test_synthesize_apa_with_token() -> None:
    resp = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_apa",
                {"_token": "valid-token", "notes": NOTES, "title": "Synthesis"},
            )
        )
    )
    assert "error" not in resp
    result = resp["result"]
    assert result["title"] == "Synthesis"
    assert result["engine"] == "plugin:academic_cite_apa"
    assert result["sources"] == ["note-1", "note-2"]
    markdown = result["markdown"]
    assert "# Synthesis" in markdown
    assert "## The psychology of memory" in markdown
    assert "## Attention and cognition" in markdown
    assert "## References" in markdown
    # APA style: includes years in parentheses
    assert "(2026)" in markdown
    assert "(2025)" in markdown


def test_synthesize_ieee_with_token() -> None:
    resp = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_ieee",
                {"_token": "valid-token", "notes": NOTES, "title": "Synthesis"},
            )
        )
    )
    assert "error" not in resp
    result = resp["result"]
    assert result["engine"] == "plugin:academic_cite_ieee"
    markdown = result["markdown"]
    assert "# Synthesis" in markdown
    assert "## References" in markdown
    # IEEE style: numbered brackets [1], [2]
    assert "[1]" in markdown
    assert "[2]" in markdown


def test_apa_and_ieee_differ() -> None:
    apa = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_apa",
                {"_token": "t", "notes": NOTES, "title": "Synthesis"},
            )
        )
    )["result"]["markdown"]
    ieee = _parse(
        handle_request(
            _rpc(
                "synthesize.academic_cite_ieee",
                {"_token": "t", "notes": NOTES, "title": "Synthesis"},
            )
        )
    )["result"]["markdown"]
    assert apa != ieee
    assert "(2026)" in apa and "(2026)" not in ieee
    assert "[1]" in ieee


def test_ping_and_shutdown() -> None:
    ping = _parse(handle_request(_rpc("ping")))
    assert ping["result"] == {"ok": True}

    shutdown = _parse(handle_request(_rpc("shutdown")))
    assert shutdown["result"] == {}


def test_method_not_found() -> None:
    resp = _parse(handle_request(_rpc("unknown.method")))
    assert resp["error"]["code"] == -32601
    assert "method not found" in resp["error"]["message"]
