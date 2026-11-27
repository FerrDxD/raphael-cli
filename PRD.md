# Product Requirements Document (PRD): Project RAPHAEL (CLI Edition) v3.0
**Responsive Autonomous Personal Hub for Analytical & Executive Logic**

* **Versi Dokumen:** 3.0.0 — Open Source Ecosystem Leader Edition
* **Status:** Approved / Ready for Architecture & Implementation
* **Kategori Produk:** Local-First AI Second Brain, CLI & TUI Cognitive Co-Processor, Extensible Platform
* **Target Pengguna Utama:** Penulis, Peneliti, Kreator Konten (Writers, Researchers, Content Creators)
* **Target Audiens Sekunder:** CLI Power Users, AI/LLM Engineers, Knowledge Workers
* **Mode Operasional:** 100% Offline-Capable (Local Storage & Local LLM) dengan Opsi Hybrid Cloud Sync & Plugin Ecosystem
* **Referensi Konseptual:** Ultimate Skill *Raphael (Lord of Wisdom)* — TenSura
* **Horizon Waktu:** 12+ bulan menuju Ecosystem Leader maturity
* **Referensi Kompetitif:** OpenCode, Obsidian, Zed, VS Code, Neovim, Warp, Claude Code — maturity model open source professional

---

## 1. Executive Summary & Visi Produk

Sebagian besar aplikasi *Second Brain* modern bergantung penuh pada koneksi internet (*cloud-dependent*), memiliki antarmuka grafis (GUI) yang berat, bersifat pasif, dan **tertutup (closed ecosystem)** — pengguna tidak bisa memperluas inti kecerdasan tanpa *fork* atau menunggu *upstream*.

**Project RAPHAEL (CLI Edition) v3.0** adalah **platform open source** yang:
1. **Produk:** Local-First AI Second Brain untuk terminal — *capture, recall, synthesize, split* instan, 100% offline.
2. **Platform:** Arsitektur plugin berbasis **MCP-compatible JSON-RPC over stdio** — ekstensi dalam bahasa apa pun (Python, TypeScript, Rust, Go), sandboxed, capability-based.
3. **Ekosistem:** Plugin registry, governance transparan, distribusi cross-platform (PyPI, Homebrew, Scoop, binary), CI/CD *supply-chain secure*, dokumentasi *first-class*, komunitas yang berkelanjutan.

Filosofi: **Pengguna (Penulis/Peneliti) berdaulat penuh atas data, alur kerja, dan kecerdasan mereka.** RAPHAEL bukan SaaS — ia adalah *infrastructure* yang mereka *install, extend, dan own*.

---

## 2. Masalah Utama (Problem Statement) — Diperluas

| # | Masalah | Dampak bagi Target Audiens (Penulis/Peneliti) |
| :--- | :--- | :--- |
| **1** | **Ketergantungan Internet & Cloud Lock-in** | Tidak bisa bekerja di penerbangan, lab riset air-gapped, atau saat *deadline* dengan jaringan buruk. Data terkunci di format proprietary. |
| **2** | **Context Switching & GUI Overhead** | Membuka browser/Obsidian/Notion untuk *quick capture* memutus *flow state* penulisan akademik/kreative. |
| **3** | **Beban Organisasi Manual** | *Tagging, linking, outlining* manual memakan 30-50% waktu non-writing. |
| **4** | **Tidak Ada Ekstensibilitas Domain-Spesifik** | Penulis screenplay butuh *Fountain parser*, peneliti butuh *Zotero/BibTeX integration*, jurnalis butuh *AP style checker* — core tidak menyediakan, tidak ada plugin system. |
| **5** | **Kompleksitas Multi-User yang Tidak Perlu** | Single-user personal knowledge tidak butuh auth, RBAC, quota — tapi semua tools komersial memaksakannya. |
| **6** | **Fragmentasi Alat (Tool Fragmentation)** | Penulis pakai: Scrivener (draft) + Zotero (ref) + Obsidian (notes) + Pandoc (export) + Git (version) — tidak terintegrasi, *context switching* konstan. |
| **7** | **Tidak Ada Standar Open Source untuk Local AI KB** | Tidak ada *reference implementation* yang mature untuk: local RAG, agent orchestration, plugin sandboxing, offline-first sync. |

---

## 3. Prinsip Desain Utama (Core Tenets) — Diperluas

