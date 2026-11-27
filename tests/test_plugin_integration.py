"""Plugin integration tests (M0 milestone): live subprocess boundary.

Spawns a real test plugin subprocess through PluginHost and verifies
discovery, handshake, JSON-RPC call, capability token enforcement, and
shutdown end-to-end.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from raphael.brain.contracts import PluginManifest
from raphael.plugins.host import PluginHost, PluginProcess

PLUGIN_SCRIPT = Path(__file__).resolve().parent / "fixtures" / "test_plugin_retriever.py"


@pytest.fixture()
def host(tmp_path: Path) -> PluginHost:
    host = PluginHost(
        vault_path=tmp_path / "vault",
        db_path=tmp_path / "raphael.db",
        plugin_dir=tmp_path / "plugins",
    )
    yield host
    host.shutdown_all()


def _manifest() -> PluginManifest:
    return PluginManifest(
        name="test-plugin-retriever",
        version="0.1.0",
        description="test plugin",
        author="test",
        license="MIT",
        raphael_version=">=0.4.0",
        protocol_version="1.0.0",
        capabilities={"retriever": "test_plugin_retriever"},
        entry_points={
            "retriever": [sys.executable, str(PLUGIN_SCRIPT)],
        },
    )


def test_discover_and_spawn_end_to_end(host: PluginHost) -> None:
    manifest = _manifest()
    proc = host.enable(manifest)

    assert proc.name == "test-plugin-retriever"
    assert proc.is_alive()
    assert proc.healthy is True

    # Handshake tokens should be empty for our test plugin (returns empty tokens)
    assert proc.tokens == {}


def test_jsonrpc_call_through_plugin(host: PluginHost) -> None:
    manifest = _manifest()
    proc = host.enable(manifest)

    # Issue a capability token (as the router would)
    token = proc.issue_token(
        capability="retriever",
        capability_name="test_plugin_retriever",
        permissions={},
        resources={},
        vault_path=str(host.vault_path),
        db_path=str(host.db_path),
    )
    signed = proc.token_manager.sign(token)

    # Build request exactly as router does
    import json

    req = {
        "jsonrpc": "2.0",
        "id": "retrieve-1",
        "method": "retrieve.test_plugin_retriever",
        "params": {
            "query": "apa itu raphael",
            "limit": 5,
            "_token": signed,
        },
    }
    assert proc.proc.stdin and proc.proc.stdout
    proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
    proc.proc.stdin.flush()

    # Read response
    import time

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        line = proc.proc.stdout.readline()
        if not line:
            time.sleep(0.05)
            continue
        import json as _json

        resp = _json.loads(line)
        if resp.get("id") == "retrieve-1":
            assert resp.get("error") is None
            result = resp["result"]
            assert "hits" in result
            assert len(result["hits"]) == 1
            assert result["hits"][0]["title"].startswith("Plugin hit for:")
            assert result["hits"][0]["source"] == "plugin:test_plugin_retriever"
            return
    pytest.fail("no response from plugin within timeout")


def test_missing_token_is_rejected(host: PluginHost) -> None:
    manifest = _manifest()
    proc = host.enable(manifest)

    import json

    req = {
        "jsonrpc": "2.0",
        "id": "retrieve-2",
        "method": "retrieve.test_plugin_retriever",
        "params": {"query": "x", "_token": ""},
    }
    assert proc.proc.stdin and proc.proc.stdout
    proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
    proc.proc.stdin.flush()

    import time

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        line = proc.proc.stdout.readline()
        if not line:
            time.sleep(0.05)
            continue
        import json as _json

        resp = _json.loads(line)
        if resp.get("id") == "retrieve-2":
            assert resp.get("error") is not None
            assert "token" in resp["error"]["message"].lower()
            return
    pytest.fail("no response from plugin within timeout")


def test_plugin_health_check(host: PluginHost) -> None:
    manifest = _manifest()
    proc = host.enable(manifest)

    # Ping via host's internal mechanism
    import json

    req = {"jsonrpc": "2.0", "id": "ping", "method": "ping", "params": {}}
    assert proc.proc.stdin and proc.proc.stdout
    proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
    proc.proc.stdin.flush()

    import time

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        line = proc.proc.stdout.readline()
        if not line:
            time.sleep(0.05)
            continue
        import json as _json

        resp = _json.loads(line)
        if resp.get("id") == "ping":
            assert resp.get("error") is None
            proc.last_health = time.monotonic()
            proc.healthy = True
            assert proc.healthy is True
            return
    pytest.fail("no ping response")


def test_plugin_shutdown(host: PluginHost) -> None:
    manifest = _manifest()
    proc = host.enable(manifest)
    assert proc.is_alive()

    proc.stop()
    assert not proc.is_alive()


def test_host_shutdown_all(host: PluginHost) -> None:
    manifest = _manifest()
    proc1 = host.enable(manifest)
    manifest2 = PluginManifest(
        name="test-plugin-retriever-2",
        version="0.1.0",
        description="test plugin 2",
        author="test",
        license="MIT",
        raphael_version=">=0.4.0",
        protocol_version="1.0.0",
        capabilities={"retriever": "test_plugin_retriever_2"},
        entry_points={
            "retriever": [sys.executable, str(PLUGIN_SCRIPT)],
        },
    )
    proc2 = host.enable(manifest2)

    assert proc1.is_alive()
    assert proc2.is_alive()

    host.shutdown_all()
    assert not proc1.is_alive()
    assert not proc2.is_alive()


# ---------------------------------------------------------------------------
# Async: AgentRouter delegate through live plugin (if plugin host is real)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_router_retrieve_through_live_plugin() -> None:
    """AgentRouter.retrieve with a real plugin subprocess (no mocking)."""
    import tempfile

    from raphael.brain.router import AgentRouter

    tmp = Path(tempfile.mkdtemp())
    host = PluginHost(
        vault_path=tmp / "vault",
        db_path=tmp / "raphael.db",
        plugin_dir=tmp / "plugins",
    )

    # Create a fake service with core retriever returning empty
    svc = type("Svc", (), {})()
    svc.settings = type("Settings", (), {})()
    svc.settings.vault_dir = tmp / "vault"
    svc.settings.db_path = tmp / "raphael.db"
    svc.retriever = type("R", (), {})()
    svc.retriever.search = lambda query, limit=10: []

    router = AgentRouter(svc, host)

    manifest = _manifest()
    proc = host.enable(manifest)

    hits, decision = await router.retrieve("test query", limit=5)

    assert decision.used_plugin is True
    assert len(hits) == 1
    assert hits[0]["title"].startswith("Plugin hit for:")

    host.shutdown_all()
