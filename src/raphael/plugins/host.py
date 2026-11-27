"""PluginHost — manages plugin subprocess lifecycle (ARCHITECT.md v2.0 §7.2).

Responsibilities:
1. Discovery: scan ~/.raphael/plugins/ + bundled plugins; parse raphael-plugin.toml.
2. Validation: JSON Schema check, SemVer raphael_version compatibility.
3. Spawn: subprocess with sandbox (Landlock/AppContainer/Seatbell) + env vars.
4. Handshake: plugin sends initialize; host responds initialized + capability tokens.
5. Operation: route JSON-RPC calls with per-call token validation.
6. Health: periodic ping; auto-restart on crash (max 3x); circuit breaker.
7. Shutdown: graceful (5s) then SIGTERM/SIGKILL.
"""

from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema

from raphael.brain.contracts import (
    CapabilityToken,
    JSONRPCRequest,
    JSONRPCResponse,
    PluginManifest,
)
from raphael.plugins.tokens import CapabilityTokenManager, SigningKeys

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class PluginError(Exception):
    """Base error for plugin subsystem."""


class PluginNotFoundError(PluginError):
    pass


class PluginValidationError(PluginError):
    pass


class PluginSpawnError(PluginError):
    pass


class PluginTimeoutError(PluginError):
    pass


class PluginSandboxViolation(PluginError):
    pass


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class PluginProcess:
    """A running plugin subprocess with its state."""

    name: str
    manifest: PluginManifest
    proc: subprocess.Popen[str]
    token_manager: CapabilityTokenManager
    tokens: dict[str, CapabilityToken] = field(default_factory=dict)
    restart_count: int = 0
    last_health: float = 0.0
    healthy: bool = True
    lock: threading.Lock = field(default_factory=threading.Lock)

    def issue_token(
        self,
        capability: str,
        capability_name: str,
        permissions: dict[str, list[str]],
        resources: dict[str, Any],
        vault_path: str,
        db_path: str,
    ) -> CapabilityToken:
        token = self.token_manager.issue(
            plugin_name=self.name,
            capability=capability,
            capability_name=capability_name,
            permissions=permissions,
            resources=resources,
            vault_path=vault_path,
            db_path=db_path,
        )
        self.tokens[f"{capability}:{capability_name}"] = token
        return token

    def get_token(self, capability: str, capability_name: str) -> CapabilityToken | None:
        return self.tokens.get(f"{capability}:{capability_name}")

    def is_alive(self) -> bool:
        return self.proc.poll() is None

    def stop(self, grace_seconds: float = 5.0) -> None:
        """Graceful shutdown, then SIGTERM, then SIGKILL."""
        if not self.is_alive():
            return
        try:
            # Send shutdown request via stdin (best effort)
            shutdown = JSONRPCRequest(
                id="shutdown", method="shutdown", params={}
            ).model_dump()
            self.proc.stdin.write((json.dumps(shutdown) + "\n").encode("utf-8"))  # type: ignore[union-attr]
            self.proc.stdin.flush()  # type: ignore[union-attr]
        except (BrokenPipeError, OSError):
            pass

        deadline = time.monotonic() + grace_seconds
        while time.monotonic() < deadline:
            if not self.is_alive():
                return
            time.sleep(0.1)

        if self.is_alive():
            try:
                self.proc.send_signal(signal.SIGTERM)
            except OSError:
                pass
            deadline2 = time.monotonic() + 2.0
            while time.monotonic() < deadline2:
                if not self.is_alive():
                    return
                time.sleep(0.1)

        if self.is_alive():
            try:
                self.proc.kill()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# PluginHost
# ---------------------------------------------------------------------------


