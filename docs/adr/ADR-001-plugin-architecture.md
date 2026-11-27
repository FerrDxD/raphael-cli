# ADR-001: Plugin Architecture — MCP-Compatible JSON-RPC over stdio

**Status:** Accepted
**Date:** 2026-11-27
**Deciders:** Core Team (Initial)
**Tags:** architecture, plugin, extensibility, mcp, sandbox

---

## Context

Project RAPHAEL aims to become an **Ecosystem Leader** open source project (per PRD v3.0). A critical requirement is a **plugin architecture** that allows third-party developers to extend RAPHAEL's capabilities (custom appraisers, retrievers, synthesizers, workers, TUI panels, sync backends) without forking the core.

Key constraints:
1. **Local-First:** Plugins must work 100% offline, no required network calls.
2. **Security:** Plugins are untrusted code; must be sandboxed (filesystem, network, resources).
3. **Language Agnostic:** Plugins should be writable in Python, TypeScript, Rust, Go, or any language that can speak JSON-RPC over stdio.
4. **MCP Compatibility:** The protocol should align with Model Context Protocol (MCP) for interoperability with the broader AI tool ecosystem.
5. **Stable API:** Core must maintain backward compatibility; plugins must declare capability requirements via SemVer.

---

## Decision

We adopt a **Plugin Architecture based on JSON-RPC 2.0 over stdio (subprocess)**, with the following characteristics:

### 1. Protocol: JSON-RPC 2.0 over stdio
- Each plugin runs as a separate subprocess (spawned by the daemon).
- Communication: line-delimited JSON-RPC 2.0 messages on stdin/stdout.
- Stderr reserved for plugin logs (captured by daemon, forwarded to `raphaeld` logs).
- Request/Response correlation via `id` field (integer or string).

### 2. Capability-Based Interface
Plugins declare capabilities in `raphael-plugin.toml` manifest:
```toml
[capabilities]
appraisers = ["custom_name"]
retrievers = ["custom_name"]
synthesizers = ["custom_name"]
workers = ["custom_name"]
tui_panels = ["custom_name"]
```
Core discovers plugins at startup, validates manifest, spawns subprocess, and registers capabilities.

### 3. Sandbox Model (Progressive Enhancement)
| Layer | Mechanism | Status |
| :--- | :--- | :--- |
| **Process Isolation** | Separate subprocess per plugin (always) | **Mandatory** |
| **Resource Limits** | cgroups v2 (Linux) / Job Objects (Windows) — CPU, RAM, pids, time | **Target v1.1** |
| **Filesystem Allowlist** | `permissions.filesystem_read/write` in manifest — enforced via `landlock` (Linux) / `sandbox-exec` (macOS) / `AppContainer` (Windows) | **Target v1.1** |
| **Network Allowlist** | `permissions.network` — enforced via eBPF (Linux) / `pf` (macOS) / `WFP` (Windows) | **Target v1.2** |
| **Capability Tokens** | Plugin receives signed JWT per capability; core verifies on each call | **Target v1.0** |

### 4. Plugin Lifecycle
1. **Discovery:** Scan `~/.raphael/plugins/` (local) + remote registry index (optional, opt-in).
2. **Validation:** Parse `raphael-plugin.toml`, check SemVer compatibility (`raphael_version` constraint).
3. **Spawn:** Daemon spawns plugin subprocess with env vars: `RAPHAEL_PLUGIN_NAME`, `RAPHAEL_SOCKET_PATH` (for future Unix socket migration), `RAPHAEL_CAPABILITY_TOKENS`.
4. **Handshake:** Plugin sends `initialize` request with its manifest hash; core responds with `initialized` + capability tokens.
5. **Operation:** Core routes requests to plugin via JSON-RPC (e.g., `appraise`, `retrieve`, `synthesize`).
6. **Shutdown:** Core sends `shutdown` request; plugin has 5s to cleanup; then `SIGTERM`/`SIGKILL`.

