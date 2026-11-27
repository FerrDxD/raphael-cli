"""Plugin subsystem tests (M0 milestone): tokens, contracts, sandbox, host.

These tests exercise the plugin security boundary without spawning real
subprocesses. Integration tests for subprocess spawn/live plugin execution
live in tests/test_plugin_integration.py (requires a plugin binary).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from raphael.brain.contracts import (
    AppraiseRequest,
    AppraiseResponse,
    CapabilityDeclaration,
    CapabilityToken,
    JSONRPCRequest,
    JSONRPCResponse,
    PluginManifest,
    RetrieveRequest,
    RetrieveResponse,
    SplitRequest,
    SplitResponse,
    SynthesizeRequest,
    SynthesizeResponse,
    capability_schema,
)
from raphael.plugins.tokens import CapabilityTokenManager, SigningKeys
from raphael.sandbox import SandboxManager


# ---------------------------------------------------------------------------
# CapabilityToken: issue / sign / verify round-trip
# ---------------------------------------------------------------------------


def test_token_issue_and_verify_roundtrip() -> None:
    keys = SigningKeys.generate()
    mgr = CapabilityTokenManager(keys, ttl_seconds=3600)

    token = mgr.issue(
        plugin_name="zotero",
        capability="retriever",
        capability_name="zotero_retriever",
        permissions={"filesystem_read": ["~/.zotero/"]},
        resources={"memory_mb": 256},
        vault_path="/home/user/.raphael/vault",
        db_path="/home/user/.raphael/raphael.db",
    )
    signed = mgr.sign(token)
    verified = mgr.verify(signed)

    assert verified.plugin_name == "zotero"
    assert verified.capability == "retriever"
    assert verified.capability_name == "zotero_retriever"
    assert verified.nonce == token.nonce
    assert verified.iat == token.iat
    assert verified.exp == token.exp


def test_token_expiry_is_rejected() -> None:
    keys = SigningKeys.generate()
    mgr = CapabilityTokenManager(keys, ttl_seconds=-1)  # already expired

    token = mgr.issue(
        plugin_name="x",
        capability="appraiser",
        capability_name="x_appraiser",
        permissions={},
        resources={},
        vault_path="/vault",
        db_path="/db",
    )
    signed = mgr.sign(token)

    with pytest.raises(ValueError, match="expired"):
        mgr.verify(signed)


def test_token_tampering_is_rejected() -> None:
    keys = SigningKeys.generate()
    mgr = CapabilityTokenManager(keys)

    token = mgr.issue(
        plugin_name="x",
        capability="appraiser",
        capability_name="x_appraiser",
        permissions={},
        resources={},
        vault_path="/vault",
        db_path="/db",
    )
    signed = mgr.sign(token)

    # Corrupt the signature segment
    parts = signed.split(".")
    parts[2] = "AAAA"
    corrupted = ".".join(parts)

    with pytest.raises(ValueError, match="signature invalid"):
        mgr.verify(corrupted)


def test_token_malformed_is_rejected() -> None:
    keys = SigningKeys.generate()
    mgr = CapabilityTokenManager(keys)

    with pytest.raises(ValueError, match="malformed"):
        mgr.verify("not-a-jwt")
    with pytest.raises(ValueError, match="malformed"):
        mgr.verify("a.b")


# ---------------------------------------------------------------------------
# PluginManifest validation against JSON Schema
# ---------------------------------------------------------------------------


def test_valid_manifest_passes_schema() -> None:
    schema_path = Path(__file__).resolve().parent.parent / "pdk" / "raphael-plugin-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft7Validator(schema)

    valid = {
        "plugin": {
            "name": "zotero",
            "version": "1.0.0",
            "description": "Zotero integration",
            "author": "RAPHAEL Team",
            "license": "MIT",
            "raphael_version": ">=0.4.0,<1.0.0",
            "protocol_version": "1.0.0",
        },
        "capabilities": {
            "retriever": "zotero_retriever",
            "exporter": "bibtex_exporter",
        },
        "permissions": {
            "filesystem_read": ["~/.zotero/"],
            "filesystem_write": ["~/.raphael/vault/references/zotero/"],
        },
        "resources": {
            "cpu_percent": 25,
            "memory_mb": 256,
        },
    }
    errors = list(validator.iter_errors(valid))
    assert errors == []


def test_invalid_manifest_name_fails_schema() -> None:
    schema_path = Path(__file__).resolve().parent.parent / "pdk" / "raphael-plugin-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft7Validator(schema)

    invalid = {
        "plugin": {
            "name": "Zotero",  # uppercase — violates kebab-case pattern
            "version": "1.0.0",
            "description": "x",
            "author": "y",
            "license": "MIT",
            "raphael_version": ">=0.4.0",
            "protocol_version": "1.0.0",
        },
        "capabilities": {"retriever": "zotero_retriever"},
    }
    errors = list(validator.iter_errors(invalid))
    assert len(errors) >= 1


# ---------------------------------------------------------------------------
# Contract model validation
# ---------------------------------------------------------------------------


def test_appraise_request_validates() -> None:
    req = AppraiseRequest(
        note={
            "id": "n1",
            "title": "T",
            "body": "isi catatan",
            "category": "inbox",
            "tags": ["a", "b"],
            "entities": [],
        },
        hint=None,
    )
    assert req.note.id == "n1"
    assert req.hint is None


def test_appraise_response_validates() -> None:
    resp = AppraiseResponse(
        title="Judul",
        summary="Ringkasan.",
        tags=["tag-satu"],
        entities=["shibuya"],
        category="projects",
        key_points=["poin 1"],
        engine="plugin:zotero_appraiser",
    )
    assert resp.engine == "plugin:zotero_appraiser"
    assert len(resp.tags) <= 6


def test_retrieve_request_and_response() -> None:
    req = RetrieveRequest(query="apa itu", limit=5)
    assert req.limit == 5

    resp = RetrieveResponse(
        hits=[
            {
                "note_id": "n1",
                "title": "Judul 1",
                "score": 0.9,
                "match_snippet": "snippet",
                "source": "plugin:zotero_retriever",
            }
        ]
    )
    assert len(resp.hits) == 1
    assert resp.hits[0].source == "plugin:zotero_retriever"


def test_split_and_synthesize_contracts() -> None:
    split_req = SplitRequest(text="tugas satu; tugas dua", goal="selesaikan")
    assert split_req.goal == "selesaikan"

    split_resp = SplitResponse(
        goal="selesaikan",
        tasks=[
            {"title": "tugas satu", "priority": "high", "estimate": "30m"},
            {"title": "tugas dua", "priority": "low"},
        ],
        engine="heuristic",
    )
    assert len(split_resp.tasks) == 2

    synth_resp = SynthesizeResponse(
        title="Hasil Sintesis",
        markdown="# Isi\n\nkonten",
        sources=["n1", "n2"],
        engine="plugin:academic_cite_apa",
    )
    assert synth_resp.engine == "plugin:academic_cite_apa"


# ---------------------------------------------------------------------------
# JSON-RPC envelope
# ---------------------------------------------------------------------------


def test_jsonrpc_request_and_response() -> None:
    req = JSONRPCRequest(id=1, method="appraise.zotero_appraiser", params={"q": "x"})
    assert req.jsonrpc == "2.0"
    assert req.id == 1

    resp = JSONRPCResponse(id=1, result={"ok": True})
    assert resp.error is None

    err_resp = JSONRPCResponse(id=1, error={"code": -32600, "message": "bad request"})
    assert err_resp.error is not None


# ---------------------------------------------------------------------------
# Capability schema lookup
# ---------------------------------------------------------------------------


def test_capability_schema_returns_dict() -> None:
    schema = capability_schema("appraiser")
    assert "properties" in schema
    assert schema["properties"]["title"]["maxLength"] == 90

    with pytest.raises(ValueError, match="unknown capability"):
        capability_schema("nonexistent")


# ---------------------------------------------------------------------------
# SandboxManager: progressive, never crashes
# ---------------------------------------------------------------------------


def test_sandbox_apply_returns_result() -> None:
    manifest = PluginManifest(
        name="test-plugin",
        version="0.1.0",
        description="test",
        author="t",
        license="MIT",
        raphael_version=">=0.4.0",
        protocol_version="1.0.0",
        capabilities={"appraiser": "test_appraiser"},
    )
    result = SandboxManager().apply(manifest, pid=os.getpid())
    assert isinstance(result.applied, list)
    assert isinstance(result.skipped, list)
    assert isinstance(result.errors, list)
    # Should never raise, even on unsupported platform