| # | Prinsip | Deskripsi Operasional |
| :--- | :--- | :--- |
| **1** | **100% Offline-Capable (Local-First)** | Seluruh fitur inti + plugin core berfungsi penuh tanpa internet. *Network* = optional enhancement. |
| **2** | **Zero-Friction CLI Ergonomics** | `rph "ide"` < 100ms. *Chant Annulment* = intent detection tanpa flag. Piping first-class citizen. |
| **3** | **Plain-Text & Local DB Longevity** | Markdown + YAML frontmatter + SQLite single-file. *Vendor lock-in* = 0. `~/.raphael` portable via USB. |
| **4** | **Single-User Optimized** | Zero auth, zero multi-tenancy. Semua resource untuk mempelajari **satu** pola pikir pengguna. |
| **5** | **Hybrid Intelligence (Opsional)** | Local LLM (Ollama/llama.cpp) default. Cloud API = *fallback* opt-in dengan *smart routing* biaya/latensi. |
| **6** | **Extensibility by Default (Plugin-First)** | Setiap *skill* Raphael (Appraisal, Linker, Synthesizer, Separator, Retriever, Worker, TUI Panel, Sync) = **plugin interface**. Core = *kernel* minimal. |
| **7** | **Security by Design (Supply Chain)** | Signed releases (cosign/SLSA), SBOM (CycloneDX), dependency scanning, plugin sandboxing (landlock/AppContainer), capability tokens. |
| **8** | **Accessibility & i18n Native** | TUI: screen reader (AT-SPI/UIA), high contrast, reduced motion, keyboard-only. CLI: i18n framework (Bahasa Indonesia + English default, extensible). |
| **9** | **Governance Transparan & Sustainable** | RFC process, ADR log, maintainer ladder, contributor path, funding transparency, CoC enforcement. |
| **10** | **Distribution Excellence** | Single binary (PyInstaller/Nuitka), PyPI, Homebrew, Scoop, Winget, AUR, `rph self-update`, checksums, sigstore verification. |

---

## 4. Pemetaan Konsep: Dari "Ultimate Skill" ke Fitur Teknis CLI (v3.0 — Plugin-Aware)

| Sub-Skill Raphael | Modul CLI / Plugin Interface | Implementasi Teknis (Core + Plugin) |
| :--- | :--- | :--- |
| **Analytical Appraisal** | `rph ingest` / `AppraiserPlugin` | Core: `Appraiser` default (heuristik + local LLM). Plugin: custom appraisers (academic, screenplay, legal, code, medical) via JSON-RPC `appraise(note) → AppraisalResult`. |
| **All of Creation** | `rph recall` / `RetrieverPlugin` | Core: `HybridRetriever` (FTS5 + sqlite-vec). Plugin: custom retrievers (graph RAG, SQL, vector DB eksternal, API) via `retrieve(query, context) → SearchHits`. |
| **Synthesize & Separate** | `rph synth` `rph split` / `SynthesizerPlugin` `SeparatorPlugin` | Core: markdown merge + task decomposition. Plugin: format-specific (APA paper, screenplay, legal brief, slide deck) via `synthesize(notes, instruction) → SynthesisResult`. |
| **Parallel Processing** | `raphaeld` / `WorkerPlugin` | Core: single-threaded job queue (APPRAISE, EMBED, FIND_LINKS). Plugin: custom background workers (auto-summarize, cross-ref check, citation validate) via `execute(job) → Result`. |
| **Chant Annulment** | `rph "<teks>"` / `IntentRouterPlugin` | Core: heuristic router (note vs ask). Plugin: custom intent classifiers (domain-specific) via `route(text) → Intent`. |
| **Thought Acceleration** | `rph tui` / `TUIPanelPlugin` | Core: 3-panel dashboard (sidebar, note, stream). Plugin: custom panels (timeline, citation graph, outline, Kanban) via `render(context) → Widget`. |
| **Alteration** | `rph evolve` / `RuleEnginePlugin` | Core: key-value rules injected to all agents. Plugin: structured rule types (schema-validated, versioned) via `validate(rule) → bool`. |
| **— (Baru v3.0)** | **Sync & Backup** / `SyncPlugin` | Core: Git sync (optional). Plugin: cloud sync (Supabase, S3, WebDAV, Syncthing), encrypted backup, multi-device conflict resolution via `push/pull/status`. |
| **— (Baru v3.0)** | **Export & Publish** / `ExporterPlugin` | Core: Markdown/DOCX. Plugin: PDF (Typst/WeasyPrint), EPUB, LaTeX, HTML, Notion, Ghost, Substack, Medium via `export(note, format) → bytes`. |

---

## 5. Skenario Penggunaan di Terminal (CLI User Experience) — Diperluas

### A. Quick Capture & Brain Dump (`Chant Annulment`)
```bash
$ rph "Ide mekanik baru: sistem reputasi faksi di Tokyo yang berubah berdasarkan waktu malam dan cuaca"
[Report] Catatan disimpan ke kategori: #Worldbuilding #GameDesign.
[Notice] Terdeteksi kemiripan konteks (89%) dengan catatan 'Profil Karakter & Aturan Lokasi Tokyo' (12 Okt). Tautan otomatis telah dibuat.
```

### B. Piping & Ekstraksi Dokumen Lokal (`Analytical Appraisal`)
```bash
$ rph ingest ./dokumen_referensi.pdf ./data_rekap.xlsx --project "Riset Utama"
[Report] Memproses 2 file secara lokal... Selesai (1.4s).
[Report] 14 entitas kunci diekstrak dan diindeks ke database lokal.

$ git diff | rph "buatkan catatan log progres hari ini dari perubahan kode ini"
[Report] Log progres pengembangan berhasil dirangkum dan disimpan ke jurnal harian.
```

