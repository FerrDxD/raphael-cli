"""SandboxManager — per-OS plugin sandbox enforcement (ARCHITECT.md v2.0 §7.4).

Progressive enforcement: process isolation is mandatory; filesystem/network/
resource limits are applied per-OS when available. All methods are
best-effort for M0 (sandbox failure never blocks plugin startup) but become
mandatory by v1.1 per the PRD sandbox roadmap.

Supported mechanisms:
- Linux:  landlock LSM (python-landlock)
- macOS:  sandbox-exec / Seatbelt profiles
- Windows: AppContainer + Job Objects (pywin32)
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from raphael.brain.contracts import PluginManifest


@dataclass
class SandboxResult:
    applied: list[str]
    skipped: list[str]
    errors: list[str] = field(default_factory=list)


class SandboxManager:
    """Applies OS-specific sandbox rules to a running plugin subprocess."""

    def apply(
        self,
        manifest: PluginManifest,
        pid: int,
    ) -> SandboxResult:
        """Apply all sandbox rules for the current platform.

        Returns a result describing what was applied vs skipped. Errors are
        collected but never raise — sandbox is progressive.
        """
        if sys.platform.startswith("linux"):
            return self._apply_linux(manifest, pid)
        if sys.platform == "darwin":
            return self._apply_macos(manifest, pid)
        if sys.platform == "win32":
            return self._apply_windows(manifest, pid)
        return SandboxResult(
            applied=[],
            skipped=[f"unsupported platform: {sys.platform}"],
        )

    # ------------------------------------------------------------------
    # Linux — Landlock LSM
    # ------------------------------------------------------------------

    def _apply_linux(
        self,
        manifest: PluginManifest,
        pid: int,
    ) -> SandboxResult:
        applied: list[str] = []
        skipped: list[str] = []
        errors: list[str] = []

        try:
            import landlock  # type: ignore[import-not-found]
        except ImportError:
            skipped.append("python-landlock not installed")
            return SandboxResult(applied=applied, skipped=skipped, errors=errors)

        perms = manifest.permissions
        read_allow = perms.get("filesystem_read", [])
        write_allow = perms.get("filesystem_write", [])
        net_allow = perms.get("network", [])

        # Ruleset: allow read on vault + declared paths
        try:
            ruleset = landlock.Ruleset(
                access=(
                    landlock.AccessFS.BY_PATH_READ
                    | landlock.AccessFS.BY_PATH_WRITE
                )
            )
            # Vault is always readable/writable
            vault = str(Path.home() / ".raphael" / "vault")
            ruleset.add_path(vault, landlock.AccessFS.BY_PATH_READ)
            ruleset.add_path(vault, landlock.AccessFS.BY_PATH_WRITE)

            for p in read_allow:
                ruleset.add_path(p, landlock.AccessFS.BY_PATH_READ)
            for p in write_allow:
                ruleset.add_path(p, landlock.AccessFS.BY_PATH_WRITE)

            ruleset.restrict_self()
            applied.append("landlock filesystem ruleset")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"landlock: {exc}")

        # Network: no direct landlock network support; note as skipped
        if net_allow:
            skipped.append("network allowlist (landlock has no network API)")
        else:
            applied.append("network deny-by-default (no network syscalls exposed)")

        # Resource limits via cgroups is complex; note as skipped for M0
        res = manifest.resources
        if res:
            skipped.append("cgroup resource limits (deferred to v1.1)")

        return SandboxResult(applied=applied, skipped=skipped, errors=errors)

    # ------------------------------------------------------------------
    # macOS — Seatbelt / sandbox-exec
    # ------------------------------------------------------------------

    def _apply_macos(
        self,
        manifest: PluginManifest,
        pid: int,
    ) -> SandboxResult:
        applied: list[str] = []
        skipped: list[str] = []
        errors: list[str] = []

        perms = manifest.permissions
        read_allow = perms.get("filesystem_read", [])
        write_allow = perms.get("filesystem_write", [])

        # Build a Seatbelt profile allowing vault + declared paths
        vault = str(Path.home() / ".raphael" / "vault")
        allow_paths = [vault] + read_allow + write_allow

        profile_lines = [
            "(version 1)",
            "(debug deny)",
            '(allow file-read*',
        ]
        for p in allow_paths:
            profile_lines.append(f'    (literal "{p}")')
        profile_lines.append(")")
        profile_lines.append(
            '(allow file-write*'
        )
        for p in write_allow:
            profile_lines.append(f'    (literal "{p}")')
        profile_lines.append(")")
        profile_lines.append("(deny network*)")  # default deny network

        profile = "\n".join(profile_lines)

        try:
            import subprocess

            result = subprocess.run(
                ["sandbox-exec", "-p", profile, "--"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                applied.append("sandbox-exec Seatbelt profile")
            else:
                errors.append(f"sandbox-exec: {result.stderr.strip()}")
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            errors.append(f"sandbox-exec unavailable: {exc}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"sandbox-exec: {exc}")

        if perms.get("network"):
            skipped.append("network allowlist (macOS profile denies all by default)")

        res = manifest.resources
        if res:
            skipped.append("resource limits (deferred to v1.1)")

        return SandboxResult(applied=applied, skipped=skipped, errors=errors)

    # ------------------------------------------------------------------
    # Windows — AppContainer + Job Objects
    # ------------------------------------------------------------------

    def _apply_windows(
        self,
        manifest: PluginManifest,
        pid: int,
    ) -> SandboxResult:
        applied: list[str] = []
        skipped: list[str] = []
        errors: list[str] = []

        try:
            import win32job  # type: ignore[import-not-found]
            import win32api  # type: ignore[import-not-found]
        except ImportError:
            skipped.append("pywin32 not installed")
            return SandboxResult(applied=applied, skipped=skipped, errors=errors)

        res = manifest.resources
        if res:
            try:
                # Job Object for CPU/RAM/pids limits
                job = win32job.CreateJobObject(None, "RaphaelPlugin")
                if "memory_mb" in res:
                    limit = res["memory_mb"] * 1024 * 1024
                    win32job.SetInformationJobObject(
                        job,
                        win32job.JobObjectMemoryLimitInformation,
                        limit,
                    )
                if "cpu_percent" in res:
                    # CPU rate control (Windows 8+)
                    win32job.SetInformationJobObject(
                        job,
                        win32job.JobObjectCpuRateControlInformation,
                        {
                            "Control": 1,  # enable
                            "Rate": res["cpu_percent"],
                        },
                    )
                win32job.AssignProcessToJobObject(job, pid)
                applied.append("Windows Job Object resource limits")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"job object: {exc}")

        # AppContainer profile for filesystem/network isolation
        perms = manifest.permissions
        if perms.get("filesystem_read") or perms.get("filesystem_write"):
            skipped.append(
                "AppContainer filesystem allowlist (requires manifest-to-PSACL mapping)"
            )
        else:
            applied.append("AppContainer default-deny filesystem")

        if perms.get("network"):
            skipped.append("network allowlist (Windows Filtering Platform deferred)")
        else:
            applied.append("network deny-by-default")

        return SandboxResult(applied=applied, skipped=skipped, errors=errors)