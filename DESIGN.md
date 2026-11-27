# UI/UX & CLI Ergonomics Design: Project RAPHAEL (CLI Edition) v2.0
**Responsive Autonomous Personal Hub for Analytical & Executive Logic**

* **Versi Dokumen:** 2.0.0 — Plugin Architecture, i18n, A11y, Distribution Ready
* **Status:** Approved Design Specification (Aligned with PRD v3.0 & ARCHITECT.md v2.0)
* **Fokus Antarmuka:** Command-Line Interface (CLI) & Terminal User Interface (TUI) + **Plugin Extensibility**
* **Pustaka UI Utama:** `Typer` (CLI Parser), `Rich` (Terminal Formatting), `Textual` (Interactive TUI)
* **Internasionalisasi:** `Fluent` (`fluent.runtime`) — ID/EN default, extensible
* **Aksesibilitas:** WCAG 2.2 AA equivalent (Screen reader, High contrast, Reduced motion, Keyboard-only)
* **Referensi:** PRD v3.0 §5, §6, §9, §10, §11, §15

---

## 1. Filosofi Desain Antarmuka ("The Voice of the World") — *Diperluas*

Dalam seri *TenSura*, Raphael berkomunikasi langsung di dalam pikiran Rimuru dengan nada yang tenang, terstruktur, tanpa basa-basi, dan sangat presisi. Antarmuka terminal **Project RAPHAEL** dirancang untuk menerjemahkan sensasi tersebut ke dalam layar konsol/terminal:

| Prinsip | Deskripsi | Implementasi v2.0 |
| :--- | :--- | :--- |
| **1. Zero-Fluff Output** | Tidak ada kalimat pembuka khas chatbot. Semua output diawali label sistem: `[Report]`, `[Notice]`, `[Synthesis]`, `[Warning]`, `[Error]`. | `Rich` markup + i18n keys; consistent di CLI & TUI |
| **2. Chant Annulment** | Perintah paling sering (capture & ask) zero-flag. `rph "teks"` → intent detection. | Heuristic router + optional Plugin `IntentRouterPlugin` |
| **3. Glanceable Hierarchy** | Warna ANSI kontras nyaman (tema *Dark/Cyber-Arcane*). Fakta vs tag vs saran AI terbeda jelas. | **Theme System** (CSS variables), High Contrast mode, Color-blind safe palette |
| **4. Keyboard-First Navigation** | 100% keyboard di TUI (Vim + Arrow). CLI: shell completion (bash/zsh/fish). | Textual bindings + `typer` completion |
| **5. Plugin-First Extensibility** | Setiap panel TUI, command CLI, agent skill = plugin interface. | `rph plugin *`, `TUIPanelPlugin`, Manifest-driven |
| **6. Inclusive by Default** | Screen reader (AT-SPI/UIA/VoiceOver), High contrast, Reduced motion, i18n (ID/EN). | Fluent i18n, Textual a11y, CSS media queries |

---

## 2. Desain Pohon Perintah CLI (Command Tree & Syntax) v2.0

Nama biner utama: `raphael`, alias pendek: **`rph`**.