### C. Kueri & Sintesis Lintas-Catatan (`All of Creation` & `Synthesize`)
```bash
$ rph ask "Apa saja aturan perilaku karakter yang sudah kubuat untuk latar Tokyo, dan apakah ada yang kontradiktif?"
[Report] Berdasarkan 4 catatan di penyimpanan lokal:
1. Aturan A (dari story_bible_v1.md)...
2. Aturan B (dari quick_note_042.md)...
[Notice] Ditemukan potensi kontradiksi pada jadwal pergerakan karakter di malam hari antara Catatan #1 dan Catatan #2. Ingin menjalankan 'rph synth --resolve' untuk menyelaraskannya?

$ rph synth note-1 note-2 note-3 -o bab_1.md --instruction "Tulis sebagai draft bab novel, POV person ke-3, show don't tell"
[Synthesis] 3 sumber digabung → bab_1.md (engine: local:qwen2.5:7b)
```

### D. Mode TUI Interaktif (`Thought Acceleration`)
```bash
$ rph tui
```
Membuka antarmuka *full-screen terminal* (seperti `lazygit`/`zed`) dengan **panel-plugin architecture**:
- **Panel Kiri (Pluginable):** Project tree, Tags, Graph view, Plugin panels (Timeline, Citation Manager, Outline)
- **Panel Tengah:** Editor/Viewer Markdown terintegrasi (hook ke `$EDITOR` Neovim/VSCode/Helix)
- **Panel Kanan (Raphael Stream):** `[Report]`/`[Notice]` real-time + **Plugin Stream Hooks** (citation suggestions, fact-check flags, style warnings)

### E. Plugin Management (Baru v3.0)
```bash
$ rph plugin list                    # List installed + available updates
$ rph plugin install zotero          # Install dari registry (verified)
$ rph plugin install ./my-plugin     # Install dari path lokal (dev mode)
$ rph plugin init my-academic-tool   # Scaffold plugin baru (PDK template)
$ rph plugin publish                 # Publish ke registry (maintainer only)
$ rph plugin run zotero import ./library.bib  # Run plugin command directly
```

### F. Distribusi & Update (Baru v3.0)
```bash
$ rph self-update                    # Check & apply binary update (signed, verified)
$ rph doctor                         # Full stack diagnostics (Python, Ollama, sqlite-vec, plugins, sandbox)
$ rph --version                      # rph 0.4.0 (plugin-protocol: 2.1.0, schema: 1.3.0)
```

---

## 6. Spesifikasi Fitur Berdasarkan Prioritas (Roadmap v3.0)

### P0 — Core Local CLI ("Great Sage" Offline Engine) ✅ **DONE (v0.1)**
* Single-binary / Fast CLI Runner (< 100ms startup via daemon)
* Dual-Layer Local Storage: Markdown (YAML FM) + SQLite (FTS5 + sqlite-vec)
* Local AI Integration: Ollama/llama.cpp (chat + embed), graceful degradation ke heuristik
* Raphael Persona Output: `[Report]`/`[Notice]`/`[Synthesis]`/`[Warning]` — zero fluff
* Commands: `add`, `ingest`, `ask`, `search`, `list`, `show`, `graph`, `rm`, `open`, `synth`, `split`, `evolve`, `status`, `reindex`, `doctor`, `config`, `daemon`, `tui`

### P1 — Autonomous Daemon & Synthesis ("Raphael" Proactive Mode) ✅ **DONE (v0.2)**
* Background File Watcher & Daemon (`raphaeld`): Watchdog FS → reindex → embed → link discovery
* Synthesis & Separate Commands: `rph synth`, `rph split` dengan `--save` ke vault
* Daily Terminal Briefing: `rph status` — vault stats, queue, projects, daemon insights
* Plugin Protocol v1.0: JSON-RPC over stdio, capability manifest, handshake, lifecycle

### P2 — Interactive TUI & Plugin Ecosystem ("Manas: Ciel" Evolution) 🚧 **IN PROGRESS (v0.3–v0.5)**
| Milestone | Target | Deliverable |
| :--- | :--- | :--- |
| **P2a: TUI Plugin Panels** | v0.3 | `TUIPanelPlugin` API; built-in: Timeline, Citation Graph, Outline, Kanban; `rph tui --layout` |
| **P2b: Plugin Registry & PDK** | v0.4 | `rph plugin *` commands; `raphael-plugin-template` (Python/TS/Rust); Registry (GitHub Pages + JSON index); Signed plugin manifests |
| **P2c: Sandbox Enforcement** | v0.4 | Landlock (Linux), AppContainer (Windows), sandbox-exec (macOS); Filesystem/Network allowlist per manifest |
| **P2d: Core Plugin Pack** | v0.5 | `zotero`, `obsidian`, `scrivener`, `academic-cite`, `screenplay`, `git-sync` — bundled in binary |
| **P2e: SyncPlugin Interface** | v0.5 | `push/pull/status/conflict-resolve`; Git backend (core); Supabase/S3/WebDAV (plugins) |

