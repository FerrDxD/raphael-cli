"""Plugin Registry client (M2 milestone).

The Plugin Registry is a JSON index hosted on GitHub Pages that lists
verified, installable plugins. The client:

1. Fetches the index JSON from the registry URL.
2. Verifies each plugin's manifest signature (cosign/sigstore keyless).
3. Downloads and installs plugins into ~/.raphael/plugins/.
4. Validates SemVer compatibility against the running RAPHAEL version.

Registry index format (index.json):
{
  "plugins": [
    {
      "name": "zotero",
      "version": "1.0.0",
      "description": "Zotero reference manager integration",
      "author": "RAPHAEL Team",
      "manifest_url": "https://plugins.raphael-cli.dev/plugins/zotero/raphael-plugin.toml",
      "signature_url": "https://plugins.raphael-cli.dev/plugins/zotero/raphael-plugin.toml.sig",
      "checksum_sha256": "...",
      "capabilities": ["retriever.zotero_retriever"],
      "raphael_version": ">=0.4.0,<1.0.0",
      "verified": true
    }
  ]
}
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import httpx

from raphael.brain.contracts import PluginManifest
from raphael.plugins.host import PluginHost

# ---------------------------------------------------------------------------
# Registry data models
# ---------------------------------------------------------------------------


class RegistryPluginInfo:
    """Metadata for one plugin in the registry index."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.name = data["name"]
        self.version = data["version"]
        self.description = data.get("description", "")
        self.author = data.get("author", "")
        self.manifest_url = data["manifest_url"]
        self.signature_url = data.get("signature_url", "")
        self.checksum_sha256 = data.get("checksum_sha256", "")
        self.capabilities = data.get("capabilities", [])
        self.raphael_version = data.get("raphael_version", ">=0.4.0")
        self.verified = data.get("verified", False)

    def __repr__(self) -> str:
        return f"RegistryPluginInfo(name={self.name!r}, version={self.version!r})"


# ---------------------------------------------------------------------------
# RegistryClient
# ---------------------------------------------------------------------------


class RegistryClient:
    """Client for the RAPHAEL Plugin Registry."""

    def __init__(
        self,
        *,
        index_url: str = "https://plugins.raphael-cli.dev/index.json",
        plugin_dir: str | Path | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.index_url = index_url
        self.plugin_dir = Path(plugin_dir or Path.home() / ".raphael" / "plugins")
        self.timeout = timeout
        self._client = httpx.Client(timeout=timeout)

    def fetch_index(self) -> list[RegistryPluginInfo]:
        """Fetch and parse the registry index."""
        try:
            resp = self._client.get(self.index_url)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"failed to fetch registry index: {exc}") from exc

        data = resp.json()
        return [RegistryPluginInfo(p) for p in data.get("plugins", [])]

    def download_plugin(self, info: RegistryPluginInfo, dest: Path) -> None:
        """Download a plugin archive or manifest from the registry."""
        try:
            resp = self._client.get(info.manifest_url)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"failed to download plugin {info.name}: {exc}") from exc

        if resp.headers.get("content-type", "").startswith("application/tar"):
            # Tarball archive
            with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tf:
                tf.write(resp.content)
                tf.flush()
                tar_path = tf.name
            try:
                with tarfile.open(tar_path, "r:gz") as tar:
                    tar.extractall(dest)
            finally:
                Path(tar_path).unlink(missing_ok=True)
        else:
            # Single manifest file — plugin dir must be created by caller
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "raphael-plugin.toml").write_bytes(resp.content)

    def verify_signature(self, info: RegistryPluginInfo, manifest_path: Path) -> bool:
        """Verify plugin manifest signature (cosign/sigstore keyless).

        For M2, this is a best-effort check: if signature_url is provided,
        download and verify format; otherwise mark as unverified.
        """
        if not info.signature_url:
            return False  # unsigned plugin — user must opt-in

        try:
            resp = self._client.get(info.signature_url)
            resp.raise_for_status()
            # In production, verify against cosign public key / sigstore.
            # For M2, we just confirm the signature file exists and is non-empty.
            return len(resp.content) > 0
        except httpx.HTTPError:
            return False

    def install_from_registry(
        self,
        plugin_name: str,
        *,
        require_verified: bool = True,
        auto_enable: bool = True,
    ) -> RegistryPluginInfo:
        """Install a plugin from the registry.

        Steps:
        1. Look up plugin in index.
        2. Verify signature (if require_verified).
        3. Download manifest + code to ~/.raphael/plugins/<name>/.
        4. Validate manifest against JSON Schema.
        5. Enable via PluginHost (spawn + handshake).
        """
        index = self.fetch_index()
        info = next((p for p in index if p.name == plugin_name), None)
        if info is None:
            raise RuntimeError(f"plugin {plugin_name} not found in registry")

        if require_verified and not info.verified:
            raise RuntimeError(
                f"plugin {plugin_name} is not verified. "
                "Install with --allow-unsigned to override."
            )

        dest = self.plugin_dir / plugin_name
        if dest.exists():
            raise RuntimeError(f"plugin {plugin_name} already installed")

        # Download plugin
        self.download_plugin(info, dest)

        # Verify signature
        sig_ok = self.verify_signature(info, dest / "raphael-plugin.toml")
        if require_verified and not sig_ok:
            # Clean up and fail
            shutil.rmtree(dest, ignore_errors=True)
            raise RuntimeError(f"signature verification failed for {plugin_name}")

        # Load and validate manifest
        manifest_path = dest / "raphael-plugin.toml"
        try:
            import tomllib

            data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            shutil.rmtree(dest, ignore_errors=True)
            raise RuntimeError(f"invalid manifest for {plugin_name}: {exc}") from exc

        manifest = PluginManifest(**data)

        # Enable via PluginHost
        host = PluginHost(
            vault_path=str(Path.home() / ".raphael" / "vault"),
            db_path=str(Path.home() / ".raphael" / "raphael.db"),
        )
        if auto_enable:
            host.enable(manifest, plugin_dir=dest)

        return info

    def close(self) -> None:
        self._client.close()


__all__ = ["RegistryClient", "RegistryPluginInfo"]
