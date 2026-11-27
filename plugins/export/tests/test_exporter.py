"""Unit tests for the export-plugins exporter (M3-07).

These tests exercise the JSON-RPC 2.0 stdio boundary without spawning a real
subprocess, mirroring tests/test_plugins.py (no subprocess) rather than
tests/test_plugin_integration.py (live subprocess).

Coverage:
  * initialize handshake advertises exporter.export_bibtex
  * missing/empty _token is rejected
  * bibtex / latex / html export each return a valid ExportResult
  * base64 payload round-trips to the expected format
  * correct MIME type and filename per format
  * unknown method returns a method-not-found error
  * ping and shutdown respond correctly
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import pytest

# Make the sibling package `export_plugins` importable when run directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from export_plugins.exporter import handle_request  # noqa: E402


def _rpc(method: str, params: dict | None = None, rid: int = 1) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})


def _call(method: str, params: dict | None = None, rid: int = 1) -> dict:
    return json.loads(handle_request(_rpc(method, params, rid)))


# ---------------------------------------------------------------------------
# Handshake
# ---------------------------------------------------------------------------


def test_initialize_advertises_exporter_capability() -> None:
    resp = _call("initialize")
    assert resp["jsonrpc"] == "2.0"
    assert resp.get("error") is None
    assert "exporter.export_bibtex" in resp["result"]["capabilities"]


def test_ping_responds_ok() -> None:
    resp = _call("ping")
    assert resp["result"] == {"ok": True}


def test_shutdown_responds_empty() -> None:
    resp = _call("shutdown")
    assert resp["result"] == {}


# ---------------------------------------------------------------------------
# Token enforcement
# ---------------------------------------------------------------------------


def test_export_rejects_missing_token() -> None:
    note = {"id": "n1", "title": "Judul", "body": "isi catatan", "tags": []}
    resp = _call("exporter.export_bibtex", {"note": note, "format": "bibtex", "_token": ""})
    assert resp["error"] is not None
    assert "token" in resp["error"]["message"].lower()


def test_export_rejects_absent_token() -> None:
    note = {"id": "n1", "title": "Judul", "body": "isi catatan", "tags": []}
    resp = _call("exporter.export_bibtex", {"note": note, "format": "bibtex"})
    assert resp["error"] is not None
    assert "token" in resp["error"]["message"].lower()


# ---------------------------------------------------------------------------
# Export: bibtex / latex / html
# ---------------------------------------------------------------------------


NOTE = {
    "id": "n-42",
    "title": "Contoh Judul & Catatan",
    "body": "Ini isi catatan dengan ~simbol~ dan %persen%.",
    "tags": ["rapid", "export"],
    "created_at": "2026-11-27T10:00:00+00:00",
}


def _decode(result: dict) -> str:
    return base64.b64decode(result["content_base64"]).decode("utf-8")


def test_bibtex_export() -> None:
    resp = _call(
        "exporter.export_bibtex",
        {"note": NOTE, "format": "bibtex", "_token": "valid-token"},
    )
    assert resp.get("error") is None
    result = resp["result"]
    assert result["mime_type"] == "application/x-bibtex"
    assert result["filename"] == "note.bib"
    content = _decode(result)
    assert "@misc{raphael_n-42," in content
    assert "title = {Contoh Judul & Catatan}," in content
    assert "abstract = {Ini isi catatan dengan ~simbol~ dan %persen%.}," in content


def test_latex_export() -> None:
    resp = _call(
        "exporter.export_bibtex",
        {"note": NOTE, "format": "latex", "_token": "valid-token"},
    )
    assert resp.get("error") is None
    result = resp["result"]
    assert result["mime_type"] == "application/x-latex"
    assert result["filename"] == "note.tex"
    content = _decode(result)
    assert "\\documentclass{article}" in content
    assert "\\title{Contoh Judul \\& Catatan}" in content
    assert "\\end{document}" in content


def test_html_export() -> None:
    resp = _call(
        "exporter.export_bibtex",
        {"note": NOTE, "format": "html", "_token": "valid-token"},
    )
    assert resp.get("error") is None
    result = resp["result"]
    assert result["mime_type"] == "text/html"
    assert result["filename"] == "note.html"
    content = _decode(result)
    assert "<!DOCTYPE html>" in content
    assert "<h1>Contoh Judul &amp; Catatan</h1>" in content
    assert 'data-note-id="n-42"' in content


def test_default_format_is_bibtex() -> None:
    resp = _call(
        "exporter.export_bibtex",
        {"note": NOTE, "_token": "valid-token"},
    )
    assert resp.get("error") is None
    assert resp["result"]["mime_type"] == "application/x-bibtex"


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


def test_unknown_format_returns_error() -> None:
    resp = _call(
        "exporter.export_bibtex",
        {"note": NOTE, "format": "markdown", "_token": "valid-token"},
    )
    assert resp["error"] is not None
    assert "unsupported format" in resp["error"]["message"].lower()


def test_unknown_method_returns_method_not_found() -> None:
    resp = _call("exporter.nonexistent", {"_token": "valid-token"})
    assert resp["error"] is not None
    assert "method not found" in resp["error"]["message"].lower()
    assert resp["error"]["code"] == -32601


def test_invalid_json_returns_none() -> None:
    assert handle_request("not json") is None
