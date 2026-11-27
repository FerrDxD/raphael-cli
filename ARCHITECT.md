# System Architecture Document: Project RAPHAEL (CLI Edition) v2.0
**Responsive Autonomous Personal Hub for Analytical & Executive Logic**

* **Versi Dokumen:** 2.0.0 — Plugin Architecture & Ecosystem Ready
* **Status:** Approved Blueprint (Aligned with PRD v3.0)
* **Pola Arsitektur:** Local-First, Event-Driven Daemon + Thin CLI Client + **Plugin Host (JSON-RPC over stdio)**
* **Target Lingkungan:** Single-User Local Machine (Linux / macOS / Windows)
* **Referensi:** PRD v3.0 §4, §7, §10, §11, §14, §15, §16

---

## 1. Analisis & Keputusan Pemilihan Bahasa (Tech Stack Justification) — *Unchanged*

> Keputusan **Python 3.12+ (managed by `uv`)** tetap berlaku. Alasan utama: ekosistem AI/LLM terlengkap, ekstraksi dokumen (PDF/XLSX/DOCX) paling matang, kurva pembelajaran terendah untuk kontributor open source. Kelemahan *cold-start* CLI diatasi dengan **Client-Daemon Architecture** (lihat §3).

**Tambahan untuk v2.0 (Plugin & Distribution):**
| Kebutuhan | Solusi | Alasan |
| :--- | :--- | :--- |
| **Single Binary Distribution** | **Nuitka** (commercial-grade) / PyInstaller (fallback) | Nuitka: compilasi C-level, startup < 50ms, binary < 50MB, reproducible builds. PyInstaller: fallback compatibilitas. |
| **Plugin Sandbox (Linux)** | **Landlock LSM** (via `python-landlock`) | Kernel-level filesystem restriction, no root, stable API since Linux 5.13. |
| **Plugin Sandbox (Windows)** | **AppContainer / Job Objects** (via `pywin32` + custom) | Native Windows sandbox, resource limits (CPU, RAM, pids). |
| **Plugin Sandbox (macOS)** | **sandbox-exec / Seatbelt** (via `subprocess`) | Apple-native, profile-based allowlist. |
| **Capability Tokens** | **JWT RS256** (via `python-jose[cryptography]`) | Asymmetric signing, key rotation, standard verification. |
| **JSON-RPC 2.0** | **`jsonrpcserver` + `jsonrpcclient`** | Spec-compliant, async support, batch requests. |
| **i18n** | **`Fluent` (Project Fluent / `fluent.runtime`)** | Modern localization, gender/plural/select, compile-time validation. |
| **A11y (TUI)** | **Textual built-in** (AT-SPI, UIA, VoiceOver) + custom CSS | Semantic roles, live regions, high contrast, reduced motion. |
| **SBOM/Provenance** | **`syft` (CLI) + `slsa-framework/slsa-github-generator`** | CycloneDX/SPDX, SLSA Level 3 provenance attestation. |
| **Signing** | **`cosign` (keyless, OIDC) + `sigstore`** | Transparency log, keyless signing, `rph self-update` verification. |

---

## 2. Daftar Teknologi Utama (The Raphael Stack v2.0)

### Core (Existing — P0/P1)
| Layer | Teknologi | Versi Min | Catatan |
| :--- | :--- | :--- | :--- |
| **Package Manager** | `uv` | 0.4+ | Lockfile (`uv.lock`), workspace, tool install |
| **CLI Framework** | `Typer` | 0.12+ | Rich help, shell completion, async commands |
| **Terminal Formatting** | `Rich` | 13.7+ | Markdown, tables, syntax highlight, progress |
| **TUI Framework** | `Textual` | 0.60+ | CSS layout, bindings, widgets, snapshot testing |
| **Database** | `sqlite3` (stdlib) + `apsw` / `sqlite-vec` | 3.45+ / 0.1.6+ | FTS5, vec0 virtual tables, compiled extension |
| **File Watcher** | `watchdog` | 4.0+ | Cross-platform FS events, debouncing |
| **Local LLM Client** | `httpx` + custom | 0.27+ | Ollama API, streaming, timeout, retry |
| **Structured Output** | `Pydantic` + `Instructor` | 2.6+ / 1.5+ | JSON Schema validation, retry on failure |
| **Document Parsers** | `pypdf`, `python-docx`, `openpyxl` | Latest | PDF, DOCX, XLSX extraction |
| **Config** | `tomllib` (stdlib) + `tomli-w` | 3.11+ | TOML config, merge defaults |
| **Logging** | `structlog` | 24.1+ | Structured JSON logs, context binding |