### P3 — Distribution Excellence & Governance ("Open Source Professional Grade") 📋 **PLANNED (v0.6–v1.0)**
| Area | Target | Deliverable |
| :--- | :--- | :--- |
| **Packaging** | v0.6 | PyPI (wheel + sdist), Homebrew formula, Scoop bucket, Winget manifest, AUR PKGBUILD, Nix flake; Single binary (Nuitka/PyInstaller) per platform (Linux x64/arm64, macOS x64/arm64, Windows x64) |
| **Auto-Update** | v0.6 | `rph self-update` — cosign/sigstore verified, staged rollout, delta updates (bsdiff) |
| **CI/CD Supply Chain** | v0.7 | GitHub Actions: build → test → SBOM (CycloneDX) → SLSA Level 3 provenance → cosign sign → attest → release → publish to all registries |
| **Testing Maturity** | v0.7 | Unit (pytest), Integration (daemon + plugin subprocess), Contract (schemathesis vs JSON Schema), Mutation (mutmut), Property (hypothesis), E2E (TUI via textual-snapshot), Performance (benchmarks in CI) |
| **Documentation** | v0.8 | Docusaurus v3 site: Tutorial, How-to, Reference (API, Plugin API, CLI), Explanation (Architecture, Agent Design); `rph doctor --docs` offline copy |
| **i18n & A11y** | v0.8 | i18n framework (Fluent/gettext); ID/EN default; TUI: AT-SPI (Linux), UIA (Windows), VoiceOver (macOS); High contrast, reduced motion, keyboard-only nav |
| **Governance** | v0.9 | `GOVERNANCE.md`: RFC process, ADR log, Maintainer ladder, Contributor path, CoC, Security policy, Funding transparency (OpenCollective/GitHub Sponsors) |
| **Community Infra** | v0.9 | Discord (structured: #general, #plugin-dev, #showcase, #help), GitHub Discussions, Showcase Gallery (plugin + vault templates), Blog/Changelog (release notes + migration guides) |
| **v1.0 Release** | v1.0 | SemVer stable plugin protocol (1.0.0); 1-year LTS commitment; Migration guide from v0.x; Plugin compatibility guarantee |

---

## 7. Arsitektur Plugin (Plugin Architecture Specification) — **ADR-001**

> **Lihat `docs/adr/ADR-001-plugin-architecture.md` untuk detail teknis penuh.**

### Ringkasan Keputusan
- **Protokol:** JSON-RPC 2.0 over stdio (subprocess per plugin)
- **Manifest:** `raphael-plugin.toml` (capabilities, permissions, version constraints)
- **Sandbox:** Process isolation (mandatory) + progressive resource/filesystem/network limits
- **Capability Tokens:** Signed JWT per capability, verified by core on each call
- **Registry:** GitHub Pages + JSON index; `rph plugin install` verifies signature & compatibility
- **Core Plugin Pack:** 6 plugins bundled (zotero, obsidian, scrivener, academic-cite, screenplay, git-sync)

### Interface Capabilities (v1.0)
| Capability | Method | Request | Response |
| :--- | :--- | :--- | :--- |
| `appraiser` | `appraise` | `{note: Note, hint?: string}` | `AppraisalResult` |
| `retriever` | `retrieve` | `{query: string, context?: Context, limit?: int}` | `SearchHits` |
| `synthesizer` | `synthesize` | `{notes: Note[], instruction?: string, title?: string}` | `SynthesisResult` |
| `separator` | `split` | `{text: string, goal?: string}` | `SplitResult` |
| `worker` | `execute` | `{job: BackgroundJob}` | `JobResult` |
| `tui_panel` | `render` | `{context: TUIContext}` | `WidgetTree` |
| `sync` | `push/pull/status/resolve` | `{vault: VaultState}` | `SyncResult` |
| `exporter` | `export` | `{note: Note, format: string}` | `bytes` |

### Keamanan Plugin
| Layer | Mekanisme | Status |
| :--- | :--- | :--- |
| Proses | Subprocess terpisah (daemon spawns) | ✅ Mandatory |
| Resource | cgroups v2 / Job Objects / launchd — CPU, RAM, pids, time | 🎯 v0.4 |
| Filesystem | Landlock / AppContainer / sandbox-exec — allowlist dari manifest | 🎯 v0.4 |
| Jaringan | eBPF / pf / WFP — allowlist dari manifest | 🎯 v0.5 |
| Identitas | Capability Token (JWT RS256, TTL 1h, rotated) | ✅ v0.3 |

---

## 8. Kebutuhan Non-Fungsional (Non-Functional Requirements) — Diperluas

| Kategori | Requirement | Target / Metrik |
| :--- | :--- | :--- |
| **Offline Reliability** | 0% ketergantungan eksternal untuk P0–P2 core features | 100% fungsi tanpa jaringan |
| **Startup Latency** | `rph "<text>"` cold start (daemon down) | < 300ms (Python + Typer + Rich) |
| **Daemon Warm Latency** | `rph "<text>"` warm (daemon running) | < 50ms (local IPC) |
| **Search Latency** | `rph search` (FTS5 + vec, 10k notes) | < 200ms p95 |
| **Appraisal Throughput** | Background worker (local LLM 7B, CPU-only) | 5–10 notes/menit per core |
| **Memory Footprint** | Daemon idle (no LLM loaded) | < 50MB RSS |
| **Memory Footprint** | Daemon + LLM (qwen2.5:7b, 4-bit) | < 6GB VRAM/RAM |
| **Binary Size** | Single binary (Nuitka, stripped) | < 50MB per platform |
| **Data Portability** | `~/.raphael` copy → machine lain = works | 100% compatible |
| **Plugin Sandbox Escape** | CVE/escape attempts blocked | 0 tolerance; fuzz tested |
| **Supply Chain** | SLSA Level 3 provenance, SBOM, signed releases | ✅ v0.7 |
| **Accessibility (TUI)** | Screen reader, high contrast, reduced motion, keyboard-only | WCAG 2.2 AA equivalent |
| **Internationalization** | CLI messages, TUI labels, docs — ID/EN default, extensible | 100% string externalized |
| **Cross-Platform** | Linux (glibc/musl), macOS (x64/arm64), Windows (x64) | CI matrix: ubuntu-latest, macos-latest, windows-latest |

---

## 9. Metrik Keberhasilan (Success Metrics) — Product + Project

### Product Metrics (User-Facing)
| Metrik | Target v1.0 |
| :--- | :--- |
| **Zero-Browser Capture Rate** | 100% ide/catat/tanya dari terminal tanpa buka browser |
| **Offline Continuity** | 100% fitur core (capture, search, ask, synth, split) works offline |
| **Proactive Relevance** | ≥ 80% `[Notice]` (auto-links) rated helpful by user (implicit: not dismissed) |
| **TUI Adoption** | ≥ 40% active users open `rph tui` ≥ 3x/minggu |
| **Plugin Usage** | ≥ 60% users install ≥ 1 plugin; ≥ 20% install ≥ 3 plugins |

### Project Metrics (Open Source Health)
| Metrik | Target v1.0 (12 bln) |
| :--- | :--- |
| **Contributors** | ≥ 20 kontributor unik (code, docs, plugin, design) |
| **Plugins in Registry** | ≥ 30 plugin terverifikasi (core pack + community) |
| **Stars / Forks** | ≥ 5k ⭐ / ≥ 500 🍴 (GitHub) |
| **Release Cadence** | Minor setiap 6 minggu; Patch setiap 2 minggu; Zero-downtime upgrades |
| **CI/CD Maturity** | SLSA Level 3; 100% releases signed; SBOM attached; Reproducible builds |
| **Test Coverage** | ≥ 85% line (core); ≥ 70% branch; Contract tests 100% plugin API |
| **Issue Response** | Median first response < 24 jam; Median close < 7 hari (bug) |
| **Documentation Completeness** | 100% public API documented; Tutorial end-to-end; Plugin dev guide |
| **Accessibility Audit** | 0 critical a11y violations (axe-core + manual testing) |
| **Security** | 0 critical CVEs in dependencies > 30 hari; Dependency scan per PR |

---

## 10. Distribusi & Packaging (Distribution Strategy)

| Platform | Mekanisme | Otomasi |
| :--- | :--- | :--- |
| **PyPI** | `pipx install raphael-cli` / `uv tool install raphael-cli` | GitHub Actions: `pypa/gh-action-pypi-publish` (trusted publishing) |
| **Homebrew** | `brew install raphael-cli` | `homebrew/core` PR via `brew bump-formula-pr` action |
| **Scoop** | `scoop install raphael` | `scoop-bucket` auto-update via GitHub Actions |
| **Winget** | `winget install RaphaelCLI` | Microsoft Store submission (auto via `winget-pkgs` PR) |
| **AUR** | `yay -S raphael-cli` | `pkgbuild` auto-update via GitHub Actions |
| **Nix** | `nix run github:raphael-cli/raphael-cli` | Flake in repo; `nixpkgs` PR via `nixpkgs-update` |
| **Binary (GitHub Releases)** | Single file: `rph-linux-x64`, `rph-macos-arm64`, `rph-windows-x64.exe` | Nuitka/PyInstaller build matrix; cosign sign; checksums (SHA256, SHA512) |
| **Auto-Update** | `rph self-update` — checks GitHub Releases API, verifies sigstore, downloads delta (bsdiff) or full binary | Client-side: `rph self-update --check` / `--apply`; Server-side: staged rollout (10% → 50% → 100%) |

### Versioning & Release
- **SemVer:** `MAJOR.MINOR.PATCH` — Plugin protocol version terpisah: `plugin-protocol: X.Y.Z`
- **Release Branches:** `main` (dev), `release/v0.x` (stabilization), `release/v1.0` (LTS)
- **Changelog:** `CHANGELOG.md` (Keep a Changelog format) + GitHub Release notes
- **Migration Guides:** `docs/migrations/v0.x-to-v0.y.md` per breaking change

---

## 11. Testing & Quality Assurance Strategy

### Test Pyramid
| Layer | Tools | Scope | Gate |
| :--- | :--- | :--- | :--- |
| **Unit** | `pytest`, `pytest-asyncio`, `mock` | Pure functions, models, utils, agents (heuristic mode) | ≥ 85% line cov; PR fails < 80% |
| **Integration** | `pytest`, `testcontainers` (Ollama), `httpx` | CLI ↔ Daemon ↔ DB ↔ Vault ↔ LLM; Plugin subprocess lifecycle | 100% critical paths; Nightly full suite |
| **Contract** | `schemathesis` + JSON Schema (OpenAPI) | Plugin API (JSON-RPC methods), CLI command signatures | 100% methods covered; Breaking change = fail |
| **Mutation** | `mutmut` | Core logic (appraisal, retrieval, synthesis, linking) | ≥ 70% mutation score; PR fails < 60% |
| **Property** | `hypothesis` | Parsers, chunking, ID generation, hash, serialization | 1000+ examples per property |
| **E2E (CLI)** | `pytest` + `typer.testing.CliRunner` | Full command flows (capture → ask → synth → split) | 20+ scenarios; CI every PR |
| **E2E (TUI)** | `textual-snapshot`, `pytest` | Dashboard render, navigation, plugin panels, stream | Visual regression; Snapshot update on intentional change |
| **Performance** | `pytest-benchmark`, custom harness | Search latency, startup, appraisal throughput, memory | p95 < targets; Regression = fail (CI compares to baseline) |
| **Security** | `bandit`, `pip-audit`, `trivy`, `syft` (SBOM) | SAST, dependency scan, container scan, SBOM generation | 0 critical/high; PR fails on new |

### CI/CD Pipeline (GitHub Actions)
```yaml
# .github/workflows/ci.yml (simplified)
jobs:
  test:
    matrix: {os: [ubuntu, macos, windows], python: ["3.12", "3.13"]}
    steps: [checkout, setup-uv, sync, unit, integration, contract]
  mutation:
    runs-on: ubuntu-latest
    steps: [checkout, setup-uv, mutmut]
  security:
    runs-on: ubuntu-latest
    steps: [checkout, bandit, pip-audit, trivy, syft]
  build-binary:
    needs: [test, mutation, security]
    matrix: {os: [ubuntu, macos, windows]}
    steps: [checkout, nuitka-build, cosign-sign, upload-artifact]
  publish:
    needs: build-binary
    if: github.event_name == 'release'
    steps: [download-artifacts, pypi-publish, homebrew-bump, scoop-bump, winget-bump, gh-release]
```

---

## 12. Dokumentasi & Onboarding (Documentation Strategy)

### Situs Dokumentasi: Docusaurus v3 (`docs/`)
| Section | Konten | Format |
| :--- | :--- | :--- |
| **Tutorial** | "First 15 Minutes": install → capture → ask → synth → tui → plugin install | Step-by-step + asciinema casts |
| **How-to Guides** | Academic writing workflow, Screenplay workflow, Research synthesis, Multi-device sync, Plugin development | Task-oriented, problem-solution |
| **Reference** | CLI Command Reference (auto-generated from Typer), Plugin API Reference (auto-generated from JSON Schema), Config Schema (TOML), Data Model (SQLite, Markdown FM) | API docs, Tables, Diagrams |
| **Explanation** | Architecture (Client-Daemon), Agent Design (Sub-agents), Plugin Architecture (ADR-001), Sandbox Model, Retrieval Algorithms, Versioning Policy | Conceptual, Decision records |
| **Plugin Development Kit (PDK)** | `rph plugin init` template, Manifest spec, Capability interfaces, Testing plugins, Publishing guide | Tutorial + Reference |

### Offline-First Documentation
- `rph doctor --docs` → downloads/caches docs site ke `~/.raphael/docs/` (HTML + search index)
- TUI: `rph tui` → `?` key → opens local docs browser (textual-web)

### Architecture Decision Records (ADR)
- `docs/adr/ADR-001-plugin-architecture.md` (this PRD references)
- `docs/adr/ADR-002-local-first-sync.md`
- `docs/adr/ADR-003-agent-structured-output.md`
- `docs/adr/ADR-004-tui-plugin-panels.md`
- Template: `docs/adr/template.md` (MADR format)

---

## 13. Governance & Komunitas (Governance & Community)

### Struktur Governance (`GOVERNANCE.md`)
| Role | Tanggung Jawab | Seleksi |
| :--- | :--- | :--- |
| **BDFL / Project Lead** | Visi, breaking changes, security releases, funding | Founder (initial); Election post-v1.0 |
| **Core Maintainers (3–5)** | Merge rights, RFC approval, release management, CoC enforcement | Contributor ladder: sustained contributions → nomination → vote |
| **Plugin Maintainers** | Review plugin PRs, registry curation, compatibility testing | Plugin authors + community vote |
| **Security Team** | Vulnerability triage, disclosure coordination, patch release | Core maintainers + external security researchers |
| **Documentation Lead** | Docs architecture, translations, tutorial quality | Volunteer + maintainer approval |

### Proses RFC (Request for Comments)
1. **Idea** → GitHub Discussion (category: RFC) → 2 minggu diskusi
2. **Draft RFC** → PR ke `rfcs/` → Review 2 minggu (core maintainers + community)
3. **Decision** → Accepted / Rejected / Deferred (dicatat di `rfcs/NNNN-title/`)
4. **Implementation** → Tracking issue → PR → Release

### Contributor Path
`First PR (good first issue)` → `Regular Contributor` (3+ merged PRs) → `Plugin Maintainer` (owns plugin) → `Core Maintainer` (nomination) → `Project Lead` (election)

### Code of Conduct
- Adopsi **Contributor Covenant v2.1** — `CODE_OF_CONDUCT.md`
- Enforcement: Private reporting → Security Team review → Action (warning, temp ban, perm ban) → Transparency report (anonymized) quarterly

### Funding Transparency
- **OpenCollective** / **GitHub Sponsors** untuk: Infrastructure (CI, registry hosting), Maintainer stipends, Conference travel, Swag
- Quarterly financial report (public)

---

## 14. Keamanan & Kepatuhan (Security & Compliance)

### Supply Chain Security (SLSA Level 3 Target)
| Control | Implementasi |
| :--- | :--- |
| **Provenance** | GitHub Actions `slsa-framework/slsa-github-generator` → SLSA provenance attestation per build |
| **SBOM** | `syft` → CycloneDX JSON + SPDX tag-value; Attached to every release |
| **Signing** | `cosign` (keyless, OIDC) → Sigstore transparency log; `rph self-update` verifies |
| **Reproducible Builds** | Nuitka/PyInstaller deterministic; `SOURCE_DATE_EPOCH`; Docker build env pinned |
| **Dependency Policy** | `pip-audit` + `dependabot` + `renovate`; Max 30 hari untuk CVE critical/high; Pin exact versions in `uv.lock` |
| **Plugin Review** | Registry submission → Automated scan (bandit, semgrep) → Human review (2 maintainers) → Signed manifest |

### Vulnerability Disclosure
- **Policy:** `SECURITY.md` — Coordinated disclosure (90 hari), CVE request, Credit policy
- **Channels:** `security@raphael-cli.dev` (GPG encrypted) + GitHub Security Advisories
- **Scope:** Core, Daemon, Plugin Protocol, Bundled Plugins

### Plugin Sandbox (Threat Model)
| Threat | Mitigasi |
| :--- | :--- |
| Plugin reads arbitrary files | Landlock/AppContainer allowlist (manifest `permissions.filesystem_read`) |
| Plugin writes outside vault | Allowlist `permissions.filesystem_write` (default: vault only) |
| Plugin exfiltrates data via network | Network allowlist `permissions.network` (default: none); eBPF/WFP enforcement |
| Plugin consumes excessive CPU/RAM | cgroups/Job Objects limits (manifest `resources.cpu_percent`, `memory_mb`) |
| Plugin crashes daemon | Supervisor: health check, auto-restart (max 3), circuit breaker, isolated process |
| Malicious plugin in registry | Signed manifests; 2-maintainer review; Automated static analysis; User opt-in for unsigned |

---

## 15. Internasionalisasi & Aksesibilitas (i18n & Accessibility)

### Internationalization (i18n)
| Komponen | Teknologi | Cakupan |
| :--- | :--- | :--- |
| **CLI Messages** | `gettext` (`.po`/`.mo`) / `Fluent` (`.ftl`) | 100% user-facing strings |
| **TUI Labels** | `Fluent` + `textual` i18n integration | 100% widgets, help, keys |
| **Documentation** | Docusaurus i18n (crowdin/local) | Tutorial, How-to, Reference (ID/EN v1.0) |
| **Plugin Manifest** | `description_i18n` field (optional) | Plugin metadata |
| **Default Locales** | `id_ID` (primary), `en_US` (fallback) | Bahasa Indonesia + English |

### Accessibility (TUI)
| Standar | Implementasi (Textual) |
| :--- | :--- |
| **Screen Reader** | AT-SPI (Linux), UIA (Windows), VoiceOver (macOS) — semantic roles, live regions |
| **Keyboard Navigation** | 100% focusable; Vim + Arrow keys; `Tab`/`Shift+Tab` order logical; Skip links |
| **High Contrast** | `--high-contrast` flag → CSS variables override; WCAG 2.2 AA contrast ratios |
| **Reduced Motion** | `prefers-reduced-motion` media query → disable animations, transitions, scrolling effects |
| **Focus Indicators** | Visible focus ring (3px, high contrast); Never `outline: none` |
| **Text Scaling** | `TEXTUAL_TEXT_SIZE` env / config → scales all text proportionally |
| **Color Blindness** | Palette tested (Coblis); No color-only information (icons + text) |

---

## 16. Rencana Implementasi (Implementation Plan) — 12 Bulan

| Bulan | Fase | Fokus Utama | Deliverable Utama |
| :--- | :--- | :--- | :--- |
| **1–2** | **Foundation Hardening** | Test maturity, CI/CD, SBOM, Signing, Binary builds, `rph self-update` | v0.3: Professional CI, signed binaries on all platforms |
| **3–4** | **Plugin Protocol v1.0** | JSON-RPC stdio, Manifest, Capability tokens, Registry (GitHub Pages), PDK template | v0.4: `rph plugin *` works; 3 example plugins |
| **5–6** | **Sandbox & Core Plugins** | Landlock/AppContainer, Resource limits, Core plugin pack (zotero, obsidian, academic-cite) | v0.5: Sandbox enforced; 6 bundled plugins |
| **7–8** | **TUI Plugin Panels & Sync** | `TUIPanelPlugin` API, Timeline/Citation/Outline panels, `SyncPlugin` interface, Git backend | v0.6: Extensible TUI; Multi-device sync works |
| **9** | **Distribution & Auto-Update** | Homebrew, Scoop, Winget, AUR, Nix; Staged rollout `rph self-update` | v0.7: One-command install everywhere; Auto-update verified |
| **10** | **Docs, i18n, A11y** | Docusaurus site live, gettext/Fluent integration, WCAG 2.2 AA audit, Offline docs | v0.8: Professional docs; ID/EN; Accessible TUI |
| **11** | **Governance, Community, Security** | `GOVERNANCE.md`, RFC process, Discord, Showcase, Security policy, OpenCollective | v0.9: Sustainable governance; Community infra live |
| **12** | **v1.0 Release & LTS** | Migration guide, Plugin compat guarantee, 1-year LTS commitment, Blog launch | **v1.0.0: Ecosystem Leader Milestone** |

---

## 17. Jembatan Menuju Dokumen Selanjutnya

Perubahan ke **Open Source Ecosystem Leader** ini akan menjadi fondasi utama untuk **deliverables arsitektur & desain v2**:

1. **`ARCHITECT.md` v2** — Plugin Host, Sandbox Manager, Registry Client, Sync Engine, Binary Builder, Auto-Updater, i18n/A11y infra.
2. **`DESIGN.md` v2** — Plugin CLI (`rph plugin *`), Manifest Schema (TOML + JSON Schema), PDK Template Structure, TUI Panel Plugin API, Theme System (high contrast, reduced motion), Keyboard Map.
3. **`AGENTS.md` v2** — Plugin Agent Interface (capability injection), Structured Output Contracts (JSON Schema per capability), Agent-to-Plugin Routing.
4. **`GOVERNANCE.md`** — RFC Process, ADR Log, Maintainer Ladder, Contributor Path, CoC Enforcement, Security Policy, Funding Transparency.
5. **`docs/adr/ADR-001-plugin-architecture.md`** — (Sudah terdefinisi di §7 PRD ini).
6. **`CONTRIBUTING.md`** — Development setup, Test commands, PR template, Issue templates, Code style (ruff, mypy), Commit conventions.
6. **`SECURITY.md`** — Vulnerability disclosure, Scope, PGP keys, Response SLA.
7. **`CHANGELOG.md`** — Keep a Changelog format.

---

## Appendix A: Glosarium Istilah Kunci

| Istilah | Definisi |
| :--- | :--- |
| **Chant Annulment** | Kemampuan Raphael memahami niat pengguna dari teks bebas tanpa flag eksplisit. |
| **Appraisal** | Proses ekstraksi metadata terstruktur (judul, tag, entitas, ringkasan, kategori) dari catatan mentah. |
| **Linker / All of Creation** | Proses penemuan relasi semantik antar-catatan (similar, contradicts, expands_on). |
| **Synthesize** | Penggabungan multi-catatan → satu dokumen koheren (Markdown/DOCX/PDF/LaTeX). |
| **Separate** | Dekomposisi target besar → daftar tugas actionable (priority, estimate). |
| **Raphael Persona** | Gaya output terminal: `[Report]` (fakta), `[Notice]` (insight proaktif), `[Synthesis]` (hasil gabungan), `[Warning]` (degradasi/heuristik). |
| **Vault** | Direktori `~/.raphael/vault/` berisi file Markdown + YAML Frontmatter (source of truth). |
| **Daemon (`raphaeld`)** | Background service: HTTP API + Job Queue + File Watcher + Worker + Plugin Host. |
| **Plugin Protocol** | JSON-RPC 2.0 over stdio antara daemon dan plugin subprocess. |
| **Capability Token** | JWT RS256 ditandatangani core, diberikan ke plugin per capability, diverifikasi tiap call. |
| **SLSA** | Supply-chain Levels for Software Artifacts — framework keamanan rantai pasokan. |
| **SBOM** | Software Bill of Materials — daftar dependensi transitif (CycloneDX/SPDX). |

---

## Appendix B: Referensi Kompetitif (Benchmark)

| Proyek | Kekuatan yang Diadopsi | Gaps yang Diisi RAPHAEL |
| :--- | :--- | :--- |
| **OpenCode** | Agent architecture, MCP integration, plugin hooks, governance | Local-first, offline RAG, single-user optimization, TUI |
| **Obsidian** | Plugin ecosystem, vault portability, markdown-first | CLI-first, local LLM, no Electron, terminal-native |
| **Zed** | High-performance UI, collaborative editing, plugin system (WASM) | Offline AI, single-file binary, terminal deployment |
| **VS Code** | Extension marketplace, LSP, debug adapter protocol | Local-first AI, zero-config, terminal-native |
| **Neovim** | Lua plugin API, LSP, treesitter, terminal UI | Structured AI agents, local RAG, daemon architecture |
| **Warp** | Modern terminal, AI command suggestion, blocks | Local AI, knowledge base, plugin sandboxing |
| **Claude Code** | Agent loops, tool use, MCP servers | Offline, single-user, extensible platform, open source |

---

**Dokumen ini adalah *single source of truth* untuk visi produk + proyek RAPHAEL v3.0.**
Semua keputusan arsitektur, desain, dan implementasi harus traceable ke section mana di PRD ini.
Perubahan pada PRD memerlukan **RFC + ADR + Persetujuan Core Maintainers**.