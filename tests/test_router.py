"""Router tests (M0 milestone): contextual matching, fusion, delegation.

Tests use mocked PluginHost and Raphael service — no real subprocesses.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from raphael.brain.contracts import AppraiseResponse
from raphael.brain.router import AgentRouter, RouteDecision
from raphael.models import Note


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _note(note_id: str, body: str, source: str | None = None, tags: list[str] | None = None) -> Note:
    return Note(
        id=note_id,
        title="T",
        body=body,
        category="inbox",
        tags=tags or [],
        entities=[],
        source=source,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        content_hash="abc",
    )


def _mock_service() -> MagicMock:
    svc = MagicMock()
    svc.settings.vault_dir = "/home/user/.raphael/vault"
    svc.settings.db_path = "/home/user/.raphael/raphael.db"

    # LLM unavailable by default (forces heuristic fallback)
    svc.llm = MagicMock()
    svc.llm.local_available.return_value = False

    # Core agents
    svc.appraiser.appraise.return_value = MagicMock(
        title="Core Title",
        summary="Core summary",
        tags=["core-tag"],
        entities=["core-entity"],
        category="projects",
        key_points=["core point"],
        engine="heuristic",
    )
    svc.retriever.search.return_value = []
    svc.synthesizer.synthesize.return_value = MagicMock(
        title="Core Synthesis",
        markdown="# Core\n\ncontent",
        sources=["n1"],
        engine="heuristic",
    )
    svc.separator.split.return_value = MagicMock(
        goal="g",
        tasks=[MagicMock(title="t1", detail="d", priority="medium", estimate="30m")],
        engine="heuristic",
    )
    svc.db.get_note.return_value = None
    return svc


def _mock_plugin_host() -> MagicMock:
    host = MagicMock()
    host.list_plugins.return_value = []
    host.get.return_value = None
    return host


# ---------------------------------------------------------------------------
# RouteDecision
# ---------------------------------------------------------------------------


def test_route_decision_defaults() -> None:
    d = RouteDecision(used_plugin=False)
    assert d.used_plugin is False
    assert d.engine == "heuristic"
    assert d.reason == ""


# ---------------------------------------------------------------------------
# Citation matching
# ---------------------------------------------------------------------------


def test_matches_citation_detects_patterns() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    assert router._matches_citation("See [1] for details") is True
    assert router._matches_citation("Doe et al. (2023)") is True
    assert router._matches_citation("APA style citation") is True
    assert router._matches_citation("doi:10.1234/xyz") is True
    assert router._matches_citation("No citation here") is False


# ---------------------------------------------------------------------------
# Fusion
# ---------------------------------------------------------------------------


def test_fuse_results_dedupes_by_note_id() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    core = [
        {"note_id": "n1", "title": "A", "score": 0.9, "source": "core"},
        {"note_id": "n2", "title": "B", "score": 0.8, "source": "core"},
    ]
    plugin = [
        {"note_id": "n2", "title": "B", "score": 0.95, "source": "plugin"},
        {"note_id": "n3", "title": "C", "score": 0.7, "source": "plugin"},
    ]
    fused = router._fuse_results(core, plugin)
    ids = {h["note_id"] for h in fused}
    assert ids == {"n1", "n2", "n3"}
    # n2 should keep the first occurrence (core) since dedup is first-wins
    n2 = [h for h in fused if h["note_id"] == "n2"][0]
    assert n2["source"] == "core"


# ---------------------------------------------------------------------------
# Appraisal: fallback to core when no plugins
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_appraise_falls_back_to_core_when_no_plugins() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    note = _note("n1", "isi catatan uji")
    result, decision = await router.appraise(note)

    assert decision.used_plugin is False
    assert decision.engine == "heuristic"
    assert result.title == "Core Title"


# ---------------------------------------------------------------------------
# Appraisal: contextual plugin match
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_appraise_uses_contextual_plugin() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()

    # Mock a plugin process
    proc = MagicMock()
    proc.manifest.capabilities = {"appraiser": "zotero_appraiser"}
    proc.manifest.permissions = {}
    proc.manifest.resources = {}
    proc.token_manager.sign.return_value = "signed-token"
    host.get.return_value = proc
    host.list_plugins.return_value = ["zotero"]

    router = AgentRouter(svc, host)

    # Mock the plugin call to return a canned response
    canned = AppraiseResponse(
        title="Plugin Title",
        summary="Plugin summary",
        tags=["zotero-tag"],
        entities=["zotero-entity"],
        category="references",
        key_points=["plugin point"],
        engine="plugin:zotero_appraiser",
    )
    router._call_plugin_appraiser = AsyncMock(return_value=canned)  # type: ignore[method-assign]

    note = _note("n1", "isi catatan", source="zotero://item/123")
    result, decision = await router.appraise(note)

    assert decision.used_plugin is True
    assert decision.plugin_name == "zotero"
    assert result.title == "Plugin Title"


# ---------------------------------------------------------------------------
# Retrieval: core returns hits
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieve_uses_core_by_default() -> None:
    svc = _mock_service()
    svc.retriever.search.return_value = [
        MagicMock(note_id="n1", title="Hit 1", score=0.9, snippet="snip", match="keyword")
    ]
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    hits, decision = await router.retrieve("query")

    assert decision.used_plugin is False
    assert len(hits) == 1
    assert hits[0]["note_id"] == "n1"


# ---------------------------------------------------------------------------
# Split: core delegation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_split_uses_core_by_default() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    result, decision = await router.split("tugas satu; tugas dua", goal="selesaikan")

    assert decision.used_plugin is False
    assert result["goal"] == "g"
    assert len(result["tasks"]) == 1


# ---------------------------------------------------------------------------
# Synthesize: core delegation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_synthesize_uses_core_by_default() -> None:
    svc = _mock_service()
    svc.db.get_note.return_value = _note("n1", "isi catatan")
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    result, decision = await router.synthesize(["n1"])

    assert decision.used_plugin is False
    assert result["title"] == "Core Synthesis"
    assert result["sources"] == ["n1"]


# ---------------------------------------------------------------------------
# Worker delegation: no plugin → False
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delegate_worker_no_plugin_returns_false() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()
    router = AgentRouter(svc, host)

    success, error = await router.delegate_worker("APPRAISE", {"note_id": "n1"})
    assert success is False
    assert error is not None


# ---------------------------------------------------------------------------
# Explicit plugin flag raises PluginNotFoundError
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_appraise_explicit_plugin_not_found_raises() -> None:
    svc = _mock_service()
    host = _mock_plugin_host()
    host.get.return_value = None
    router = AgentRouter(svc, host)

    note = _note("n1", "isi")
    with pytest.raises(Exception):
        await router.appraise(note, preferred_plugin="nonexistent")