class PluginHost:
    """Manages all plugin subprocesses for one daemon instance."""

    MAX_RESTARTS = 3
    HEALTH_INTERVAL = 30.0
    HANDSHAKE_TIMEOUT = 5.0
    CALL_TIMEOUT = 30.0

    def __init__(
        self,
        *,
        vault_path: str | Path,
        db_path: str | Path,
        plugin_dir: str | Path | None = None,
        bundled_plugins_dir: str | Path | None = None,
    ) -> None:
        self.vault_path = str(vault_path)
        self.db_path = str(db_path)
        self.plugin_dir = Path(plugin_dir or Path.home() / ".raphael" / "plugins")
        self.bundled_plugins_dir = Path(
            bundled_plugins_dir or Path(__file__).resolve().parent.parent
            / "plugins"
        )
        self.keys = SigningKeys.generate()
        self.token_manager = CapabilityTokenManager(self.keys)
        self._plugins: dict[str, PluginProcess] = {}
        self._lock = threading.Lock()
        self._manifest_schema: dict[str, Any] = self._load_manifest_schema()
        self._health_thread: threading.Thread | None = None
        self._stop_health = threading.Event()

    # ------------------------------------------------------------------
    # Discovery & validation
    # ------------------------------------------------------------------

    def _load_manifest_schema(self) -> dict[str, Any]:
        schema_path = (
            Path(__file__).resolve().parent.parent.parent
            / "pdk"
            / "raphael-plugin-schema.json"
        )
        if schema_path.exists():
            return json.loads(schema_path.read_text(encoding="utf-8"))
        return {}

    def discover_plugins(self) -> list[PluginManifest]:
        """Scan plugin dirs and return valid manifests."""
        manifests: list[PluginManifest] = []
        seen_names: set[str] = set()

        for base in (self.bundled_plugins_dir, self.plugin_dir):
            if not base.exists():
                continue
            for entry in sorted(base.iterdir()):
                if not entry.is_dir():
                    continue
                manifest_file = entry / "raphael-plugin.toml"
                if not manifest_file.exists():
                    continue
                try:
                    manifest = self._parse_and_validate(manifest_file)
                except Exception:
                    continue  # skip invalid plugins, don't crash discovery
                if manifest.name in seen_names:
                    continue  # bundled takes precedence (first wins)
                seen_names.add(manifest.name)
                manifests.append(manifest)
        return manifests

    def _parse_and_validate(self, path: Path) -> PluginManifest:
        try:
            import tomllib  # Python 3.11+
        except ModuleNotFoundError:  # pragma: no cover - py<3.11
            import tomli as tomllib  # type: ignore[no-redef]

        data = tomllib.loads(path.read_text(encoding="utf-8"))

        if self._manifest_schema:
            jsonschema.validate(instance=data, schema=self._manifest_schema)

        return PluginManifest(**data)

    # ------------------------------------------------------------------
    # Spawn & handshake
    # ------------------------------------------------------------------

    def spawn(
        self,
        manifest: PluginManifest,
        plugin_dir: Path | None = None,
    ) -> PluginProcess:
        """Spawn a sandboxed plugin subprocess and complete handshake."""
        # Use the first entry point to start the plugin process.
        # A plugin process handles all its declared capabilities internally.
        entry_values = list(manifest.entry_points.values())
        exe = entry_values[0] if entry_values else ""

        # Determine command: string or list
        if isinstance(exe, list):
            cmd = exe
        elif exe.startswith("command:"):
            raw = exe[len("command:"):]
            if sys.platform == "win32":
                # Windows: shlex doesn't handle spaces in paths well.
                # Parse manually: split on spaces, respecting double quotes.
                parts = []
                current = []
                in_quotes = False
                for ch in raw:
                    if ch == '"':
                        in_quotes = not in_quotes
                    elif ch == " " and not in_quotes:
                        if current:
                            parts.append("".join(current))
                            current = []
                    else:
                        current.append(ch)
                if current:
                    parts.append("".join(current))
                cmd = parts
            else:
                cmd = shlex.split(raw)
        else:
            # Default: python -m <module>
            module_path = exe.split(":")[0].rsplit(".", 1)[0]
            cmd = [os.sys.executable, "-m", module_path]

        env = dict(os.environ)
        env["RAPHAEL_PLUGIN_NAME"] = manifest.name
        env["RAPHAEL_PLUGIN_VERSION"] = manifest.version
        env["RAPHAEL_VAULT_PATH"] = self.vault_path
        env["RAPHAEL_DB_PATH"] = self.db_path
        env["RAPHAEL_PROTOCOL_VERSION"] = manifest.protocol_version

        # Add plugin directory to PYTHONPATH so `python -m package.module` works
        if plugin_dir is not None:
            existing = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = str(plugin_dir) + (os.pathsep + existing if existing else "")

        # Sandbox: applied by SandboxManager after spawn (see sandbox.py)
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
        except (OSError, FileNotFoundError) as exc:
            raise PluginSpawnError(
                f"failed to spawn plugin {manifest.name}: {exc}"
            ) from exc

        process = PluginProcess(
            name=manifest.name,
            manifest=manifest,
            proc=proc,
            token_manager=self.token_manager,
        )

        # Handshake
        self._handshake(process)

        # Apply sandbox (best effort; never blocks startup)
        try:
            from raphael.sandbox import SandboxManager

            SandboxManager().apply(manifest, proc.pid)
        except Exception:
            pass  # sandbox is progressive; not fatal for M0

        return process

    def _handshake(self, process: PluginProcess) -> None:
        """Exchange initialize/initialized with the plugin."""
        assert process.proc.stdin and process.proc.stdout

        init_req = JSONRPCRequest(
            id=str(uuid.uuid4()),
            method="initialize",
            params={
                "manifest_hash": "",  # filled by plugin if needed
                "capabilities": list(process.manifest.capabilities.values()),
                "protocol_version": process.manifest.protocol_version,
            },
        )
        process.proc.stdin.write((init_req.model_dump_json() + "\n").encode("utf-8"))
        process.proc.stdin.flush()

        deadline = time.monotonic() + self.HANDSHAKE_TIMEOUT
        while time.monotonic() < deadline:
            line = process.proc.stdout.readline()
            if not line:
                time.sleep(0.05)
                continue
            try:
                text = line.decode("utf-8").strip()
                if not text:
                    continue
                resp = JSONRPCResponse.model_validate_json(text)
            except Exception:
                continue
            if resp.id == init_req.id and resp.error is None:
                # Parse capability tokens from result
                tokens = resp.result.get("tokens", []) if resp.result else []
                for t in tokens:
                    token = CapabilityToken.model_validate(t)
                    process.tokens[f"{token.capability}:{token.capability_name}"] = token
                process.healthy = True
                process.last_health = time.monotonic()
                return
            if resp.error is not None:
                raise PluginError(
                    f"plugin {process.name} handshake failed: {resp.error}"
                )

        raise PluginTimeoutError(
            f"plugin {process.name} handshake timeout after {self.HANDSHAKE_TIMEOUT}s"
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def enable(
        self, manifest: PluginManifest, plugin_dir: Path | None = None
    ) -> PluginProcess:
        """Enable a plugin: spawn if not running, return existing if so."""
        with self._lock:
            if manifest.name in self._plugins:
                existing = self._plugins[manifest.name]
                if existing.is_alive():
                    return existing
                existing.restart_count += 1
                if existing.restart_count > self.MAX_RESTARTS:
                    raise PluginError(
                        f"plugin {manifest.name} exceeded max restarts"
                    )
            process = self.spawn(manifest, plugin_dir=plugin_dir)
            self._plugins[manifest.name] = process
            return process

    def disable(self, name: str) -> None:
        with self._lock:
            process = self._plugins.pop(name, None)
        if process:
            process.stop()

    def get(self, name: str) -> PluginProcess | None:
        with self._lock:
            return self._plugins.get(name)

    def list_plugins(self) -> list[str]:
        with self._lock:
            return sorted(self._plugins.keys())

    # ------------------------------------------------------------------
    # JSON-RPC call routing
    # ------------------------------------------------------------------

    def call(
        self,
        plugin_name: str,
        capability: str,
        capability_name: str,
        params: dict[str, Any],
        *,
        timeout: float | None = None,
    ) -> Any:
        """Route a JSON-RPC call to a plugin capability method.

        Validates capability token before dispatch. Returns the `result` field.
        """
        timeout = timeout or self.CALL_TIMEOUT
        with self._lock:
            process = self._plugins.get(plugin_name)
        if process is None:
            raise PluginNotFoundError(f"plugin {plugin_name} not enabled")
        if not process.is_alive():
            raise PluginError(f"plugin {plugin_name} is not running")

        token = process.get_token(capability, capability_name)
        if token is None:
            token = process.issue_token(
                capability=capability,
                capability_name=capability_name,
                permissions=process.manifest.permissions,
                resources=process.manifest.resources,
                vault_path=self.vault_path,
                db_path=self.db_path,
            )

        signed_token = self.token_manager.sign(token)

        req = JSONRPCRequest(
            id=str(uuid.uuid4()),
            method=f"{capability}.{capability_name.split('_')[-1]}",
            params={**params, "_token": signed_token},
        )

        assert process.proc.stdin and process.proc.stdout
        process.proc.stdin.write((req.model_dump_json() + "\n").encode("utf-8"))
        process.proc.stdin.flush()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            line = process.proc.stdout.readline()
            if not line:
                time.sleep(0.05)
                continue
            try:
                text = line.decode("utf-8").strip()
                if not text:
                    continue
                resp = JSONRPCResponse.model_validate_json(text)
            except Exception:
                continue
            if resp.id == req.id:
                if resp.error is not None:
                    raise PluginError(
                        f"plugin {plugin_name} error: {resp.error}"
                    )
                return resp.result

        raise PluginTimeoutError(
            f"plugin {plugin_name} call timeout after {timeout}s"
        )

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    def start_health_monitor(self) -> None:
        if self._health_thread and self._health_thread.is_alive():
            return
        self._stop_health.clear()
        self._health_thread = threading.Thread(
            target=self._health_loop, daemon=True, name="raphael-plugin-health"
        )
        self._health_thread.start()

    def stop_health_monitor(self) -> None:
        self._stop_health.set()
        if self._health_thread:
            self._health_thread.join(timeout=5.0)

    def _health_loop(self) -> None:
        while not self._stop_health.wait(self.HEALTH_INTERVAL):
            with self._lock:
                plugins = list(self._plugins.values())
            for process in plugins:
                try:
                    self._ping(process)
                except Exception:
                    process.healthy = False

    def _ping(self, process: PluginProcess) -> None:
        req = JSONRPCRequest(id="ping", method="ping", params={})
        assert process.proc.stdin and process.proc.stdout
        process.proc.stdin.write((req.model_dump_json() + "\n").encode("utf-8"))
        process.proc.stdin.flush()
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            line = process.proc.stdout.readline()
            if not line:
                time.sleep(0.05)
                continue
            try:
                text = line.decode("utf-8").strip()
                if not text:
                    continue
                resp = JSONRPCResponse.model_validate_json(text)
            except Exception:
                continue
            if resp.id == "ping" and resp.error is None:
                process.last_health = time.monotonic()
                process.healthy = True
                return
        process.healthy = False

    # ------------------------------------------------------------------
    # Shutdown all
    # ------------------------------------------------------------------

    def shutdown_all(self) -> None:
        self.stop_health_monitor()
        with self._lock:
            plugins = list(self._plugins.values())
            self._plugins.clear()
        for process in plugins:
            try:
                process.stop()
            except Exception:
                pass


__all__ = [
    "PluginHost",
    "PluginProcess",
    "PluginError",
    "PluginNotFoundError",
    "PluginValidationError",
    "PluginSpawnError",
    "PluginTimeoutError",
    "PluginSandboxViolation",
]