```text
rph (atau raphael)
├── "<teks bebas>"                    # [Chant Annulment] Auto-detect: Simpan catatan ATAU Jawab pertanyaan
├── add "<teks>"                      # Paksa simpan sebagai catatan cepat ke Inbox
│   ├── --title, -t                   # Override judul
│   ├── --category, -c                # inbox|projects|references|journal|synthesized
│   ├── --project, -p                 # Attach ke project (auto-tag project:nama)
│   ├── --tag                         # Tambah tag (repeatable)
│   └── --now                         # Appraisal sinkron (default: async via daemon)
├── ingest <path_file...>             # Ekstrak & analisis file lokal (PDF, DOCX, XLSX, MD, TXT, CSV, JSON)
│   ├── --project, -p                 # Masukkan ke kategori project
│   └── --fast                        # Skip appraisal, queue only
├── ask "<pertanyaan>"                # Tanya jawab lintas-catatan (Hybrid RAG)
│   ├── --chat, -c                    # Sesi diskusi interaktif (multi-turn)
│   ├── --audit                       # Cek kontradiksi lintas catatan
│   └── --limit, -n                   # Jumlah catatan grounding (default: 6)
├── search "<kata_kunci>"             # Pencarian instan (FTS5 + Vektor, no LLM)
│   ├── --tag, -t                     # Filter tag
│   └── --limit, -n                   # Default: 15
├── list                              # Daftar catatan terbaru
│   ├── --category, -c                # Filter kategori
│   ├── --tag, -t                     # Filter tag
│   └── --limit, -n                   # Default: 20
├── show <id|title>                   # Tampilkan satu catatan lengkap
├── graph <id|title>                  # Knowledge graph neighbourhood
├── rm <id|title>                     # Hapus catatan
│   └── --yes, -y                     # Skip konfirmasi
├── open <id|title>                   # Buka di $EDITOR (Neovim, VSCode, Helix, Nano)
├── synth <id_1> <id_2>...            # [Synthesize] Gabungkan catatan jadi 1 dokumen
│   ├── --output, -o                  # Simpan ke file (.md, .docx, .pdf via plugin)
│   ├── --instruction, -i             # Instruksi tambahan (gaya, format, audience)
│   ├── --title, -t                   # Override judul hasil
│   └── --save                        # Simpan hasil ke vault (kategori: synthesized)
├── split <id|title|goal>             # [Separate] Pecah target jadi daftar To-Do
│   ├── --goal, -g                    # Override tujuan
│   └── --save                        # Simpan sebagai journal note
├── evolve "<aturan>"                 # [Alteration] Tambah aturan permanen
│   ├── --list                        # Lihat semua aturan
│   └── --forget <key>                # Hapus aturan
├── status                            # Daily Briefing: vault, queue, projects, daemon insights
├── reindex                           # Bangun ulang indeks dari vault (files win)
│   └── --no-embed                    # Skip vector embedding
├── doctor                            # Diagnosa stack lengkap (Python, Ollama, sqlite-vec, plugins, sandbox)
├── config                            # Tampilkan konfigurasi resolved
│   └── <key>                         # Tampilkan satu key saja
├── daemon                            # Kontrol servis latar belakang
│   ├── start                         # Jalankan daemon (auto-spawn jika butuh)
│   ├── stop                          # Hentikan daemon
│   ├── restart                       # Restart daemon
│   ├── status                        # Status daemon + health
│   └── logs                          # Tampilkan log (--follow, -f untuk tail)
├── tui                               # [Thought Acceleration] Dashboard interaktif layar penuh
│   ├── --layout <name>               # Layout preset: default, writing, research, kanban
│   └── --panel <name>                # Fokus panel awal: notes, stream, graph, outline
├── plugin                            # [NEW v2.0] Plugin Management
│   ├── list                          # List installed + available updates
│   ├── install <name|path>           # Install dari registry atau path lokal
│   ├── remove <name>                 # Uninstall plugin
│   ├── info <name>                   # Detail plugin (manifest, capabilities, permissions)
│   ├── enable <name>                 # Enable plugin
│   ├── disable <name>                # Disable plugin
│   ├── init <name>                   # Scaffold plugin baru (PDK template)
│   ├── build                         # Build plugin untuk distribusi
│   ├── publish                       # Publish ke registry (maintainer only)
│   └── run <name> <cmd> [args...]    # Jalankan command plugin langsung
├── sync                              # [NEW v2.0] Multi-device Sync
│   ├── push                          # Push ke backend (default: git)
│   ├── pull                          # Pull dari backend
│   ├── status                        # Status sync per backend
│   ├── resolve                       # Resolve konflik (manual/auto)
│   └── backend <name>                # Set default backend
├── export                            # [NEW v2.0] Export & Publish
│   ├── <id|title>                    # Note yang diexport
│   ├── --format, -f                  # md, docx, pdf, latex, epub, html, bibtex, notion, ghost
│   └── --output, -o                  # File output
└── self-update                       # [NEW v2.0] Binary Auto-Update
    ├── --check                       # Cek update saja
    ├── --apply                       # Apply update (default jika --check lolos)
    ├── --channel                     # stable, beta, nightly
    └── --rollback                    # Rollback ke versi sebelumnya
```

### Global Flags (All Commands)
```text
--help, -h              # Help (rich formatted)
--version, -V           # Version info (core + plugin-protocol + schema)
--offline               # Force offline mode (no cloud fallback)
--no-color              # Disable ANSI colors
--json                  # Output JSON (machine-readable)
--config <path>         # Custom config file
--vault <path>          # Custom vault path (overrides RAPHAEL_HOME)
--locale <code>         # Force locale (id_ID, en_US, etc.)
--high-contrast         # Force high contrast theme
--reduced-motion        # Disable animations
```