### Plugin & Ecosystem (New — P2/P3)
| Layer | Teknologi | Versi Min | Catatan |
| :--- | :--- | :--- | :--- |
| **JSON-RPC 2.0** | `jsonrpcserver` + `jsonrpcclient` | 5.0+ / 0.11+ | Spec-compliant, async, batch, notifications |
| **Plugin Sandbox (Linux)** | `python-landlock` | 0.4+ | Landlock LSM rules, no root required |
| **Plugin Sandbox (Windows)** | `pywin32` + custom Job Objects | 306+ | AppContainer, CPU/RAM/pids limits |
| **Plugin Sandbox (macOS)** | `subprocess` + `sandbox-exec` | stdlib | Seatbelt profiles, allowlist paths |
| **Capability Tokens** | `python-jose[cryptography]` | 3.3+ | JWT RS256, JWKS rotation, audience validation |
| **Plugin Registry Client** | `httpx` + custom | 0.27+ | GitHub Pages JSON index, signature verification |
| **Binary Builder** | `Nuitka` (primary) / `PyInstaller` | 2.0+ / 6.0+ | Deterministic, stripped, cross-compile (limited) |
| **Auto-Updater** | Custom (`rph self-update`) | — | GitHub Releases API, cosign verify, bsdiff delta |
| **i18n Runtime** | `fluent.runtime` | 0.2+ | Fluent bundle, selector functions, fallback chain |
| **SBOM Generator** | `syft` (CI only) | — | CycloneDX JSON, SPDX tag-value, attached to release |
| **Provenance** | `slsa-github-generator` (CI only) | — | SLSA Level 3, GitHub OIDC, Sigstore bundle |

---

## 3. Diagram Arsitektur Sistem Tingkat Tinggi v2.0