### 5. Core Plugin Pack (Batteries Included)
The following plugins are maintained in the core repo (monorepo `plugins/` directory) and bundled with binary releases:
- `raphael-plugin-zotero` — Academic reference management
- `raphael-plugin-obsidian` — Obsidian vault import/sync
- `raphael-plugin-scrivener` — Scrivener project import/export
- `raphael-plugin-academic-cite` — Citation format synthesizers (APA, IEEE, Chicago, BibLaTeX)
- `raphael-plugin-screenplay` — Screenplay format (Fountain → PDF/Final Draft)
- `raphael-plugin-git-sync` — Git-based vault sync (multi-device, conflict resolution)

Third-party plugins are published to the **Plugin Registry** (GitHub Pages + JSON index) and installed via `rph plugin install <name>`.

---

## Consequences

### Positive
- **True Extensibility:** Users can add domain-specific intelligence without core changes.
- **Language Freedom:** Plugin authors use their preferred language (Python, TS, Rust, Go).
- **Security by Default:** Process isolation + progressive sandboxing limits blast radius.
- **MCP Alignment:** Interoperable with Claude Desktop, Zed, and other MCP hosts.
- **Clear Boundaries:** Capability manifest makes plugin scope explicit and auditable.

### Negative
- **Complexity:** Daemon must manage subprocess lifecycle, health checks, timeouts, crashes.
- **Performance Overhead:** JSON-RPC serialization + subprocess hop adds ~5-15ms per call.
- **Debugging Difficulty:** Plugin bugs manifest in separate process; need structured logging correlation.
- **Windows Sandbox Gaps:** Landlock/AppContainer parity requires OS-version-dependent code paths.

### Risks & Mitigations
| Risk | Mitigation |
| :--- | :--- |
| Plugin API instability breaks ecosystem | Strict SemVer for plugin protocol; contract testing in CI; 6-month deprecation window |
| Malicious plugin exfiltrates data | Sandbox enforcement (filesystem/network allowlist); capability tokens; plugin registry review |
| Plugin crashes stall daemon | Supervisor pattern: daemon monitors plugin health; auto-restart on crash (max 3x); circuit breaker |
| Version skew (core vs plugin) | `raphael_version` constraint in manifest; `rph doctor` validates compatibility; registry pins compatible versions |

---

## Alternatives Considered

| Alternative | Rejected Because |
| :--- | :--- |
| **In-process Python plugins (importlib)** | No isolation; single language; crashes take down daemon; no MCP interoperability |
| **WebAssembly (wasm) plugins** | Immature tooling for non-Rust languages; no native filesystem/network access; debugging harder |
| **HTTP/Unix Socket long-lived server** | Higher complexity (service discovery, auth, connection management); stdio is simpler for CLI tools |
| **MCP over HTTP/SSE** | Designed for remote servers; overkill for local plugins; stdio is native to subprocess model |

---

## Implementation Notes

- **Core Types:** `PluginManifest`, `CapabilityToken`, `PluginProcess`, `PluginRegistry` in `src/raphael/plugins/`.
- **Daemon Integration:** `PluginHost` class manages spawn/handshake/routing/shutdown; integrated into `raphaeld` startup.
- **CLI Commands:** `rph plugin install|list|remove|info|publish|init` (see `DESIGN.md` v2).
- **Testing:** Contract tests via `schemathesis` against JSON Schema for each capability method; integration tests with real plugin subprocesses.
- **Documentation:** `docs/guides/plugin-development.md`, `docs/reference/plugin-api.md`, PDK template repo.

---

## Related Documents
- `PRD.md` §10 (Plugin Architecture Specification)
- `ARCHITECT.md` v2 (Plugin Host, Sandbox Manager, Registry Client)
- `DESIGN.md` v2 (Plugin CLI, Manifest Schema, PDK)
- `GOVERNANCE.md` (Plugin Review Process, Registry Curation)
- `pdk/raphael-plugin-schema.json` (authoritative JSON Schema for manifest)