### Shell Completion
```bash
# Bash
eval "$(rph --bash-completion-script rph)"
# Zsh
eval "$(rph --zsh-completion-script rph)"
# Fish
rph --fish-completion-script rph | source
# PowerShell
rph --powershell-completion-script rph | Out-String | Invoke-Expression
```

---

## 3. Plugin CLI Design (`rph plugin *`) — **NEW v2.0**

### 3.1 `rph plugin list`
```bash
$ rph plugin list
[Report] Plugin terpasang (3):
  [enabled] zotero v1.0.0 (bundled)        # appraiser, retriever, synthesizer, exporter
  [enabled] obsidian v0.9.0 (bundled)      # retriever, sync
  [disabled] my-custom-plugin v0.1.0       # appraiser (dev mode)

[Notice] Update tersedia: obsidian v0.9.0 → v1.0.0 (rph plugin install obsidian)
```

### 3.2 `rph plugin install`
```bash
$ rph plugin install zotero
[Report] Mengunduh zotero v1.0.0 dari registry...
[Report] Memverifikasi signature (cosign/sigstore)...
[Report] Memvalidasi manifest (SemVer, capabilities, permissions)...
[Report] Plugin zotero v1.0.0 terpasang ke ~/.raphael/plugins/zotero/
[Notice] Capabilities baru: appraiser:zotero_appraiser, retriever:zotero_retriever, synthesizer:academic_cite, exporter:bibtex
[Notice] Jalankan 'rph daemon restart' untuk memuat plugin baru.

$ rph plugin install ./my-plugin  # Local dev mode
[Report] Plugin lokal terpasang (dev mode, unsigned).
[Warning] Plugin unsigned — sandbox diperketat (network=none, filesystem=vault-only).
```

### 3.3 `rph plugin init` — PDK Scaffold
```bash
$ rph plugin init my-academic-tool
[Report] Pilih template bahasa:
  [1] Python (recommended) — Full API access, easy debugging
  [2] TypeScript — Type-safe, Node ecosystem
  [3] Rust — Performance, memory safety
  [4] Go — Simplicity, fast startup
Pilih [1-4]: 1

[Report] Scaffold dibuat di ./my-academic-tool/
  raphael-plugin.toml          # Manifest (edit capabilities, permissions)
  src/
    __init__.py
    appraiser.py               # Implement AppraiserPlugin interface
    retriever.py               # Implement RetrieverPlugin interface
  tests/
    test_appraiser.py
  README.md
  pyproject.toml               # Plugin dependencies

[Notice] Edit raphael-plugin.toml, lalu 'rph plugin install ./my-academic-tool' untuk test.
```

### 3.4 `rph plugin run` — Direct Plugin Invocation
```bash
$ rph plugin run zotero import ./library.bib --project "Riset S2"
[Report] Menjalankan zotero:import...
[Report] 47 entri BibTeX diimpor ke vault (kategori: references, project:riset-s2)
[Notice] Appraisal dijadwalkan untuk 47 catatan baru.
```

---

## 4. Plugin Manifest Schema (`raphael-plugin.toml`) — **NEW v2.0**

### 4.1 Complete Schema (JSON Schema Reference: `pdk/raphael-plugin-schema.json`)
```toml
[plugin]
name = "my-plugin"                    # Required: kebab-case, unique, [a-z0-9-]+
version = "0.1.0"                     # Required: SemVer 2.0
description = "Short description"     # Required: max 200 chars
author = "Your Name"                  # Required
license = "MIT"                       # Required: SPDX identifier
repository = "https://github.com/..." # Optional
raphael_version = ">=0.4.0,<1.0.0"    # Required: SemVer constraint for core compatibility
protocol_version = "1.0.0"            # Required: Plugin protocol version
min_sandbox_version = "1"             # Optional: Sandbox API version required

[capabilities]
# At least one capability required. Key = capability type, Value = unique capability name
appraiser = "my_custom_appraiser"
retriever = "my_custom_retriever"
synthesizer = "my_custom_synthesizer"
separator = "my_custom_separator"
worker = "my_custom_worker"
tui_panel = "my_custom_panel"
sync = "my_custom_sync"
exporter = "my_custom_exporter"

[permissions]
# Principle of least privilege. Defaults: filesystem_read=[], filesystem_write=["~/.raphael/vault/"], network=[]
filesystem_read = ["~/Documents/research/", "/data/public/"]  # Allowlist only
filesystem_write = ["~/.raphael/vault/references/my-plugin/"]
network = ["https://api.example.com", "http://127.0.0.1:8080"]  # Allowlist only
# Capabilities granted to this plugin (validated by core)
# capabilities = ["appraiser", "retriever"]  # Auto-derived from [capabilities] section

[resources]
# Resource limits enforced by SandboxManager
cpu_percent = 25              # Max CPU % (1-100)
memory_mb = 256               # Max RAM MB
pids = 10                     # Max child processes
timeout_seconds = 30          # Max execution time per call

[entry_points]
# Mapping capability_name -> Python import path (ClassName) or command for other languages
appraiser = "my_plugin.appraiser:MyAppraiser"
retriever = "my_plugin.retriever:MyRetriever"
synthesizer = "my_plugin.synthesizer:MySynthesizer"
# For non-Python plugins, use command format:
# retriever = "command:node dist/retriever.js"

[i18n]
# Optional: Plugin metadata translations
description_id = "Deskripsi dalam Bahasa Indonesia"
description_en = "Description in English"

[plugin.ui]
# Optional: TUI panel configuration
tui_panel_title = "My Panel"
tui_panel_icon = "📊"
tui_panel_default_layout = "right"  # left, center, right, bottom
```