```text
+-------------------------------------------------------------------------+
|                        USER TERMINAL ENVIRONMENT                        |
|                                                                         |
|   [ $ rph "ide baru" ]      [ $ rph ask "..." ]       [ $ rph tui ]     |
|     (Thin CLI Client)        (Query Interface)      (Textual Dashboard) |
|   [ $ rph plugin install zotero ]  [ $ rph self-update ]                |
|        (Plugin Manager)         (Auto-Updater)                          |
+-------------+------------------------+-----------------------+----------+
              |                        |                       |
              +------------------------+-----------------------+
                                       | (Local IPC: Unix Socket / Named Pipe / HTTP FastAPI)
                                       v
+-------------------------------------------------------------------------+
|                    RAPHAEL DAEMON (`raphaeld` Service)                  |
|                                                                         |
|  +----------------------+  +--------------------+  +-----------------+  |
|  | Command Router       |  | Background Queue   |  | Vault Watcher   |  |
|  | (Chant Annulment)    |  | (Parallel Process) |  | (Watchdog FS)   |  |
|  +----------+-----------+  +---------+----------+  +--------+--------+  |
|             |                        |                      |           |
|             v                        v                      v           |
|  +-------------------------------------------------------------------+  |
|  |                    CORE ORCHESTRATOR                              |  |
|  |  [Appraisal Engine] [Hybrid Retriever] [Synthesizer] [Separator]  |  |
|  +-------------------------------------------------------------------+  |
|             |                        |                      |           |
|             v                        v                      v           |
|  +----------------------+  +--------------------+  +-----------------+  |
|  | Plugin Host          |  | Sync Engine        |  | Binary Updater  |  |
|  | (JSON-RPC stdio)     |  | (Git + Plugins)    |  | (cosign/bsdiff) |  |
|  +----------+-----------+  +---------+----------+  +--------+--------+  |
|             |                        |                      |           |
|             v                        v                      v           |
|  +-------------------------------------------------------------------+  |
|  |              SANDBOX MANAGER (per-OS)                             |  |
|  |  [Landlock] [AppContainer] [Seatbelt] [Resource Limits]           |  |
|  +-------------------------------------------------------------------+  |
+---------------------|------------------------|--------------------------+
                      |                        |                        |
        +-------------+                        +--------------+          |
        | (SQL / File IO)                                     |          | (Local API: 11434)
        v                                                     v          v
+-------------------------------------+       +---------------------------+  +------------------+
|      LOCAL STORAGE (`~/.raphael`)   |       |    LOCAL AI (OLLAMA)      |  | PLUGIN PROCESSES |
|                                     |       |                           |  | (subprocess each)|
|  1. Markdown Vault (`/vault/*.md`)  |       |  * LLM: Qwen2.5 / Llama3  |  |                  |
|  2. SQLite DB (`raphael.db`)        |       |  * Embed: bge-m3 / nomic  |  |  - Appraiser     |
|     - notes, FTS5, vec0             |       |                           |  |  - Retriever     |
|     - note_links, background_jobs   |       |  (Optional: Cloud Fallback)|  |  - Synthesizer   |
|     - plugins, sync_state, rules    |       |                           |  |  - Worker        |
|  3. Plugin Manifests (`/plugins/`)  |       |                           |  |  - TUI Panel     |
|  4. Config (`config.toml`)          |       |                           |  |  - Sync          |
|  5. Logs (`/logs/`)                 |       |                           |  |  - Exporter      |
+-------------------------------------+       +---------------------------+  +------------------+
```

---

## 4. Struktur Folder v2.0 (Monorepo + Plugin Host)

```
raphael-cli/
├── pyproject.toml                    # Workspace config (uv), dependencies, scripts
├── uv.lock                           # Locked dependencies (committed)
├── README.md
├── LICENSE
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── SECURITY.md
├── GOVERNANCE.md                     # NEW: Governance, RFC, Maintainer ladder
├── CHANGELOG.md                      # Keep a Changelog format
├── docs/
│   ├── PRD.md                        # v3.0 (this PRD)
│   ├── ARCHITECT.md                  # This file
│   ├── DESIGN.md                     # v2.0
│   ├── AGENTS.md                     # v2.0
│   ├── adr/
│   │   ├── template.md               # MADR template
│   │   ├── ADR-001-plugin-architecture.md
│   │   ├── ADR-002-local-first-sync.md
│   │   ├── ADR-003-agent-structured-output.md
│   │   └── ADR-004-tui-plugin-panels.md
│   ├── guides/                       # How-to guides (Docusaurus source)
│   ├── reference/                    # API reference (auto-generated)
│   └── docusaurus.config.ts          # Docusaurus v3 config
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                    # Test matrix, mutation, security, contract
│   │   ├── build-binary.yml          # Nuitka build matrix (linux/macos/windows)
│   │   ├── publish.yml               # PyPI, Homebrew, Scoop, Winget, AUR, Nix
│   │   ├── sbom-provenance.yml       # syft + slsa-github-generator + cosign
│   │   └── release.yml               # Staged rollout, changelog, artifacts
│   ├── ISSUE_TEMPLATE/
│   └── PULL_REQUEST_TEMPLATE/
├── plugins/                          # NEW: Core plugin pack (bundled in binary)
│   ├── raphael-plugin-zotero/
│   ├── raphael-plugin-obsidian/
│   ├── raphael-plugin-scrivener/
│   ├── raphael-plugin-academic-cite/
│   ├── raphael-plugin-screenplay/
│   └── raphael-plugin-git-sync/
├── pdk/                              # NEW: Plugin Development Kit
│   ├── template-python/
│   ├── template-typescript/
│   ├── template-rust/
│   └── raphael-plugin-schema.json    # JSON Schema for manifest
├── src/
│   └── raphael/
│       ├── __init__.py
│       ├── __version__.py            # Single source of truth (setuptools-scm)
│       ├── cli.py                    # Typer app + Chant Annulment + Plugin CLI
│       ├── tui.py                    # Textual dashboard + Plugin Panel API
│       ├── console.py                # Rich console helpers, themes, i18n
│       ├── config.py                 # Settings (Pydantic), TOML merge, validation
│       ├── models.py                 # Pydantic models (Note, Link, Job, PluginManifest, etc.)
│       ├── utils.py                  # Helpers (hash, truncate, keywords, etc.)
│       ├── i18n.py                   # NEW: Fluent bundle loader, locale resolution
│       ├── sandbox.py                # NEW: SandboxManager (per-OS implementation)
│       ├── plugins/
│       │   ├── __init__.py
│       │   ├── host.py               # PluginHost: spawn, handshake, route, lifecycle
│       │   ├── manifest.py           # PluginManifest parsing, validation, capabilities
│       │   ├── registry.py           # RegistryClient: index, install, verify, publish
│       │   ├── tokens.py             # CapabilityToken: JWT RS256, rotation, validation
│       │   └── pdk.py                # Plugin scaffold generator
│       ├── daemon/
│       │   ├── __init__.py
│       │   ├── server.py             # FastAPI server (local IPC), health, metrics
│       │   ├── watcher.py            # Watchdog FS watcher, debounced reindex
│       │   ├── worker.py             # Background job executor (FIFO, idle linking)
│       │   ├── control.py            # CLI control: start/stop/restart/status/logs
│       │   └── updater.py            # NEW: BinaryUpdater (cosign, bsdiff, staged rollout)
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── db.py                 # SQLite connection, FTS5, vec0, migrations
│       │   ├── vault.py              # Markdown + YAML FM read/write, content hash
│       │   ├── parsers.py            # PDF/DOCX/XLSX/CSV/JSON extractors
│       │   └── migrations.py         # NEW: Schema migrations (versioned SQL)
│       ├── brain/
│       │   ├── __init__.py
│       │   ├── llm.py                # Ollama client, streaming, fallback, cloud routing
│       │   ├── memory.py             # HybridRetriever (BM25 + vec + graph), RRF
│       │   ├── agents.py             # Core agents (Appraiser, Linker, Answerer, Synthesizer, Separator)
│       │   ├── router.py             # NEW: Agent-to-Plugin routing, capability injection
│       │   └── contracts.py          # NEW: JSON Schemas per capability (AppraisalResult, etc.)
│       ├── sync/
│       │   ├── __init__.py
│       │   ├── engine.py             # SyncEngine: Git backend + Plugin interface
│       │   ├── git.py                # GitSync: push/pull/status/conflict-resolve
│       │   └── cloud.py              # CloudSync plugin interface (Supabase, S3, WebDAV)
│       └── plugins/                  # Built-in plugin implementations (core pack)
           ├── zotero/
           ├── obsidian/
           ├── scrivener/
           ├── academic_cite/
           ├── screenplay/
           └── git_sync/
```

---

## 5. Format File Markdown (vault/*.md) — *Unchanged*

> Source of truth tetap file Markdown dengan YAML Frontmatter. Lihat `ARCHITECT.md` v1.0 §5.

---

## 6. Skema Database SQLite (raphael.db) v2.0

### Tabel Existing (P0/P1) — *Unchanged*
1. `notes` — Metadata & isi catatan
2. `notes_fts` — FTS5 virtual table (full-text search)
3. `note_embeddings` — vec0 virtual table (vector embeddings 768-dim)
4. `note_links` — Knowledge graph relations (similar, contradicts, expands_on)
5. `background_jobs` — Job queue (APPRAISE, EMBED, FIND_LINKS, SYNTHESIZE)

### Tabel Baru (P2/P3)

#### 6.1 `plugins` — Plugin Manifests & State
```sql
CREATE TABLE plugins (
    name TEXT PRIMARY KEY,                    -- e.g., "zotero", "my-custom-plugin"
    version TEXT NOT NULL,                    -- SemVer: "1.2.3"
    manifest_hash TEXT NOT NULL,              -- SHA-256 of raphael-plugin.toml
    manifest_json TEXT NOT NULL,              -- Full parsed manifest (JSON)
    path TEXT NOT NULL,                       -- Absolute path to plugin directory
    executable TEXT NOT NULL,                 -- Command to spawn (e.g., "python -m plugin")
    capabilities_json TEXT NOT NULL,          -- ["appraiser", "retriever", ...]
    permissions_json TEXT NOT NULL,           -- {filesystem_read: [], network: [], ...}
    resources_json TEXT NOT NULL,             -- {cpu_percent: 50, memory_mb: 512}
    status TEXT DEFAULT 'installed',          -- installed, enabled, disabled, error
    enabled INTEGER DEFAULT 1,                -- 1 = active, 0 = disabled
    installed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_error TEXT                           -- Last error message if status='error'
);
CREATE INDEX idx_plugins_status ON plugins(status);
CREATE INDEX idx_plugins_enabled ON plugins(enabled);
```

#### 6.2 `sync_state` — Multi-Device Sync Metadata
```sql
CREATE TABLE sync_state (
    key TEXT PRIMARY KEY,                     -- e.g., "git:remote:url", "supabase:last_cursor"
    value TEXT NOT NULL,                      -- Encrypted if sensitive
    backend TEXT NOT NULL,                    -- git, supabase, s3, webdav, plugin:name
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### 6.3 `rules` — User Preferences (Alteration Skill) — *Existing, formalized*
```sql
CREATE TABLE rules (
    key TEXT PRIMARY KEY,                     -- "rule:abc123" or "pref:theme"
    value TEXT NOT NULL,                      -- Rule content
    scope TEXT DEFAULT 'global',              -- global, project:name, note:id
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### 6.4 `plugin_calls` — Audit Log (Security & Debugging)
```sql
CREATE TABLE plugin_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plugin_name TEXT NOT NULL,
    capability TEXT NOT NULL,                 -- appraiser, retriever, synthesizer, ...
    method TEXT NOT NULL,                     -- appraise, retrieve, synthesize, ...
    request_hash TEXT NOT NULL,               -- SHA-256 of request payload (PII-safe)
    response_hash TEXT,                       -- SHA-256 of response
    duration_ms INTEGER NOT NULL,
    status TEXT NOT NULL,                     -- success, error, timeout, sandbox_violation
    error_message TEXT,                       -- Sanitized
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_plugin_calls_plugin ON plugin_calls(plugin_name);
CREATE INDEX idx_plugin_calls_time ON plugin_calls(timestamp);
```

#### 6.5 `binary_updates` — Auto-Update State
```sql
CREATE TABLE binary_updates (
    version TEXT PRIMARY KEY,                 -- "0.4.1"
    channel TEXT DEFAULT 'stable',            -- stable, beta, nightly
    download_url TEXT NOT NULL,
    signature_url TEXT NOT NULL,              -- cosign signature
    checksum_sha256 TEXT NOT NULL,
    checksum_sha512 TEXT NOT NULL,
    bsdiff_patch_url TEXT,                    -- Delta from previous version
    release_notes TEXT,
    published_at DATETIME NOT NULL,
    applied_at DATETIME,                      -- NULL = not applied
    rollback_version TEXT                     -- Previous version for rollback
);
```

---

## 7. Plugin Architecture Detail (ADR-001 Implementation)

### 7.1 Plugin Manifest (`raphael-plugin.toml`)
```toml
[plugin]
name = "zotero"
version = "1.0.0"
description = "Zotero reference manager integration"
author = "RAPHAEL Team"
license = "MIT"
raphael_version = ">=0.4.0,<1.0.0"  # SemVer constraint
protocol_version = "1.0.0"           # Plugin protocol version

[capabilities]
appraiser = "zotero_appraiser"       # Custom appraiser for academic papers
retriever = "zotero_retriever"       # Search Zotero library
synthesizer = "academic_cite"        # APA/IEEE/Chicago citation synthesis
exporter = "bibtex"                  # Export notes to BibTeX
# worker = "zotero_sync"             # Background sync (optional)
# tui_panel = "zotero_panel"         # TUI panel for citation browser (optional)

[permissions]
filesystem_read = ["~/.zotero/", "~/Zotero/"]  # Allowlist only
filesystem_write = ["~/.raphael/vault/references/zotero/"]
network = ["http://127.0.0.1:23119"]           # Zotero local API

[resources]
cpu_percent = 25
memory_mb = 256
pids = 10
timeout_seconds = 30

[entry_points]
appraiser = "zotero.appraiser:ZoteroAppraiser"
retriever = "zotero.retriever:ZoteroRetriever"
synthesizer = "zotero.synthesizer:AcademicCiteSynthesizer"
exporter = "zotero.exporter:BibTeXExporter"
```

### 7.2 Plugin Host Lifecycle (`src/raphael/plugins/host.py`)

| Phase | Action | Timeout |
| :--- | :--- | :--- |
| **Discovery** | Scan `~/.raphael/plugins/` + bundled plugins; parse `raphael-plugin.toml`; validate JSON Schema; check `raphael_version` compatibility | < 500ms |
| **Validation** | Verify manifest signature (if signed); check capability conflicts; validate permissions allowlist | < 200ms |
| **Spawn** | `subprocess.Popen` with sandbox (Landlock/AppContainer/Seatbelt); env vars: `RAPHAEL_PLUGIN_NAME`, `RAPHAEL_CAPABILITY_TOKENS`, `RAPHAEL_VAULT_PATH`, `RAPHAEL_DB_PATH` | < 100ms |
| **Handshake** | Plugin sends `initialize` (manifest hash, capabilities); Host responds `initialized` (capability tokens, vault path, config) | < 500ms |
| **Operation** | JSON-RPC requests routed via `PluginHost.call(plugin, capability, method, params)`; Token validated per call | Per-call |
| **Health** | Periodic `ping` (every 30s); Auto-restart on crash (max 3x); Circuit breaker after 5 failures | Background |
| **Shutdown** | Host sends `shutdown`; Plugin has 5s cleanup; Then `SIGTERM` → `SIGKILL` | 5s + 2s |

### 7.3 Capability Interfaces (JSON-RPC Methods)

| Capability | Method | Request Params | Response |
| :--- | :--- | :--- | :--- |
| `appraiser` | `appraise` | `{note: Note, hint?: string}` | `AppraisalResult` |
| `retriever` | `retrieve` | `{query: string, context?: Context, limit?: int}` | `SearchHits` |
| `synthesizer` | `synthesize` | `{notes: Note[], instruction?: string, title?: string}` | `SynthesisResult` |
| `separator` | `split` | `{text: string, goal?: string}` | `SplitResult` |
| `worker` | `execute` | `{job: BackgroundJob}` | `JobResult` |
| `tui_panel` | `render` | `{context: TUIContext}` | `WidgetTree` (JSON serializable) |
| `sync` | `push/pull/status/resolve` | `{vault: VaultState}` | `SyncResult` |
| `exporter` | `export` | `{note: Note, format: string}` | `{content: base64, mime_type: string}` |

### 7.4 Sandbox Manager (`src/raphael/sandbox.py`)

```python
class SandboxManager:
    """Per-OS sandbox enforcement for plugin subprocesses."""
    
    def apply(self, manifest: PluginManifest, pid: int) -> None:
        """Apply sandbox rules to running process."""
        if sys.platform == "linux":
            self._apply_landlock(manifest.permissions, pid)
        elif sys.platform == "win32":
            self._apply_appcontainer(manifest.permissions, manifest.resources, pid)
        elif sys.platform == "darwin":
            self._apply_seatbelt(manifest.permissions, pid)
    
    def _apply_landlock(self, perms: Permissions, pid: int) -> None:
        # Landlock ruleset: readonly dirs, readwrite dirs, no network
        pass
    
    def _apply_appcontainer(self, perms: Permissions, resources: Resources, pid: int) -> None:
        # Job Object: CPU rate, memory limit, pids limit, AppContainer profile
        pass
    
    def _apply_seatbelt(self, perms: Permissions, pid: int) -> None:
        # sandbox-exec profile: allow file-read*, file-write*, network-client (if allowed)
        pass
```

---

## 8. Sync Engine Architecture (`src/raphael/sync/engine.py`)

```python
class SyncEngine:
    """Coordinates multi-backend sync: Git (core) + Plugins (cloud)."""
    
    def __init__(self, service: Raphael):
        self.service = service
        self.backends: dict[str, SyncBackend] = {
            "git": GitSyncBackend(service),
        }
        # Plugins register via SyncPlugin capability
    
    def register_backend(self, name: str, backend: SyncBackend) -> None:
        self.backends[name] = backend
    
    def push(self, backend: str = "git") -> SyncResult:
        return self.backends[backend].push()
    
    def pull(self, backend: str = "git") -> SyncResult:
        return self.backends[backend].pull()
    
    def status(self) -> SyncStatus:
        return {name: b.status() for name, b in self.backends.items()}
    
    def resolve_conflicts(self, strategy: str = "manual") -> SyncResult:
        # Git: merge strategies; Plugins: custom resolvers
        pass
```

**GitSyncBackend** (core): `git push/pull`, conflict markers in vault, `rph sync resolve`.
**CloudSyncBackend** (plugin): Supabase (`pgvector`), S3 (encrypted), WebDAV, Syncthing.

---

## 9. Binary Distribution & Auto-Update

### 9.1 Build Matrix (GitHub Actions → Nuitka)
| Platform | Arch | Builder | Output | Size Target |
| :--- | :--- | :--- | :--- | :--- |
| Linux | x86_64 | `ubuntu-latest` + Nuitka | `rph-linux-x64` | < 50MB |
| Linux | aarch64 | `ubuntu-latest` (QEMU) + Nuitka | `rph-linux-arm64` | < 50MB |
| macOS | x86_64 | `macos-latest` + Nuitka | `rph-macos-x64` | < 50MB |
| macOS | arm64 | `macos-latest` + Nuitka | `rph-macos-arm64` | < 50MB |
| Windows | x86_64 | `windows-latest` + Nuitka | `rph-windows-x64.exe` | < 50MB |

**Nuitka Flags:** `--standalone --onefile --lto=yes --strip --enable-plugin=pyqt5 --disable-console` (Windows GUI), `--include-data-dir=src/raphael/plugins=raphael/plugins` (bundled core plugins).

### 9.2 Release Artifacts (GitHub Releases)
- `rph-<platform>` — Single binary
- `rph-<platform>.sig` — Cosign signature (keyless, OIDC)
- `rph-<platform>.sha256` / `.sha512` — Checksums
- `rph-<platform>.bsdiff` — Delta patch from previous version (optional)
- `SBOM-cyclonedx.json` — CycloneDX SBOM (syft)
- `provenance.intoto.jsonl` — SLSA Level 3 provenance (slsa-github-generator)

### 9.3 Auto-Update Flow (`rph self-update`)
```text
1. Client: GET https://api.github.com/repos/raphael-cli/raphael-cli/releases/latest
2. Client: Parse assets → find matching platform + channel (stable/beta)
3. Client: Verify cosign signature (sigstore transparency log, offline cache)
4. Client: Verify SHA256/SHA512 checksum
5. Client: If bsdiff patch available AND current version matches base → download patch + apply
   Else → download full binary
6. Client: Atomic replace (write to .new, rename, chmod +x)
7. Client: Record in `binary_updates` table; offer rollback (`rph self-update --rollback`)
```

---

## 10. i18n & Accessibility Infrastructure

### 10.1 i18n (`src/raphael/i18n.py`)
- **Format:** Fluent (`.ftl` files) — `locales/id.ftl`, `locales/en.ftl`
- **Loader:** `fluent.runtime.FluentBundle` + `FluentLocalization`
- **Resolution:** `LANG` env → `config.toml [i18n] locale` → fallback `en_US`
- **CLI Integration:** All user-facing strings via `t(key, args)` helper
- **TUI Integration:** Textual `i18n` support + custom widget translations
- **Plugin Manifest:** Optional `description_i18n = {id = "...", en = "..."}`

### 10.2 Accessibility (`src/raphael/console.py` + TUI CSS)
- **High Contrast Theme:** CSS variables override (`--high-contrast`), WCAG 2.2 AA ratios
- **Reduced Motion:** `@media (prefers-reduced-motion: reduce)` → disable animations
- **Screen Reader:** Semantic roles (`role="list"`, `role="button"`), live regions for stream
- **Keyboard:** All actions reachable via keys; Vim + Arrow; `Tab` order logical
- **Focus:** Visible ring (3px, high contrast); never `outline: none`
- **Text Scaling:** `TEXTUAL_TEXT_SIZE` env var → proportional scaling

---

## 11. CI/CD Pipeline (GitHub Actions) — SLSA Level 3 Target

```yaml
# .github/workflows/ci.yml (simplified)
jobs:
  test:
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
        python: ["3.12", "3.13"]
    steps:
      - checkout
      - setup-uv
      - uv sync --group dev
      - uv run pytest --cov=raphael --cov-fail-under=85
      - uv run pytest --contract (schemathesis vs JSON Schema)
  
  mutation:
    runs-on: ubuntu-latest
    steps:
      - checkout
      - setup-uv
      - uv run mutmut run --paths-to-mutate=src/raphael/brain
  
  security:
    runs-on: ubuntu-latest
    steps:
      - checkout
      - uv run bandit -r src/
      - uv run pip-audit
      - trivy fs --severity HIGH,CRITICAL .
      - syft . -o cyclonedx-json=sbom.json
  
  build-binary:
    needs: [test, mutation, security]
    strategy:
      matrix:
        include:
          - {os: ubuntu-latest, target: linux-x64}
          - {os: ubuntu-latest, target: linux-arm64, qemu: true}
          - {os: macos-latest, target: macos-x64}
          - {os: macos-latest, target: macos-arm64}
          - {os: windows-latest, target: windows-x64}
    steps:
      - checkout
      - setup-nuitka
      - nuitka-build --target=${{ matrix.target }}
      - cosign sign --yes --upload-signature
      - upload-artifact
  
  publish:
    needs: build-binary
    if: github.event_name == 'release'
    steps:
      - download-artifacts
      - pypi-publish (trusted publishing)
      - homebrew-bump (brew bump-formula-pr)
      - scoop-bump (scoop bucket PR)
      - winget-bump (winget-pkgs PR)
      - gh-release (with all artifacts, SBOM, provenance)
```

---

## 12. Keamanan & Threat Model (PRD §14)

| Threat | Mitigasi Arsitektur |
| :--- | :--- |
| **Supply Chain Compromise** | SLSA L3 provenance, Sigstore signing, Reproducible builds (Nuitka deterministic), Pinned deps (`uv.lock`) |
| **Plugin Sandbox Escape** | Landlock/AppContainer/Seatbelt per-OS; Capability tokens (JWT RS256, short TTL); Audit log (`plugin_calls` table) |
| **Malicious Plugin in Registry** | 2-maintainer review, Automated static analysis (bandit, semgrep), Signed manifests, User opt-in for unsigned |
| **Binary Tampering** | Cosign keyless signing, Sigstore transparency log verification in `rph self-update`, Checksums |
| **Data Exfiltration** | Network allowlist per plugin (default: none), Filesystem allowlist (default: vault only), No telemetry by default |
| **Local Privilege Escalation** | Daemon runs as user (no root), IPC via Unix socket (credentials passed), No setuid |

---

## 13. Jembatan ke Dokumen Lain

1. **`DESIGN.md` v2.0** — Plugin CLI, Manifest Schema, PDK, TUI Panel API, Theme System, Keyboard Map, i18n UX
2. **`AGENTS.md` v2.0** — Plugin Agent Interface, Capability Injection, Structured Output Contracts, Agent-to-Plugin Routing
3. **`GOVERNANCE.md`** — RFC Process, ADR Log, Maintainer Ladder, Contributor Path, CoC, Security Policy, Funding
4. **`docs/adr/ADR-001-plugin-architecture.md`** — Detailed ADR (referenced in PRD §7)
5. **`docs/adr/ADR-002-local-first-sync.md`** — Sync Engine Design
6. **`docs/adr/ADR-003-agent-structured-output.md`** — JSON Schema Contracts
7. **`docs/adr/ADR-004-tui-plugin-panels.md`** — TUI Panel Plugin API