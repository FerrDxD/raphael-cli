"""SyncEngine — coordinates multi-backend vault sync (M3 milestone).

Architecture (ARCHITECT.md v2.0 §8):

    SyncEngine
      ├── GitSyncBackend       (core — default backend)
      └── SyncPlugin           (plugin interface — Supabase, S3, WebDAV, …)

Every backend implements ``push/pull/status/resolve``. The engine routes
calls to the active backend and merges results. Backends are registered by
name; core backends are always available, plugin backends are registered
via the Plugin Host capability system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from raphael.brain.contracts import SyncResult, SyncVaultState
from raphael.service import Raphael


@dataclass(slots=True)
class SyncStatus:
    """Per-backend sync status snapshot."""

    backend: str
    available: bool
    last_sync: str | None = None
    pending_changes: int = 0
    error: str | None = None


class SyncBackend:
    """Abstract interface for a sync backend.

    Core backends (Git) are implemented here. Plugin backends implement
    the same methods via the Plugin Host JSON-RPC capability system.
    """

    name: str = "base"

    def __init__(self, service: Raphael) -> None:
        self.service = service

    def push(self) -> SyncResult:
        raise NotImplementedError

    def pull(self) -> SyncResult:
        raise NotImplementedError

    def status(self) -> SyncStatus:
        raise NotImplementedError

    def resolve(self, strategy: str = "manual") -> SyncResult:
        raise NotImplementedError


class GitSyncBackend(SyncBackend):
    """Git-based vault sync (core backend, default).

    Commits the vault to a local git repo and pushes to a remote when
    configured. Offline-first: commits locally even without network,
    pushes when online/remote available.
    """

    name = "git"

    def __init__(self, service: Raphael) -> None:
        super().__init__(service)
        from raphael.sync.cloud import GitSync

        self._git = GitSync(service.settings)

    def push(self) -> SyncResult:
        return self._git.backup()

    def pull(self) -> SyncResult:
        if not self._git.available():
            return SyncResult(False, "git tidak terpasang")
        if not (self._git.repo / ".git").exists():
            return SyncResult(False, "repository belum diinisialisasi")
        remotes = self._git._git("remote")
        if remotes.returncode != 0 or not remotes.stdout.strip():
            return SyncResult(False, "tidak ada remote git terkonfigurasi")
        result = self._git._git("pull", "--ff-only")
        if result.returncode != 0:
            return SyncResult(False, result.stderr.strip() or "git pull gagal")
        return SyncResult(True, "vault ditarik dari remote")

    def status(self) -> SyncStatus:
        if not self._git.available():
            return SyncStatus("git", False, error="git tidak terpasang")
        if not (self._git.repo / ".git").exists():
            return SyncStatus("git", False, error="repository belum diinisialisasi")
        porcelain = self._git._git("status", "--porcelain")
        pending = len([l for l in porcelain.stdout.strip().splitlines() if l.strip()])
        remotes = self._git._git("remote")
        has_remote = remotes.returncode == 0 and bool(remotes.stdout.strip())
        return SyncStatus(
            "git",
            True,
            pending_changes=pending,
            error=None if has_remote else "tidak ada remote terkonfigurasi",
        )

    def resolve(self, strategy: str = "manual") -> SyncResult:
        if strategy not in {"manual", "ours", "theirs"}:
            return SyncResult(False, f"strategi tidak diketahui: {strategy}")
        if strategy == "manual":
            return SyncResult(
                False,
                "resolusi manual diperlukan: buka file dengan penanda konflik, edit, lalu commit",
            )
        result = self._git._git("checkout", f"--{strategy}", ".")
        if result.returncode != 0:
            return SyncResult(False, result.stderr.strip() or "resolusi gagal")
        commit = self._git.commit(f"raphael: resolve conflicts ({strategy})")
        return commit


class SyncEngine:
    """Coordinates sync backends.

    Usage::

        engine = SyncEngine(service)
        engine.register_backend("git", GitSyncBackend(service))
        result = engine.push("git")
        status = engine.status()
    """

    def __init__(self, service: Raphael) -> None:
        self.service = service
        self.backends: dict[str, SyncBackend] = {}
        self._active: str | None = None

    def register_backend(self, name: str, backend: SyncBackend) -> None:
        self.backends[name] = backend
        if self._active is None:
            self._active = name

    def set_active(self, name: str) -> bool:
        if name not in self.backends:
            return False
        self._active = name
        return True

    @property
    def active(self) -> str | None:
        return self._active

    def push(self, backend: str | None = None) -> SyncResult:
        name = backend or self._active
        if name is None or name not in self.backends:
            return SyncResult(False, "backend sinkron tidak tersedia")
        return self.backends[name].push()

    def pull(self, backend: str | None = None) -> SyncResult:
        name = backend or self._active
        if name is None or name not in self.backends:
            return SyncResult(False, "backend sinkron tidak tersedia")
        return self.backends[name].pull()

    def status(self, backend: str | None = None) -> SyncStatus | dict[str, SyncStatus]:
        if backend:
            if backend not in self.backends:
                return SyncStatus(backend, False, error="backend tidak diketahui")
            return self.backends[backend].status()
        return {name: b.status() for name, b in self.backends.items()}

    def resolve(self, strategy: str = "manual", backend: str | None = None) -> SyncResult:
        name = backend or self._active
        if name is None or name not in self.backends:
            return SyncResult(False, "backend sinkron tidak tersedia")
        return self.backends[name].resolve(strategy)

    def vault_state(self) -> SyncVaultState:
        """Gather current vault state for plugin sync backends."""
        notes = self.service.db.list_notes(limit=1000)
        links = []
        for note in notes:
            for link in self.service.links_for(note.id, limit=10):
                links.append(
                    {
                        "source_note_id": link.source_note_id,
                        "target_note_id": link.target_note_id,
                        "relation_type": link.relation_type,
                        "similarity_score": link.similarity_score,
                    }
                )
        rules = self.service.db.list_rules()
        return SyncVaultState(
            notes=notes,
            links=links,
            rules=[{"key": k, "value": v} for k, v in rules],
        )


__all__ = ["SyncEngine", "SyncBackend", "GitSyncBackend", "SyncStatus"]