### 4.2 Capability Name Rules
- Format: `<plugin_name>_<capability_type>` (e.g., `zotero_appraiser`, `academic_cite_synthesizer`)
- Unique across all installed plugins (enforced at install time)
- Used in: `rph ask --retriever zotero_retriever`, `rph synth --synthesizer academic_cite`

### 4.3 Permission Defaults & Escalation
| Permission | Default | Can Expand Via |
| :--- | :--- | :--- |
| `filesystem_read` | `[]` | Manifest + user approval at install |
| `filesystem_write` | `["~/.raphael/vault/"]` | Manifest (subdir only) |
| `network` | `[]` | Manifest + user approval (shows domains) |
| `capabilities` | From `[capabilities]` | Cannot exceed declared |

---

## 5. Plugin Development Kit (PDK) — **NEW v2.0**

### 5.1 Template Structure (`pdk/template-python/`)
```
pdk/template-python/
├── {{cookiecutter.plugin_name}}/
│   ├── raphael-plugin.toml.j2       # Jinja2 template
│   ├── pyproject.toml.j2
│   ├── README.md.j2
│   ├── src/
│   │   ├── {{cookiecutter.plugin_name}}/
│   │   │   ├── __init__.py.j2
│   │   │   ├── appraiser.py.j2      # BaseAppraiserPlugin
│   │   │   ├── retriever.py.j2      # BaseRetrieverPlugin
│   │   │   ├── synthesizer.py.j2    # BaseSynthesizerPlugin
│   │   │   ├── separator.py.j2      # BaseSeparatorPlugin
│   │   │   ├── worker.py.j2         # BaseWorkerPlugin
│   │   │   ├── tui_panel.py.j2      # BaseTUIPanelPlugin
│   │   │   ├── sync.py.j2           # BaseSyncPlugin
│   │   │   └── exporter.py.j2       # BaseExporterPlugin
│   │   └── contracts.py             # JSON Schema imports (shared)
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_appraiser.py.j2
│   │   ├── test_retriever.py.j2
│   │   └── contract_test.py.j2      # Schemathesis contract tests
│   ├── .github/workflows/test.yml   # CI for plugin
│   └── LICENSE
```

### 5.2 Base Plugin Classes (Python)
```python
# src/raphael/plugins/contracts.py — Shared JSON Schemas
APPRAISAL_SCHEMA = {...}  # Same as AGENTS.md v2.0
RETRIEVER_SCHEMA = {...}
SYNTHESIZER_SCHEMA = {...}
SEPARATOR_SCHEMA = {...}
WORKER_SCHEMA = {...}
TUI_PANEL_SCHEMA = {...}
SYNC_SCHEMA = {...}
EXPORTER_SCHEMA = {...}

# Base classes (auto-imported in template)
class BaseAppraiserPlugin:
    """Implement appraise(note: Note, hint: str | None) -> AppraisalResult"""
    async def appraise(self, note: Note, hint: str | None = None) -> AppraisalResult:
        raise NotImplementedError

class BaseRetrieverPlugin:
    """Implement retrieve(query: str, context: Context | None, limit: int) -> SearchHits"""
    async def retrieve(self, query: str, context: Context | None = None, limit: int = 10) -> SearchHits:
        raise NotImplementedError

# ... similar for other capabilities
```

