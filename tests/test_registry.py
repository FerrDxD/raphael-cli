"""Plugin Registry tests (M2 milestone).

Tests the RegistryClient: fetch_index, download_plugin, verify_signature,
install_from_registry. Uses mocked httpx to avoid network calls.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

from raphael.plugins.registry import RegistryClient, RegistryPluginInfo


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def index_data() -> dict:
    return {
        "plugins": [
            {
                "name": "zotero",
                "version": "1.0.0",
                "description": "Zotero reference manager integration",
                "author": "RAPHAEL Team",
                "manifest_url": "https://plugins.raphael-cli.dev/plugins/zotero/raphael-plugin.toml",
                "signature_url": "https://plugins.raphael-cli.dev/plugins/zotero/raphael-plugin.toml.sig",
                "checksum_sha256": "abc123",
                "capabilities": ["retriever.zotero_retriever"],
                "raphael_version": ">=0.4.0,<1.0.0",
                "verified": True,
            },
            {
                "name": "obsidian",
                "version": "0.1.0",
                "description": "Obsidian vault import/sync",
                "author": "RAPHAEL Team",
                "manifest_url": "https://plugins.raphael-cli.dev/plugins/obsidian/raphael-plugin.toml",
                "signature_url": "",
                "checksum_sha256": "",
                "capabilities": ["retriever.obsidian_retriever"],
                "raphael_version": ">=0.4.0,<1.0.0",
                "verified": False,
            },
        ]
    }


@pytest.fixture()
def mock_client(index_data) -> MagicMock:
    mock = MagicMock(spec=httpx.Client)
    mock.get.return_value.status_code = 200
    mock.get.return_value.json.return_value = index_data
    mock.get.return_value.headers = {"content-type": "application/json"}
    mock.get.return_value.content = json.dumps(index_data).encode("utf-8")
    # Signature response
    sig_resp = MagicMock()
    sig_resp.status_code = 200
    sig_resp.content = b"fake-signature-bytes"
    # Different URLs return different responses
    def side_effect(url, **kwargs):
        resp = MagicMock(spec=httpx.Response)
        resp.status_code = 200
        resp.headers = {"content-type": "application/json"}
        if "index.json" in str(url):
            resp.json.return_value = index_data
            resp.content = json.dumps(index_data).encode("utf-8")
        elif ".sig" in str(url):
            resp.content = b"fake-signature-bytes"
        elif ".toml" in str(url):
            resp.content = b"""
[plugin]
name = "zotero"
version = "1.0.0"
description = "test"
author = "test"
license = "MIT"
raphael_version = ">=0.4.0"
protocol_version = "1.0.0"
capabilities.retriever = "zotero_retriever"
"""
        return resp
    mock.get.side_effect = side_effect
    return mock


# ---------------------------------------------------------------------------
# RegistryPluginInfo
# ---------------------------------------------------------------------------


def test_plugin_info_parsing() -> None:
    info = RegistryPluginInfo(
        {
            "name": "zotero",
            "version": "1.0.0",
            "description": "Zotero integration",
            "author": "Team",
            "manifest_url": "https://example.com/zotero.toml",
            "signature_url": "https://example.com/zotero.sig",
            "checksum_sha256": "abc",
            "capabilities": ["retriever.zotero_retriever"],
            "raphael_version": ">=0.4.0,<1.0.0",
            "verified": True,
        }
    )
    assert info.name == "zotero"
    assert info.version == "1.0.0"
    assert info.verified is True


# ---------------------------------------------------------------------------
# RegistryClient.fetch_index
# ---------------------------------------------------------------------------


def test_fetch_index_parses_plugins(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path)
        plugins = client.fetch_index()
        assert len(plugins) == 2
        assert plugins[0].name == "zotero"
        assert plugins[0].verified is True
        assert plugins[1].name == "obsidian"
        assert plugins[1].verified is False


# ---------------------------------------------------------------------------
# RegistryClient.install_from_registry
# ---------------------------------------------------------------------------


def test_install_from_registry_verified(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        info = client.install_from_registry("zotero", require_verified=True, auto_enable=False)
        assert info.name == "zotero"
        # Plugin dir should exist
        plugin_dir = tmp_path / "plugins" / "zotero"
        assert plugin_dir.exists()
        assert (plugin_dir / "raphael-plugin.toml").exists()


def test_install_from_registry_unsigned_rejected(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        with pytest.raises(RuntimeError, match="not verified"):
            client.install_from_registry("obsidian", require_verified=True, auto_enable=False)


def test_install_from_registry_unsigned_allowed(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        info = client.install_from_registry("obsidian", require_verified=False, auto_enable=False)
        assert info.name == "obsidian"


def test_install_from_registry_not_found(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        with pytest.raises(RuntimeError, match="not found in registry"):
            client.install_from_registry("nonexistent", require_verified=True)


# ---------------------------------------------------------------------------
# RegistryClient.download_plugin
# ---------------------------------------------------------------------------


def test_download_plugin_saves_manifest(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        info = RegistryPluginInfo(
            {
                "name": "test",
                "version": "0.1.0",
                "description": "t",
                "author": "t",
                "manifest_url": "https://example.com/test.toml",
                "signature_url": "",
                "capabilities": [],
                "raphael_version": ">=0.4.0",
                "verified": True,
            }
        )
        dest = tmp_path / "plugins" / "test"
        client.download_plugin(info, dest)
        assert (dest / "raphael-plugin.toml").exists()


# ---------------------------------------------------------------------------
# RegistryClient.verify_signature
# ---------------------------------------------------------------------------


def test_verify_signature_present(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        info = RegistryPluginInfo(
            {
                "name": "test",
                "version": "0.1.0",
                "description": "t",
                "author": "t",
                "manifest_url": "https://example.com/test.toml",
                "signature_url": "https://example.com/test.sig",
                "capabilities": [],
                "raphael_version": ">=0.4.0",
                "verified": True,
            }
        )
        # Create a dummy manifest file
        manifest_path = tmp_path / "plugins" / "test" / "raphael-plugin.toml"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text("[plugin]\nname = \"test\"\n")
        result = client.verify_signature(info, manifest_path)
        assert result is True


def test_verify_signature_absent(tmp_path, mock_client) -> None:
    with patch("raphael.plugins.registry.httpx.Client", return_value=mock_client):
        client = RegistryClient(index_url="https://example.com/index.json", plugin_dir=tmp_path / "plugins")
        info = RegistryPluginInfo(
            {
                "name": "test",
                "version": "0.1.0",
                "description": "t",
                "author": "t",
                "manifest_url": "https://example.com/test.toml",
                "signature_url": "",
                "capabilities": [],
                "raphael_version": ">=0.4.0",
                "verified": False,
            }
        )
        result = client.verify_signature(info, tmp_path / "manifest.toml")
        assert result is False
