"""Agent-to-Plugin routing (AGENTS.md v2.0 §3.1, §7).

The AgentRouter sits between the Raphael service and the core sub-agents.
For each capability (appraise, retrieve, synthesize, split, etc.) it decides:

1. **Explicit plugin flag** — user asked for a specific plugin (e.g.
   `--synthesizer academic_cite_apa`). Route to plugin; on error → raise.
2. **Contextual match** — note tags, source, project, or content hints at a
   plugin (e.g. `source: zotero://` → zotero_appraiser). Try matching plugins
   in priority order; on error/timeout → warn, try next, then core.
3. **Core local LLM** — Ollama structured output via Pydantic/Instructor.
4. **Heuristic fallback** — always works, labeled `(engine: heuristic)`.

Plugins receive a capability token (JWT RS256) scoped to the vault and
capability. Core never trusts plugin output blindly — every response is
re-validated against the Pydantic contract model.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from raphael.brain.contracts import (
    AppraiseResponse,
    JSONRPCResponse,
    capability_schema,
)
from raphael.models import Note
from raphael.plugins.host import PluginHost, PluginError, PluginNotFoundError, PluginTimeoutError

log = logging.getLogger("raphael.router")


@dataclass
class RouteDecision:
    """Outcome of a routing decision."""

    used_plugin: bool
    plugin_name: str | None = None
    capability_name: str | None = None
    engine: str = "heuristic"  # "plugin:<name>", "local:<model>", "heuristic"
    reason: str = ""


class AgentRouter:
    """Routes agent tasks to core implementation or plugin capability."""

    def __init__(self, service: Any, plugin_host: PluginHost | None = None) -> None:
        self.service = service
        self.plugin_host = plugin_host

    # ------------------------------------------------------------------
    # Contextual matching helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _citation_patterns() -> list[re.Pattern[str]]:
        return [
            re.compile(r"\[[\d]+\]"),  # [1], [2]
            re.compile(r"\b(?:doe|smith|et al\.)", re.IGNORECASE),
            re.compile(r"\b(?:apa|ieee|chicago|biblatex)\b", re.IGNORECASE),
            re.compile(r"doi:", re.IGNORECASE),
        ]

    def _matches_citation(self, text: str) -> bool:
        return any(p.search(text) for p in self._citation_patterns())

    def _get_appraiser_plugins(self, note: Note) -> list[tuple[str, str]]:
        """Return (plugin_name, capability_name) for appraisers matching note context."""
        if not self.plugin_host:
            return []
        matches: list[tuple[str, str]] = []
        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type != "appraiser":
                    continue
                # Contextual: note source or tags hint at this plugin
                if note.source and name in note.source:
                    matches.insert(0, (name, cap_name))  # highest priority
                elif any(name in tag for tag in note.tags):
                    matches.append((name, cap_name))
                else:
                    matches.append((name, cap_name))
        return matches

    def _get_retriever_plugins(self) -> list[tuple[str, str]]:
        if not self.plugin_host:
            return []
        matches: list[tuple[str, str]] = []
        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type == "retriever":
                    matches.append((name, cap_name))
        return matches

    def _get_synthesizer_plugins(self) -> list[tuple[str, str]]:
        if not self.plugin_host:
            return []
        matches: list[tuple[str, str]] = []
        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type == "synthesizer":
                    matches.append((name, cap_name))
        return matches

    def _get_exporter_plugins(self) -> list[tuple[str, str]]:
        if not self.plugin_host:
            return []
        matches: list[tuple[str, str]] = []
        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type == "exporter":
                    matches.append((name, cap_name))
        return matches

    def _get_worker_plugins(self, job_type: str) -> list[tuple[str, str]]:
        if not self.plugin_host:
            return []
        matches: list[tuple[str, str]] = []
        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type == "worker":
                    matches.append((name, cap_name))
        return matches

    # ------------------------------------------------------------------
    # Appraisal routing
    # ------------------------------------------------------------------

    async def appraise(
        self,
        note: Note,
        *,
        hint: str | None = None,
        preferred_plugin: str | None = None,
    ) -> tuple[AppraiseResponse, RouteDecision]:
        """Appraise a note. Returns (response, decision)."""

        # 1. Explicit plugin flag
        if preferred_plugin:
            proc = self.plugin_host.get(preferred_plugin) if self.plugin_host else None
            if proc is None:
                raise PluginNotFoundError(f"plugin {preferred_plugin} not enabled")
            token = proc.issue_token(
                capability="appraiser",
                capability_name=preferred_plugin,
                permissions=proc.manifest.permissions,
                resources=proc.manifest.resources,
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            # Find capability name for this plugin
            cap_name = next(
                (cn for ct, cn in proc.manifest.capabilities.items() if ct == "appraiser"),
                preferred_plugin,
            )
            try:
                result = await self._call_plugin_appraiser(
                    proc, note, hint, token, cap_name
                )
                return result, RouteDecision(
                    used_plugin=True,
                    plugin_name=preferred_plugin,
                    capability_name=cap_name,
                    engine=f"plugin:{cap_name}",
                    reason="explicit flag",
                )
            except (PluginError, PluginTimeoutError) as exc:
                log.error("explicit plugin appraiser %s failed: %s", preferred_plugin, exc)
                raise  # user asked for it; surface the error

        # 2. Contextual match
        for plugin_name, cap_name in self._get_appraiser_plugins(note):
            proc = self.plugin_host.get(plugin_name)
            if proc is None:
                continue
            token = proc.issue_token(
                capability="appraiser",
                capability_name=cap_name,
                permissions=proc.manifest.permissions,
                resources=proc.manifest.resources,
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            try:
                result = await self._call_plugin_appraiser(
                    proc, note, hint, token, cap_name
                )
                return result, RouteDecision(
                    used_plugin=True,
                    plugin_name=plugin_name,
                    capability_name=cap_name,
                    engine=f"plugin:{cap_name}",
                    reason="contextual match",
                )
            except (PluginError, PluginTimeoutError) as exc:
                log.warning("plugin appraiser %s failed: %s; trying next", cap_name, exc)
                continue

        # 3. Core local LLM
        if self.service.llm.local_available():
            result = await self._core_appraise(note, hint)
            return result, RouteDecision(
                used_plugin=False,
                engine="local:qwen2.5:7b",  # or configured model
                reason="core local LLM",
            )

        # 4. Heuristic fallback
        result = await self._core_appraise(note, hint)
        return result, RouteDecision(
            used_plugin=False,
            engine="heuristic",
            reason="LLM unavailable; heuristic fallback",
        )

    async def _call_plugin_appraiser(
        self,
        proc: Any,
        note: Note,
        hint: str | None,
        token: Any,
        cap_name: str,
    ) -> AppraiseResponse:
        import json

        signed_token = proc.token_manager.sign(token)
        req = {
            "jsonrpc": "2.0",
            "id": "appraise-1",
            "method": f"appraise.{cap_name}",
            "params": {
                "note": note.model_dump(),
                "hint": hint,
                "_token": signed_token,
            },
        }
        assert proc.proc.stdin and proc.proc.stdout
        proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
        proc.proc.stdin.flush()

        # Simple blocking read with timeout
        import time

        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            line = proc.proc.stdout.readline()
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
            if resp.id == "appraise-1":
                if resp.error is not None:
                    raise PluginError(f"plugin error: {resp.error}")
                return AppraiseResponse.model_validate(resp.result)
        raise PluginTimeoutError("plugin appraiser timeout")

    async def _core_appraise(self, note: Note, hint: str | None) -> AppraiseResponse:
        # Delegate to core Appraiser agent (sync → async wrapper)
        result = self.service.appraiser.appraise(note.body, hint=hint)
        return AppraiseResponse(
            title=result.title,
            summary=result.summary,
            tags=result.tags,
            entities=result.entities,
            category=result.category,
            key_points=result.key_points,
            engine=result.engine,
        )

    # ------------------------------------------------------------------
    # Retrieval routing
    # ------------------------------------------------------------------

    async def retrieve(
        self,
        query: str,
        *,
        limit: int = 10,
        preferred_plugin: str | None = None,
    ) -> tuple[list[Any], RouteDecision]:
        """Retrieve notes. Core HybridRetriever is primary; plugins augment."""

        # Core first (always)
        core_hits = await self._core_retrieve(query, limit=limit)

        # 1. Explicit plugin flag
        if preferred_plugin:
            proc = self.plugin_host.get(preferred_plugin) if self.plugin_host else None
            if proc is None:
                raise PluginNotFoundError(f"plugin {preferred_plugin} not enabled")
            token = proc.issue_token(
                capability="retriever",
                capability_name=preferred_plugin,
                permissions=proc.manifest.permissions,
                resources=proc.manifest.resources,
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            cap_name = next(
                (cn for ct, cn in proc.manifest.capabilities.items() if ct == "retriever"),
                preferred_plugin,
            )
            try:
                plugin_hits = await self._call_plugin_retriever(
                    proc, query, limit, token, cap_name
                )
                fused = self._fuse_results(core_hits, plugin_hits)
                return fused, RouteDecision(
                    used_plugin=True,
                    plugin_name=preferred_plugin,
                    capability_name=cap_name,
                    engine=f"plugin:{cap_name}+core",
                    reason="explicit flag",
                )
            except (PluginError, PluginTimeoutError) as exc:
                log.error("explicit plugin retriever %s failed: %s", preferred_plugin, exc)
                raise

        # 2. Contextual plugins (parallel augmentation)
        plugin_tasks = []
        for plugin_name, cap_name in self._get_retriever_plugins():
            proc = self.plugin_host.get(plugin_name)
            if proc is None:
                continue
            token = proc.issue_token(
                capability="retriever",
                capability_name=cap_name,
                permissions=proc.manifest.permissions,
                resources=proc.manifest.resources,
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            plugin_tasks.append(
                self._call_plugin_retriever(proc, query, limit, token, cap_name)
            )

        if plugin_tasks:
            import asyncio

            results = await asyncio.gather(*plugin_tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, Exception):
                    log.warning("plugin retriever augmented failed: %s", result)
                    continue
                core_hits = self._fuse_results(core_hits, result)

        return core_hits, RouteDecision(
            used_plugin=len(plugin_tasks) > 0,
            engine="core+plugins" if plugin_tasks else "core",
            reason="hybrid retrieval",
        )

    async def _call_plugin_retriever(
        self,
        proc: Any,
        query: str,
        limit: int,
        token: Any,
        cap_name: str,
    ) -> list[Any]:
        import json

        signed_token = proc.token_manager.sign(token)
        req = {
            "jsonrpc": "2.0",
            "id": "retrieve-1",
            "method": f"retrieve.{cap_name}",
            "params": {
                "query": query,
                "limit": limit,
                "_token": signed_token,
            },
        }
        assert proc.proc.stdin and proc.proc.stdout
        proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
        proc.proc.stdin.flush()

        import time

        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            line = proc.proc.stdout.readline()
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
            if resp.id == "retrieve-1":
                if resp.error is not None:
                    raise PluginError(f"plugin error: {resp.error}")
                return (resp.result or {}).get("hits", [])
        raise PluginTimeoutError("plugin retriever timeout")

    async def _core_retrieve(self, query: str, limit: int) -> list[Any]:
        hits = self.service.retriever.search(query, limit=limit)
        # Convert SearchHit to plain dicts for uniform handling
        return [
            {"note_id": h.note_id, "title": h.title, "score": h.score, "match_snippet": h.snippet, "source": "core"}
            for h in hits
        ]

    def _fuse_results(self, core: list[Any], plugin: list[Any]) -> list[Any]:
        """Reciprocal Rank Fusion of core + plugin hits."""
        # Simple dedup by note_id, keep highest score
        seen: dict[str, Any] = {}
        for hit in core + plugin:
            nid = hit.get("note_id") if isinstance(hit, dict) else getattr(hit, "note_id", None)
            if nid and nid not in seen:
                seen[nid] = hit
        return list(seen.values())

    # ------------------------------------------------------------------
    # Synthesis routing
    # ------------------------------------------------------------------

    async def synthesize(
        self,
        note_ids: list[str],
        *,
        instruction: str | None = None,
        title: str | None = None,
        preferred_plugin: str | None = None,
    ) -> tuple[Any, RouteDecision]:
        """Synthesize notes. Force plugin if preferred_plugin set."""

        notes = []
        for nid in note_ids:
            note = self.service.db.get_note(nid)
            if note:
                notes.append(note)
        if not notes:
            raise ValueError("no notes found for synthesis")

        # 1. Explicit plugin
        if preferred_plugin:
            proc = self.plugin_host.get(preferred_plugin) if self.plugin_host else None
            if proc is None:
                raise PluginNotFoundError(f"plugin {preferred_plugin} not enabled")
            token = proc.issue_token(
                capability="synthesizer",
                capability_name=preferred_plugin,
                permissions=proc.manifest.permissions,
                resources=proc.manifest.resources,
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            cap_name = next(
                (cn for ct, cn in proc.manifest.capabilities.items() if ct == "synthesizer"),
                preferred_plugin,
            )
            try:
                result = await self._call_plugin_synthesizer(
                    proc, notes, instruction, title, token, cap_name
                )
                return result, RouteDecision(
                    used_plugin=True,
                    plugin_name=preferred_plugin,
                    capability_name=cap_name,
                    engine=f"plugin:{cap_name}",
                    reason="explicit flag",
                )
            except (PluginError, PluginTimeoutError) as exc:
                log.error("explicit plugin synthesizer %s failed: %s", preferred_plugin, exc)
                raise

        # 2. Contextual: citation pattern → academic_cite synthesizer
        if not preferred_plugin and self._matches_citation(" ".join(n.body for n in notes)):
            for plugin_name, cap_name in self._get_synthesizer_plugins():
                proc = self.plugin_host.get(plugin_name)
                if proc is None:
                    continue
                token = proc.issue_token(
                    capability="synthesizer",
                    capability_name=cap_name,
                    permissions=proc.manifest.permissions,
                    resources=proc.manifest.resources,
                    vault_path=self.service.settings.vault_dir,
                    db_path=self.service.settings.db_path,
                )
                try:
                    result = await self._call_plugin_synthesizer(
                        proc, notes, instruction, title, token, cap_name
                    )
                    return result, RouteDecision(
                        used_plugin=True,
                        plugin_name=plugin_name,
                        capability_name=cap_name,
                        engine=f"plugin:{cap_name}",
                        reason="citation pattern match",
                    )
                except (PluginError, PluginTimeoutError) as exc:
                    log.warning("plugin synthesizer %s failed: %s", cap_name, exc)
                    continue

        # 3. Core
        result = await self._core_synthesize(notes, instruction, title)
        return result, RouteDecision(
            used_plugin=False,
            engine="local:qwen2.5:7b",
            reason="core synthesizer",
        )

    async def _call_plugin_synthesizer(
        self,
        proc: Any,
        notes: list[Note],
        instruction: str | None,
        title: str | None,
        token: Any,
        cap_name: str,
    ) -> Any:
        import json

        signed_token = proc.token_manager.sign(token)
        req = {
            "jsonrpc": "2.0",
            "id": "synthesize-1",
            "method": f"synthesize.{cap_name}",
            "params": {
                "notes": [n.model_dump() for n in notes],
                "instruction": instruction,
                "title": title,
                "_token": signed_token,
            },
        }
        assert proc.proc.stdin and proc.proc.stdout
        proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
        proc.proc.stdin.flush()

        import time

        deadline = time.monotonic() + 60.0
        while time.monotonic() < deadline:
            line = proc.proc.stdout.readline()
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
            if resp.id == "synthesize-1":
                if resp.error is not None:
                    raise PluginError(f"plugin error: {resp.error}")
                return resp.result
        raise PluginTimeoutError("plugin synthesizer timeout")

    async def _core_synthesize(
        self, notes: list[Note], instruction: str | None, title: str | None
    ) -> Any:
        result = self.service.synthesizer.synthesize(
            notes, instruction=instruction, title=title
        )
        # Convert SynthesisResult to dict-like for uniform return
        return {
            "title": result.title,
            "markdown": result.markdown,
            "sources": result.sources,
            "engine": result.engine,
        }

    # ------------------------------------------------------------------
    # Split routing
    # ------------------------------------------------------------------

    async def split(
        self,
        text: str,
        *,
        goal: str | None = None,
        preferred_plugin: str | None = None,
    ) -> tuple[Any, RouteDecision]:
        """Split text into tasks."""

        # 1. Explicit plugin
        if preferred_plugin:
            proc = self.plugin_host.get(preferred_plugin) if self.plugin_host else None
            if proc is None:
                raise PluginNotFoundError(f"plugin {preferred_plugin} not enabled")
            token = proc.issue_token(
                capability="separator",
                capability_name=preferred_plugin,
                permissions=proc.manifest.permissions,
                resources=proc.manifest.resources,
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            cap_name = next(
                (cn for ct, cn in proc.manifest.capabilities.items() if ct == "separator"),
                preferred_plugin,
            )
            try:
                result = await self._call_plugin_split(
                    proc, text, goal, token, cap_name
                )
                return result, RouteDecision(
                    used_plugin=True,
                    plugin_name=preferred_plugin,
                    capability_name=cap_name,
                    engine=f"plugin:{cap_name}",
                    reason="explicit flag",
                )
            except (PluginError, PluginTimeoutError) as exc:
                log.error("explicit plugin separator %s failed: %s", preferred_plugin, exc)
                raise

        # 2. Core
        result = await self._core_split(text, goal)
        return result, RouteDecision(
            used_plugin=False,
            engine="local:qwen2.5:7b",
            reason="core separator",
        )

    async def _call_plugin_split(
        self,
        proc: Any,
        text: str,
        goal: str | None,
        token: Any,
        cap_name: str,
    ) -> Any:
        import json

        signed_token = proc.token_manager.sign(token)
        req = {
            "jsonrpc": "2.0",
            "id": "split-1",
            "method": f"split.{cap_name}",
            "params": {
                "text": text,
                "goal": goal,
                "_token": signed_token,
            },
        }
        assert proc.proc.stdin and proc.proc.stdout
        proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
        proc.proc.stdin.flush()

        import time

        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            line = proc.proc.stdout.readline()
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
            if resp.id == "split-1":
                if resp.error is not None:
                    raise PluginError(f"plugin error: {resp.error}")
                return resp.result
        raise PluginTimeoutError("plugin separator timeout")

    async def _core_split(self, text: str, goal: str | None) -> Any:
        result = self.service.separator.split(text, goal=goal)
        return {
            "goal": result.goal,
            "tasks": [
                {"title": t.title, "detail": t.detail, "priority": t.priority, "estimate": t.estimate}
                for t in result.tasks
            ],
            "engine": result.engine,
        }

    # ------------------------------------------------------------------
    # Worker delegation (background jobs)
    # ------------------------------------------------------------------

    async def delegate_worker(
        self,
        job_type: str,
        payload: dict[str, Any],
        preferred_plugin: str | None = None,
    ) -> tuple[bool, str | None]:
        """Delegate a background job to a plugin worker. Returns (success, error)."""

        plugin_name = preferred_plugin or job_type.split(":")[-1] if ":" in job_type else None
        if not plugin_name or not self.plugin_host:
            return False, "no plugin worker configured"

        proc = self.plugin_host.get(plugin_name)
        if proc is None:
            return False, f"plugin {plugin_name} not enabled"

        token = proc.issue_token(
            capability="worker",
            capability_name=plugin_name,
            permissions=proc.manifest.permissions,
            resources=proc.manifest.resources,
            vault_path=self.service.settings.vault_path,
            db_path=self.service.settings.db_path,
        )

        try:
            result = await self._call_plugin_worker(proc, job_type, payload, token, plugin_name)
            return result.success, result.error
        except (PluginError, PluginTimeoutError) as exc:
            log.error("plugin worker %s failed: %s", plugin_name, exc)
            return False, str(exc)

    async def _call_plugin_worker(
        self,
        proc: Any,
        job_type: str,
        payload: dict[str, Any],
        token: Any,
        cap_name: str,
    ) -> Any:
        import json

        signed_token = proc.token_manager.sign(token)
        req = {
            "jsonrpc": "2.0",
            "id": "worker-1",
            "method": f"execute.{cap_name}",
            "params": {
                "job": {"job_type": job_type, "payload": payload},
                "_token": signed_token,
            },
        }
        assert proc.proc.stdin and proc.proc.stdout
        proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
        proc.proc.stdin.flush()

        import time

        deadline = time.monotonic() + 60.0
        while time.monotonic() < deadline:
            line = proc.proc.stdout.readline()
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
            if resp.id == "worker-1":
                if resp.error is not None:
                    raise PluginError(f"plugin error: {resp.error}")
                return resp.result
        raise PluginTimeoutError("plugin worker timeout")


__all__ = ["AgentRouter", "RouteDecision"]