### 5.3 Plugin Testing (Contract Tests)
```python
# tests/contract_test.py — Auto-generated
import schemathesis
from raphael.plugins.contracts import APPRAISAL_SCHEMA

schema = schemathesis.from_dict(APPRAISAL_SCHEMA)

@schema.parametrize()
def test_appraisal_contract(case):
    # Case calls plugin via JSON-RPC, validates response against schema
    response = case.call_plugin("my_plugin", "appraiser", "appraise", {...})
    case.validate_response(response)
```

---

## 6. TUI Design v2.0 — Plugin Panel Architecture

### 6.1 Layout System (CSS Grid + Plugin Slots)
```css
/* src/raphael/tui.css — Textual CSS */
Screen {
    layout: grid;
    grid-size: 4 3;
    grid-gutter: 1;
    /* 
     * Row 0: Header (colspan 4)
     * Row 1: Sidebar (col 0) | Center (col 1-2) | Stream (col 3)
     * Row 2: Footer (colspan 4)
     * Plugin panels can occupy: left-sidebar, right-stream, bottom-dock, center-tabs
    */
}

#header { row-span: 1; column-span: 4; height: 3; }
#sidebar { row-start: 1; row-span: 1; column-span: 1; width: 32; }
#center { row-start: 1; row-span: 1; column-span: 2; }
#stream { row-start: 1; row-span: 1; column-span: 1; width: 42; }
#footer { row-start: 2; row-span: 1; column-span: 4; height: 1; }

/* Plugin panel slots */
.plugin-slot-left { /* Additional left panel */ }
.plugin-slot-right { /* Additional right panel */ }
.plugin-slot-bottom { /* Bottom dock */ }
.plugin-slot-tab { /* Tab in center */ }
```

### 6.2 Layout Presets (`--layout`)
| Preset | Configuration | Use Case |
| :--- | :--- | :--- |
| `default` | Sidebar + Center + Stream | General purpose |
| `writing` | Sidebar (outline) + Center (editor) + Stream (refs) | Creative writing |
| `research` | Sidebar (citations) + Center (note) + Right (zotero panel) | Academic research |
| `kanban` | Sidebar (projects) + Center (kanban board) + Stream (tasks) | Task management |
| `minimal` | Center only (full width) | Distraction-free reading |

### 6.3 TUI Panel Plugin API (`BaseTUIPanelPlugin`)
```python
class BaseTUIPanelPlugin:
    """Plugin provides a Textual Widget tree for a panel slot."""
    
    # Metadata (from manifest)
    slot: str = "right"           # left, right, bottom, tab
    title: str = "Panel"          # Display title
    icon: str = "📋"              # Emoji/icon
    default_visible: bool = True  # Show by default
    
    async def render(self, context: TUIContext) -> Widget:
        """Return a Textual Widget (Container, ListView, DataTable, etc.)"""
        raise NotImplementedError
    
    async def on_mount(self, context: TUIContext) -> None:
        """Called when panel is mounted (setup subscriptions, etc.)"""
        pass
    
    async def on_unmount(self) -> None:
        """Cleanup"""
        pass
    
    async def on_note_change(self, note: Note) -> None:
        """React to note selection change in center panel"""
        pass
    
    async def on_stream_message(self, message: StreamMessage) -> None:
        """React to Raphael stream messages (Report, Notice, etc.)"""
        pass

# TUIContext provided to plugin:
@dataclass
class TUIContext:
    current_note: Note | None
    vault_path: Path
    db: Database
    service: Raphael
    locale: str
    theme: Theme
    # Plugin can call back to core via service (read-only recommended)
```

### 6.4 Built-in Plugin Panels (Core Pack)
| Panel | Slot | Capability | Description |
| :--- | :--- | :--- | :--- |
| **Timeline** | `right` | `tui_panel:timeline` | Chronological view of notes, edits, links |
| **Citation Graph** | `right` | `tui_panel:citation_graph` | Zotero/Obsidian citation network (GraphViz-style) |
| **Outline** | `left` | `tui_panel:outline` | Document outline (headings, tasks, entities) |
| **Kanban** | `center-tab` | `tui_panel:kanban` | Task board from `rph split` + journal notes |
| **Graph Explorer** | `right` | `tui_panel:graph_explorer` | Interactive knowledge graph (cytoscape-style) |
| **Plugin Manager** | `bottom` | `tui_panel:plugin_manager` | Enable/disable/update plugins from TUI |

### 6.5 Keybindings (Vim + Standard)
| Key | Action | Context |
| :--- | :--- | :--- |
| `j` / `k` / `↓` / `↑` | Navigate list | Sidebar, Center, Stream |
| `Enter` / `l` / `→` | Open/Select | Notes list, Graph nodes |
| `h` / `←` | Back/Close | Detail view, Panels |
| `/` | Focus filter/search | Sidebar (notes), Center (find in note) |
| `?` | Help / Keybindings overlay | Global |
| `g` `g` | Go to top | Lists |
| `G` | Go to bottom | Lists |
| `Ctrl+p` | Command palette | Global |
| `Ctrl+t` | Toggle theme (dark/high-contrast) | Global |
| `Ctrl+m` | Toggle reduced motion | Global |
| `1`..`4` | Focus panel (sidebar/center/stream/plugin) | Global |
| `Tab` / `Shift+Tab` | Next/Prev focusable | Global |
| `q` / `Esc` | Quit / Close modal | Global |
| `r` | Reload (reindex) | Global |
| `Space` | Toggle task (kanban) | Kanban panel |

---

## 7. Theme System — **NEW v2.0**

### 7.1 CSS Variables (Textual CSS)
```css
/* src/raphael/themes/base.tcss — Base theme (Dark/Cyber-Arcane) */
$surface: #0d1117;
$panel: #161b22;
$primary: #58a6ff;
$primary-darken-2: #1f6feb;
$secondary: #8b949e;
$accent: #a371f7;
$success: #3fb950;
$warning: #d29922;
$error: #f85149;
$text: #e6edf3;
$text-muted: #8b949e;
$border: #30363d;
$focus-ring: #58a6ff;

/* Semantic roles */
$report: $success;      /* [Report] — facts */
$notice: $accent;       /* [Notice] — proactive insights */
$synthesis: $primary;   /* [Synthesis] — merged output */
$warning: $warning;     /* [Warning] — degradation/heuristic */
$error: $error;         /* [Error] — failures */
```

### 7.2 High Contrast Theme (`--high-contrast` or `prefers-contrast: more`)
```css
/* src/raphael/themes/high-contrast.tcss */
$surface: #000000;
$panel: #000000;
$primary: #00ffff;
$accent: #ffff00;
$success: #00ff00;
$warning: #ffff00;
$error: #ff0000;
$text: #ffffff;
$text-muted: #cccccc;
$border: #ffffff;
$focus-ring: #ffff00;

/* Force all text to meet WCAG 2.2 AA (7:1 for normal, 4.5:1 for large) */
```

### 7.3 Reduced Motion (`prefers-reduced-motion: reduce` or `--reduced-motion`)
```css
/* src/raphael/themes/reduced-motion.tcss */
* {
    animation: none !important;
    transition: none !important;
    scroll-behavior: auto !important;
}
```

### 7.4 Color-Blind Safe Palette (Default)
- Tested with **Coblis** (Protanopia, Deuteropia, Tritanopia)
- No color-only information (icons + text labels always)
- Palette: Blue (`#58a6ff`), Purple (`#a371f7`), Green (`#3fb950`), Orange (`#d29922`), Red (`#f85149`) — distinguishable in all CVD types

### 7.5 Theme Switching
```bash
# CLI
rph config set theme high-contrast
rph config set theme auto          # Follows system prefers-color-scheme

# TUI
Ctrl+t        # Cycle: dark → high-contrast → light (if added)
Ctrl+m        # Toggle reduced motion
```

---

## 8. Internationalization (i18n) Design — **NEW v2.0**

### 8.1 Fluent Resource Structure
```
src/raphael/locales/
├── en.ftl          # English (fallback)
├── id.ftl          # Bahasa Indonesia (primary)
├── zh.ftl          # Chinese (community)
├── ja.ftl          # Japanese (community)
└── ...             # Extensible
```

### 8.2 Fluent Syntax Example (`id.ftl`)
```ftl
# CLI Messages
capture-saved = Catatan disimpan { $id } ke kategori { $category } ({ $elapsed_ms }ms)
capture-title =    { $title }
capture-tags =    Tags: { $tags }
capture-links = [Notice] Terdeteksi { $relation } ({ $percent }%) dengan '{ $target_title }'

ask-answer = { $answer }
ask-sources =    [muted]Sumber: { $ids } · { $elapsed_ms }ms[/]
ask-heuristic = [Warning] LLM lokal tidak aktif — jawaban dibangun dari catatan mentah.

plugin-install-success = Plugin { $name } v{ $version } terpasang.
plugin-install-unsigned = [Warning] Plugin unsigned — sandbox diperketat.

tui-welcome = [report]RAPHAEL[/] siap. j/k navigasi · enter buka · / filter · r reload
tui-stream-report = [report]{ $message }[/]
tui-stream-notice = [notice]{ $message }[/]
```

### 8.3 CLI Integration
```python
# src/raphael/i18n.py
from fluent.runtime import FluentLocalization, FluentBundle

class I18n:
    def __init__(self, locale: str = "id_ID"):
        self.locale = locale
        self.bundle = FluentBundle.from_files(locale, ["locales/{locale}.ftl"])
    
    def t(self, key: str, **args) -> str:
        msg = self.bundle.get_message(key)
        if msg is None and self.locale != "en_US":
            # Fallback to English
            return I18n("en_US").t(key, **args)
        return self.bundle.format_pattern(msg.value, args)

# Usage in CLI:
console.print(i18n.t("capture-saved", id=note.id, category=note.category, elapsed_ms=elapsed))
```

### 8.4 TUI Integration
```python
# Textual supports i18n via `app.locale` and `gettext` — we bridge Fluent
class RaphaelTUI(App):
    def __init__(self, locale: str = "id_ID"):
        super().__init__()
        self.i18n = I18n(locale)
    
    def compose(self):
        yield Header(show_clock=True)
        yield Static(self.i18n.t("tui-sidebar-title"), classes="panel-title")
        # ... widgets use self.i18n.t("key")
```

### 8.5 Plugin i18n
```toml
# In raphael-plugin.toml
[i18n]
description_id = "Integrasi Zotero untuk manajemen referensi akademik"
description_en = "Zotero integration for academic reference management"
```

---

## 9. Accessibility (A11y) Checklist — WCAG 2.2 AA Equivalent

| Kriteria | Implementasi | Verifikasi |
| :--- | :--- | :--- |
| **1.1.1 Non-text Content** | All icons have text labels; emoji have ARIA labels | `axe-core` + manual |
| **1.3.1 Info & Relationships** | Semantic HTML/Textual roles (list, button, heading, region) | Screen reader test (NVDA, VoiceOver, Orca) |
| **1.4.3 Contrast (Minimum)** | 7:1 normal text, 4.5:1 large text (High Contrast: 7:1 all) | `color-contrast` audit |
| **1.4.4 Resize Text** | `TEXTUAL_TEXT_SIZE` env scales all text proportionally | Zoom test 200% |
| **1.4.10 Reflow** | Textual responsive layout; no horizontal scroll at 320px width | Mobile viewport test |
| **1.4.11 Non-text Contrast** | Focus ring 3px, 3:1 against background | Visual audit |
| **1.4.12 Text Spacing** | Textual default line-height 1.5, letter-spacing 0.12em | CSS audit |
| **2.1.1 Keyboard** | All actions reachable via keyboard (Vim + Tab) | Keyboard-only test |
| **2.1.2 No Keyboard Trap** | `Esc`/`q` always exits modals/panels | Keyboard test |
| **2.4.3 Focus Order** | Logical `Tab` order: Sidebar → Center → Stream → Footer | Tab navigation test |
| **2.4.7 Focus Visible** | Always visible focus ring (3px, high contrast) | Visual test |
| **2.5.5 Target Size** | Minimum 44x44px touch targets (Textual default) | Touch test |
| **3.2.1 On Focus** | No auto-submit on focus; explicit `Enter` | Interaction test |
| **3.3.2 Labels** | All inputs have labels (filter, command palette) | Screen reader test |
| **4.1.2 Name, Role, Value** | Textual widgets expose correct ARIA roles | `axe-core` + AT test |

### Reduced Motion Support
```css
@media (prefers-reduced-motion: reduce) {
    * { animation: none !important; transition: none !important; }
}
```
- Disables: List animations, panel transitions, spinner, stream scroll animation
- Controlled via `--reduced-motion` flag or `config.toml [ui] reduced_motion = true`

### High Contrast Support
```css
@media (prefers-contrast: more) {
    /* Auto-enable high-contrast theme */
}
```
- Controlled via `--high-contrast` flag or `config.toml [ui] high_contrast = true`

---

## 10. Export & Publish CLI (`rph export`) — **NEW v2.0**

```bash
$ rph export note-123 --format pdf --output bab_1.pdf
[Report] Mengekspor via plugin: academic_cite (latex → pdf)
[Report] Ditulis ke bab_1.pdf (2.1 MB)

$ rph export project:riset-s2 --format notion --output "Riset S2 Draft"
[Report] Mengekspor 47 catatan ke Notion...
[Report] Halaman dibuat: https://notion.so/Riset-S2-Draft-abc123

$ rph export --format bibtex --output references.bib
[Report] Ekspor BibTeX via plugin: zotero
[Report] 47 entri ditulis ke references.bib
```

### Supported Formats (Core + Plugin)
| Format | MIME Type | Provider |
| :--- | :--- | :--- |
| `md` | `text/markdown` | Core |
| `docx` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | Core |
| `pdf` | `application/pdf` | Plugin: `academic_cite` (Typst), `screenplay` (WeasyPrint) |
| `latex` | `application/x-latex` | Plugin: `academic_cite` |
| `epub` | `application/epub+zip` | Plugin: `epub_exporter` |
| `html` | `text/html` | Core (Markdown → HTML) |
| `bibtex` | `application/x-bibtex` | Plugin: `zotero` |
| `notion` | `application/json` (API) | Plugin: `notion_sync` |
| `ghost` | `application/json` (API) | Plugin: `ghost_publish` |
| `substack` | `application/json` (API) | Plugin: `substack_publish` |

---

## 11. Auto-Update UX (`rph self-update`) — **NEW v2.0**

```bash
$ rph self-update --check
[Report] Versi saat ini: 0.4.0 (plugin-protocol: 1.0.0, schema: 1.3.0)
[Report] Versi terbaru (stable): 0.4.1
[Notice] Perubahan: Bug fix sqlite-vec ARM64, Plugin sandbox Windows, i18n ID
[Report] Ukuran unduhan: 42 MB (full) / 3.2 MB (bsdiff patch from 0.4.0)

$ rph self-update
[Report] Mengunduh rph-linux-x64 v0.4.1...
[Report] Memverifikasi signature (cosign/sigstore)...
[Report] Memverifikasi checksum SHA256...
[Report] Menerapkan patch bsdiff (3.2 MB)...
[Report] Update berhasil! Versi baru: 0.4.1
[Notice] Jalankan 'rph doctor' untuk verifikasi stack.

$ rph self-update --rollback
[Report] Rollback ke versi 0.4.0...
[Report] Rollback berhasil.
```

### Update Channels
| Channel | Description | Stability |
| :--- | :--- | :--- |
| `stable` | Default. SemVer patch/minor. Tested CI + staged rollout. | High |
| `beta` | Pre-release (rc, beta). New features, may have bugs. | Medium |
| `nightly` | Built from `main` every night. Bleeding edge. | Low |

---

## 12. Error & Warning Design — Consistent Persona

| Label | Warna | Ikon | Gunakan Untuk |
| :--- | :--- | :--- | :--- |
| `[Report]` | Green (`$success`) | ✅ | Fakta, konfirmasi sukses, metrik |
| `[Notice]` | Purple (`$accent`) | 💡 | Insight proaktif, saran, informasi kontekstual |
| `[Synthesis]` | Blue (`$primary`) | 📝 | Hasil sintesis, merge, transformasi |
| `[Warning]` | Orange (`$warning`) | ⚠️ | Degradasi (heuristic), unsigned plugin, konfigurasi suboptimal |
| `[Error]` | Red (`$error`) | ❌ | Kegagalan operasi, validasi gagal, sandbox violation |

**Format:** `[Label] Pesan utama. [muted]Detail teknis opsional[/]`

---

## 13. Jembatan ke Dokumen Lain

1. **`ARCHITECT.md` v2.0** — Plugin Host, Sandbox Manager, Binary Builder, Sync Engine, i18n/A11y infra
2. **`AGENTS.md` v2.0** — Plugin Agent Interface, Capability Injection, Structured Output Contracts
3. **`GOVERNANCE.md`** — RFC Process, ADR Log, Maintainer Ladder, Contributor Path
4. **`pdk/raphael-plugin-schema.json`** — JSON Schema for manifest (authoritative)
5. **`src/raphael/themes/*.tcss`** — Theme CSS files
6. **`src/raphael/locales/*.ftl`** — Fluent translation files