# Agent & Cognitive Architecture: Project RAPHAEL (CLI Edition) v2.0
**Responsive Autonomous Personal Hub for Analytical & Executive Logic**

* **Versi Dokumen:** 2.0.0 — Plugin-Aware Cognitive Pipeline
* **Status:** Approved Cognitive Blueprint (Aligned with PRD v3.0, ARCHITECT.md v2.0, DESIGN.md v2.0)
* **Pola Orkestrasi:** Deterministic Router + Specialized Micro-Agents + **Plugin Capability Injection**
* **Mesin Utama (Offline):** Local LLM via Ollama (`qwen2.5:7b`, `llama3.1:8b`) + `bge-m3` (Embedding)
* **Referensi:** PRD v3.0 §4, §7; ARCHITECT.md v2.0 §7, §8; DESIGN.md v2.0 §3, §6

---

## 1. Filosofi Desain Agen (Mengapa Sub-Agent + Plugin?) — *Diperluas*

Membuat satu AI melakukan segalanya dalam satu *prompt* panjang akan menurunkan akurasi, terutama pada model lokal (7B/8B parameter) yang memiliki keterbatasan *working memory*.

Project RAPHAEL menerapkan prinsip **"Satu Sub-Skill = Satu Sub-Agen Spesialis"** — **diperluas ke Plugin**:

1. **Context Window Hygiene:** Setiap sub-agen (core maupun plugin) hanya menerima data yang relevan dengan tugasnya.
2. **Structured Output First:** Semua agen (core + plugin) wajib mengeluarkan output **JSON murni** (divalidasi dengan `Pydantic` + JSON Schema), bukan teks percakapan. Hanya lapisan terakhir (*Persona Formatter*) yang berbicara dengan gaya bahasa Raphael.
3. **Zero-Hallucination Grounding:** Agen dilarang mengarang fakta di luar catatan yang ada di `~/.raphael/vault/`, kecuali pengguna secara eksplisit meminta ide kreatif (*brainstorming*).
4. **Capability Injection (NEW v2.0):** Core agen dapat **delegan** ke plugin capability via JSON-RPC. Plugin menerima *capability token* (JWT) dan *context minimal* — isolasi penuh.
5. **Graceful Degradation:** Jika plugin gagal/timeout/unavailable → core fallback ke heuristic/local LLM. Tidak pernah *silent failure*.

---

## 2. Peta Orkestrasi Sub-Agen v2.0 (The Cognitive Pipeline + Plugins)

```text
                        [ Input Terminal Pengguna (`rph ...`) ]
                                           |
                                           v
                         +-----------------------------------+
                         |   0. CHANT ANNULMENT (Router)     |
                         |  - Heuristic Intent Classification|
                         |  - Optional: Plugin IntentRouter  |
                         +-----------------+-----------------+
                                           |
        +----------------------------------+----------------------------------+
        | (Input Catatan / File)           | (Pertanyaan / Diskusi)           | (Perintah Gabung/Pecah)
        v                                  v                                  v
+-----------------------+        +-----------------------+        +-----------------------+
| 1. APPRAISAL AGENT    |        | 3. RETRIEVER AGENT    |        | 4. SYNTHESIZER &      |
| (Analytical Appraisal)|        | (All of Creation)     |        |    SEPARATOR AGENT    |
|                       |        |                       |        |                       |
| Core: Appraiser       |        | Core: HybridRetriever |        | Core: Synthesizer     |
| Plugin: AppraiserPlugin|       | Plugin: RetrieverPlugin|       | Plugin: SynthesizerPl.|
|                       |        | Plugin: LinkerPlugin  |        | Core: Separator       |
| - Ekstrak Judul & Tag |        | - Hybrid Search (BM25|        | Plugin: SeparatorPl.  |
| - Ekstrak Entitas     |        |   + Vector + Graph)   |        |                       |
| - Buat Ringkasan      |        | - Deteksi Kontradiksi |        | - Gabung draf (.md)   |
| - Kategori & Tag      |        | - Saran Proaktif      |        | - Pecah Task (To-Do)  |
+-----------+-----------+        +-----------+-----------+        +-----------+-----------+
            |                                |                              |
            |         +------------------------+--------------------------+
            |         |                        |                          |
            v         v                        v                          v
+-----------------------+        +-----------------------+        +-----------------------+
| 2. LINKER AGENT       |        | 5. WORKER AGENT       |        | 6. EXPORTER AGENT     |
| (Parallel Processing) |        | (Background Queue)    |        | (Export & Publish)    |
|                       |        |                       |        |                       |
| Core: Linker          |        | Core: Worker          |        | Core: Exporter (md)   |
| Plugin: LinkerPlugin  |        | Plugin: WorkerPlugin  |        | Plugin: ExporterPlugin|
|                       |        |                       |        |                       |
| - Cari benang merah   |        | - APPRAISE (async)    |        | - md, docx (core)     |
| - Buat relasi Graph   |        | - EMBED (async)       |        | - pdf, latex, epub    |
| - Saran Proaktif      |        | - FIND_LINKS (idle)   |        | - bibtex, notion, etc |
+-----------+-----------+        +-----------+-----------+        +-----------+-----------+
            |                                |                              |
            +----------------------------------+------------------------------+
                                               |
                                               v
                                     +-----------------------+
                                     | 7. PERSONA FORMATTER  |
                                     | (Raphael Voice Layer) |
                                     |                       |
                                     | Output: [Report]      |
                                     |         [Notice]      |
                                     |         [Synthesis]   |
                                     |         [Warning]     |
                                     |         [Error]       |
                                     +-----------------------+
                                               |
                    +--------------------------+--------------------------+
                    |                          |                          |
                    v                          v                          v
            [ CLI Output ]             [ TUI Stream Panel ]         [ Plugin Callback ]
            (Rich markup)              (RichLog widget)             (JSON-RPC response)
```

---

## 3. Capability Injection Architecture (NEW v2.0)

### 3.1 Core Agent → Plugin Delegation Flow

```python
# src/raphael/brain/router.py — Agent-to-Plugin Routing
class AgentRouter:
    """Routes agent tasks to core implementation or plugin capability."""
    
    def __init__(self, service: Raphael):
        self.service = service
        self.plugin_host = service.plugin_host  # PluginHost instance
    
    async def appraise(self, note: Note, hint: str | None = None) -> AppraisalResult:
        # 1. Try plugin appraisers first (if enabled and match context)
        for plugin_name, capability_name in self._get_appraiser_plugins(note):
            try:
                token = self.plugin_host.get_capability_token(plugin_name, "appraiser")
                result = await self.plugin_host.call(
                    plugin_name, "appraiser", "appraise",
                    {"note": note.to_dict(), "hint": hint},
                    token=token
                )
                return AppraisalResult.from_dict(result, engine=f"plugin:{capability_name}")
            except (PluginError, TimeoutError, ValidationError) as e:
                log.warning(f"Plugin appraiser {capability_name} failed: {e}")
                continue  # Try next plugin
        
        # 2. Fallback to core Appraiser (local LLM or heuristic)
        return await self.service.appraiser.appraise(note.body, hint=hint)
    
    async def retrieve(self, query: str, limit: int = 10) -> SearchHits:
        # Core HybridRetriever is primary; plugins can augment
        core_hits = await self.service.retriever.search(query, limit=limit)
        
        # Plugin retrievers run in parallel for augmentation
        plugin_tasks = []
        for plugin_name, capability_name in self._get_retriever_plugins():
            token = self.plugin_host.get_capability_token(plugin_name, "retriever")
            plugin_tasks.append(
                self.plugin_host.call(
                    plugin_name, "retriever", "retrieve",
                    {"query": query, "limit": limit},
                    token=token
                )
            )
        
        plugin_results = await asyncio.gather(*plugin_tasks, return_exceptions=True)
        # Merge: Reciprocal Rank Fusion (core + plugins)
        return self._fuse_results(core_hits, plugin_results)
    
    # Similar for synthesize, split, export, sync, worker...
```

### 3.2 Capability Token (JWT RS256) — Security Boundary

```python
# src/raphael/plugins/tokens.py
@dataclass
class CapabilityToken:
    plugin_name: str
    capability: str           # "appraiser", "retriever", etc.
    capability_name: str      # "zotero_appraiser"
    permissions: Permissions  # Filesystem/network allowlist (from manifest)
    resources: Resources      # CPU/RAM limits
    vault_path: Path          # Scoped to user's vault
    db_path: Path             # Scoped to user's DB
    iat: int                  # Issued at
    exp: int                  # Expires (1 hour, rotated)
    nonce: str                # Replay protection

# Plugin validates token on every call:
# 1. Verify RS256 signature (core public key)
# 2. Check exp > now
# 3. Check capability matches endpoint
# 4. Enforce permissions/resources via SandboxManager
```

### 3.3 Plugin Capability Interfaces (JSON Schema Contracts)

> **Authoritative schemas:** `src/raphael/brain/contracts.py` + `pdk/raphael-plugin-schema.json`

#### 3.3.1 Appraiser Capability
```json
{
  "method": "appraise",
  "request": {
    "note": { "type": "object", "properties": {
      "id": {"type": "string"},
      "title": {"type": "string"},
      "body": {"type": "string"},
      "category": {"type": "string"},
      "tags": {"type": "array", "items": {"type": "string"}},
      "entities": {"type": "array", "items": {"type": "string"}}
    }, "required": ["id", "body"]},
    "hint": {"type": ["string", "null"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "title": {"type": "string", "maxLength": 90},
      "summary": {"type": "string", "maxLength": 400},
      "tags": {"type": "array", "items": {"type": "string", "pattern": "^[a-z0-9-]+$"}, "maxItems": 6},
      "entities": {"type": "array", "items": {"type": "string"}, "maxItems": 10},
      "category": {"type": "string", "enum": ["inbox", "projects", "references", "synthesized", "journal"]},
      "key_points": {"type": "array", "items": {"type": "string"}, "maxItems": 3}
    },
    "required": ["title", "summary", "tags", "entities", "category"]
  }
}
```

#### 3.3.2 Retriever Capability
```json
{
  "method": "retrieve",
  "request": {
    "query": {"type": "string"},
    "context": {"type": ["object", "null"], "properties": {
      "current_note_id": {"type": ["string", "null"]},
      "project": {"type": ["string", "null"]},
      "tags": {"type": "array", "items": {"type": "string"}}
    }},
    "limit": {"type": "integer", "minimum": 1, "maximum": 50}
  },
  "response": {
    "type": "object",
    "properties": {
      "hits": {"type": "array", "items": {"type": "object", "properties": {
        "note_id": {"type": "string"},
        "title": {"type": "string"},
        "score": {"type": "number", "minimum": 0, "maximum": 1},
        "match_snippet": {"type": "string"},
        "source": {"type": "string", "enum": ["core", "plugin:name"]}
      }}}
    },
    "required": ["hits"]
  }
}
```

#### 3.3.3 Synthesizer Capability
```json
{
  "method": "synthesize",
  "request": {
    "notes": {"type": "array", "items": {"$ref": "#/definitions/Note"}},
    "instruction": {"type": ["string", "null"]},
    "title": {"type": ["string", "null"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "title": {"type": "string"},
      "markdown": {"type": "string"},
      "sources": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["title", "markdown", "sources"]
  }
}
```

#### 3.3.4 Separator Capability
```json
{
  "method": "split",
  "request": {
    "text": {"type": "string"},
    "goal": {"type": ["string", "null"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "goal": {"type": "string"},
      "tasks": {"type": "array", "items": {"type": "object", "properties": {
        "title": {"type": "string"},
        "detail": {"type": "string"},
        "priority": {"type": "string", "enum": ["high", "medium", "low"]},
        "estimate": {"type": "string"}
      }}}
    },
    "required": ["goal", "tasks"]
  }
}
```

#### 3.3.5 Worker Capability
```json
{
  "method": "execute",
  "request": {
    "job": {"type": "object", "properties": {
      "job_id": {"type": "integer"},
      "job_type": {"type": "string", "enum": ["APPRAISE", "EMBED", "FIND_LINKS", "SYNTHESIZE", "CUSTOM"]},
      "payload": {"type": "object"}
    }, "required": ["job_id", "job_type", "payload"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "success": {"type": "boolean"},
      "result": {"type": "object"},
      "error": {"type": ["string", "null"]}
    },
    "required": ["success"]
  }
}
```

#### 3.3.6 TUI Panel Capability
```json
{
  "method": "render",
  "request": {
    "context": {"type": "object", "properties": {
      "current_note": {"$ref": "#/definitions/Note", "nullable": true},
      "vault_path": {"type": "string"},
      "locale": {"type": "string"},
      "theme": {"type": "string"},
      "visible_notes": {"type": "array", "items": {"$ref": "#/definitions/Note"}}
    }, "required": ["vault_path", "locale", "theme"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "widget_tree": {"type": "object", "description": "Textual Widget JSON (Container, ListView, DataTable, etc.)"},
      "title": {"type": "string"},
      "icon": {"type": "string"},
      "slot": {"type": "string", "enum": ["left", "right", "bottom", "tab"]},
      "focusable": {"type": "boolean"}
    },
    "required": ["widget_tree", "title", "slot"]
  }
}
```

#### 3.3.7 Sync Capability
```json
{
  "method": "push",
  "request": {
    "vault": {"type": "object", "properties": {
      "notes": {"type": "array", "items": {"$ref": "#/definitions/Note"}},
      "links": {"type": "array", "items": {"$ref": "#/definitions/Link"}},
      "rules": {"type": "array", "items": {"type": "object"}}
    }, "required": ["notes", "links", "rules"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "success": {"type": "boolean"},
      "synced_count": {"type": "integer"},
      "conflicts": {"type": "array", "items": {"type": "object"}},
      "error": {"type": ["string", "null"]}
    },
    "required": ["success"]
  }
}
```

#### 3.3.8 Exporter Capability
```json
{
  "method": "export",
  "request": {
    "note": {"$ref": "#/definitions/Note"},
    "format": {"type": "string", "enum": ["pdf", "latex", "epub", "html", "bibtex", "notion", "ghost", "substack"]}
  },
  "response": {
    "type": "object",
    "properties": {
      "content_base64": {"type": "string"},
      "mime_type": {"type": "string"},
      "filename": {"type": "string"}
    },
    "required": ["content_base64", "mime_type", "filename"]
  }
}
```

---

## 4. Core Agent Implementations (Updated for v2.0)

### 4.1 Appraiser (Core) — `src/raphael/brain/agents.py`
```python
class Appraiser:
    """Analytical Appraisal: title, summary, tags, entities, category."""
    
    def __init__(self, llm: LLM, db: Database | None = None):
        self.llm = llm
        self.db = db
    
    def appraise(self, text: str, *, hint: str | None = None, default_category: str = "inbox") -> AppraisalResult:
        # 1. Heuristic fallback (no LLM)
        if not self.llm.local_available():
            return self._heuristic(text, default_category)
        
        # 2. LLM call with structured output (Pydantic + Instructor)
        system = f"{BASE_PERSONA}{_rules_block(self.db)}\n\n" + APPRAISAL_SYSTEM_PROMPT
        user = f"Note to analyse:\n\n{truncate(text, 6000)}"
        if hint:
            user += f"\n\nUser hint: {hint}"
        
        try:
            data = self.llm.json_chat([...], APPRAISAL_SCHEMA)
            return self._parse_result(data, default_category)
        except LLMError:
            return self._heuristic(text, default_category)
```

### 4.2 HybridRetriever (Core) — `src/raphael/brain/memory.py`
```python
class HybridRetriever:
    """BM25 (FTS5) + Vector (sqlite-vec) + Graph (note_links) → Reciprocal Rank Fusion."""
    
    def search(self, query: str, *, limit: int = 10, tag: str | None = None) -> list[SearchHit]:
        # 1. FTS5 BM25
        fts_hits = self._fts_search(query, limit=limit*2, tag=tag)
        
        # 2. Vector similarity (if embeddings available)
        vec_hits = self._vec_search(query, limit=limit*2) if self.llm.local_available() else []
        
        # 3. Graph expansion (note_links)
        graph_hits = self._graph_expand(fts_hits[:5] + vec_hits[:5], limit=limit)
        
        # 4. Reciprocal Rank Fusion
        fused = self._rrf_fuse([fts_hits, vec_hits, graph_hits], limit=limit)
        return fused
```

### 4.3 Answerer (Core) — `src/raphael/brain/agents.py`
```python
class Answerer:
    """Grounded Q&A over local vault (zero hallucination)."""
    
    def answer(self, question: str, context: str, notes: Sequence[Note], *, history: Sequence[dict] | None = None) -> str:
        if not context.strip():
            return "Tidak ada catatan lokal yang cocok. Gunakan 'rph add' atau 'rph ingest'."
        
        system = f"{BASE_PERSONA}{_rules_block(self.db)}\n\n" + QA_SYSTEM_PROMPT
        messages = [{"role": "system", "content": system}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": question})
        
        try:
            return self.llm.chat(messages, temperature=0.2).strip()
        except LLMError:
            return self._fallback(question, notes)
    
    def find_contradictions(self, notes: Sequence[Note]) -> list[dict]:
        # Used by `rph ask --audit` and daemon
        if len(notes) < 2 or not self.llm.local_available():
            return []
        # LLM call with CONTRADICTION_SCHEMA
        ...
```

### 4.4 Synthesizer (Core) — `src/raphael/brain/agents.py`
```python
class Synthesizer:
    """Synthesize: merge notes into one coherent Markdown document."""
    
    def synthesize(self, notes: Sequence[Note], *, instruction: str | None = None, title: str | None = None) -> SynthesisResult:
        if not self.llm.local_available():
            return self._fallback(notes, title or f"Sintesis: {notes[0].title}", instruction)
        
        material = "\n\n---\n\n".join(f"### Sumber {i}: {n.title} (id: {n.id})\n{truncate(n.body, 2500)}" for i, n in enumerate(notes, 1))
        system = f"{BASE_PERSONA}{_rules_block(self.db)}\n\n" + SYNTHESIS_SYSTEM_PROMPT
        user = f"Sources:\n\n{material}"
        if instruction:
            user += f"\n\nAdditional instruction: {instruction}"
        
        try:
            markdown = self.llm.chat([...], temperature=0.3).strip()
            return SynthesisResult(title=_h1_title(markdown) or title, markdown=markdown, sources=[n.id for n in notes], engine=self.llm.engine)
        except LLMError:
            return self._fallback(notes, title, instruction)
```

### 4.5 Separator (Core) — `src/raphael/brain/agents.py`
```python
class Separator:
    """Separate: break a large goal into actionable terminal tasks."""
    
    def split(self, text: str, *, goal: str | None = None) -> SplitResult:
        if not self.llm.local_available():
            return self._heuristic(text, goal)
        
        system = f"{BASE_PERSONA}{_rules_block(self.db)}\n\n" + SPLIT_SYSTEM_PROMPT
        user = f"Goal: {goal or 'derive from material'}\n\nMaterial:\n{truncate(text, 6000)}"
        
        try:
            data = self.llm.json_chat([...], SPLIT_SCHEMA)
            return self._parse_result(data, goal)
        except LLMError:
            return self._heuristic(text, goal)
```

### 4.6 Linker (Core) — `src/raphael/brain/agents.py`
```python
class Linker:
    """All of Creation: propose typed relations between notes."""
    
    def link(self, note: Note, candidates: Sequence[tuple[Note, float]]) -> list[Link]:
        # 1. Heuristic links (vector similarity → "similar")
        links = [Link(source=note.id, target=c.id, type="similar", score=score, reasoning="Kemiripan semantik vektor.") for c, score in candidates]
        
        # 2. LLM classification (if available) → "contradicts", "expands_on"
        if self.llm.local_available():
            listing = "\n\n".join(f"[{i}] {c.title}\n{truncate(c.summary or c.body, 400)}" for i, (c, _) in enumerate(candidates, 1))
            system = f"{BASE_PERSONA}{_rules_block(self.db)}\n\n" + LINKER_SYSTEM_PROMPT
            user = f"SOURCE:\n{note.title}\n{truncate(note.summary or note.body, 800)}\n\nCANDIDATES:\n{listing}"
            try:
                data = self.llm.json_chat([...], LINK_SCHEMA)
                self._apply_classifications(links, data)
            except LLMError:
                pass
        return links
```

### 4.7 Worker (Core) — `src/raphael/daemon/worker.py`
```python
class Worker(threading.Thread):
    """Background job executor (Skill: Parallel Processing)."""
    
    def run(self):
        while not self._stop.is_set():
            job = self.service.db.claim_job()
            if job is None:
                self._maybe_idle_linking()  # Idle: find links for orphaned notes
                self._stop.wait(self.interval)
                continue
            
            try:
                # Core job types
                if job.job_type in {"APPRAISE", "EMBED", "FIND_LINKS", "REINDEX", "SYNTHESIZE"}:
                    self.service.process_job(job.job_type, job.payload)
                # Plugin worker jobs
                elif job.job_type.startswith("PLUGIN:"):
                    plugin_name = job.job_type.split(":", 1)[1]
                    self._delegate_to_plugin_worker(plugin_name, job.payload)
                else:
                    raise ValueError(f"Unknown job type: {job.job_type}")
            except Exception as e:
                self.service.db.retry_job(job.job_id, str(e)[:400])
```

---

## 5. Plugin Agent Implementations (Reference)

### 5.1 Plugin Appraiser Example (Zotero)
```python
# plugins/zotero/src/zotero/appraiser.py
from raphael.plugins.contracts import APPRAISAL_SCHEMA
from raphael.models import Note, AppraisalResult

class ZoteroAppraiser:
    """Appraise academic papers from Zotero library."""
    
    async def appraise(self, note: Note, hint: str | None = None) -> AppraisalResult:
        # Detect if note is a Zotero item (tag: zotero, source: zotero://)
        if not self._is_zotero_item(note):
            return AppraisalResult(engine="skipped")  # Defer to core
        
        # Extract metadata from Zotero API
        metadata = await self._fetch_zotero_metadata(note.source)
        
        return AppraisalResult(
            title=metadata.title[:90],
            summary=metadata.abstract[:400] if metadata.abstract else "",
            tags=["academic", "paper", metadata.year, metadata.journal] if metadata.journal else ["academic", "paper"],
            entities=[metadata.doi, metadata.authors[:3]],
            category="references",
            key_points=[
                f"DOI: {metadata.doi}" if metadata.doi else "",
                f"Citations: {metadata.citation_count}" if metadata.citation_count else "",
            ],
            engine="plugin:zotero_appraiser"
        )
```

### 5.2 Plugin Retriever Example (Zotero)
```python
# plugins/zotero/src/zotero/retriever.py
from raphael.plugins.contracts import RETRIEVER_SCHEMA
from raphael.models import SearchHit

class ZoteroRetriever:
    """Search Zotero library as additional retrieval source."""
    
    async def retrieve(self, query: str, context: dict | None = None, limit: int = 10) -> list[SearchHit]:
        # Query Zotero local API (http://127.0.0.1:23119)
        results = await self._zotero_search(query, limit=limit)
        
        return [
            SearchHit(
                note_id=f"zotero:{item.key}",
                title=item.title,
                score=item.relevance_score,
                match_snippet=item.abstract[:200] if item.abstract else "",
                source="plugin:zotero_retriever"
            )
            for item in results
        ]
```

### 5.3 Plugin Synthesizer Example (Academic Cite)
```python
# plugins/academic_cite/src/academic_cite/synthesizer.py
from raphael.plugins.contracts import SYNTHESIZER_SCHEMA
from raphael.models import Note, SynthesisResult

class AcademicCiteSynthesizer:
    """Synthesize notes into academic paper format (APA, IEEE, Chicago, BibLaTeX)."""
    
    async def synthesize(self, notes: list[Note], instruction: str | None = None, title: str | None = None) -> SynthesisResult:
        # Parse instruction for citation style
        style = self._parse_style(instruction) or "apa"
        
        # Build markdown with citations
        markdown = self._build_academic_markdown(notes, style)
        
        return SynthesisResult(
            title=title or "Academic Synthesis",
            markdown=markdown,
            sources=[n.id for n in notes],
            engine=f"plugin:academic_cite_{style}"
        )
```

---

## 6. Structured Output Contracts (JSON Schema) — **Authoritative**

> **File:** `src/raphael/brain/contracts.py` — Single source of truth for all capability schemas.
> **Exported to:** `pdk/raphael-plugin-schema.json` for plugin developers.

```python
# src/raphael/brain/contracts.py
from pydantic import BaseModel, Field
from typing import Literal, Optional
from raphael.models import Note, Link, SearchHit

# --- Appraisal ---
class AppraisalResult(BaseModel):
    title: str = Field(max_length=90)
    summary: str = Field(max_length=400)
    tags: list[str] = Field(max_length=6, pattern=r"^[a-z0-9-]+$")
    entities: list[str] = Field(max_length=10)
    category: Literal["inbox", "projects", "references", "synthesized", "journal"]
    key_points: list[str] = Field(max_length=3, default=[])
    engine: str  # "local:qwen2.5:7b", "heuristic", "plugin:zotero_appraiser"

# --- Retrieval ---
class SearchHit(BaseModel):
    note_id: str
    title: str
    score: float = Field(ge=0, le=1)
    match_snippet: str
    source: str  # "core", "plugin:zotero_retriever"

# --- Synthesis ---
class SynthesisResult(BaseModel):
    title: str
    markdown: str
    sources: list[str]
    engine: str

# --- Separation ---
class SplitTask(BaseModel):
    title: str
    detail: str = ""
    priority: Literal["high", "medium", "low"] = "medium"
    estimate: str = ""

class SplitResult(BaseModel):
    goal: str
    tasks: list[SplitTask]
    engine: str

# --- Linking ---
class Link(BaseModel):
    source_note_id: str
    target_note_id: str
    relation_type: Literal["similar", "contradicts", "expands_on"]
    similarity_score: float = Field(ge=0, le=1)
    reasoning: str = Field(max_length=160)

# --- Worker ---
class JobResult(BaseModel):
    success: bool
    result: dict = {}
    error: Optional[str] = None

# --- TUI Panel ---
class TUIWidgetTree(BaseModel):
    """Textual widget JSON representation (opaque to core)."""
    type: str
    props: dict = {}
    children: list["TUIWidgetTree"] = []

class TUIPanelResult(BaseModel):
    widget_tree: TUIWidgetTree
    title: str
    icon: str = "📋"
    slot: Literal["left", "right", "bottom", "tab"]
    focusable: bool = True

# --- Sync ---
class SyncResult(BaseModel):
    success: bool
    synced_count: int = 0
    conflicts: list[dict] = []
    error: Optional[str] = None

# --- Export ---
class ExportResult(BaseModel):
    content_base64: str
    mime_type: str
    filename: str
```

---

## 7. Agent-to-Plugin Routing Rules

| Scenario | Routing Decision |
| :--- | :--- |
| **Note has `source: zotero://`** | Try `zotero_appraiser` first |
| **Query contains citation pattern** (`[1]`, `Doe et al.`) | Try `zotero_retriever` + `academic_cite_synthesizer` |
| **`rph synth --synthesizer academic_cite_apa`** | Force plugin synthesizer |
| **`rph export --format bibtex`** | Route to `zotero_exporter` |
| **`rph tui --layout research`** | Load `citation_graph` + `zotero_panel` plugins |
| **Background job `PLUGIN:zotero_sync`** | Delegate to `zotero_worker` |
| **Plugin unavailable/error** | Graceful fallback to core (log warning, continue) |
| **Multiple plugins for same capability** | Priority: explicit flag > project tag > manifest order > core |

---

## 8. Degradasi & Fallback Hierarchy

```
┌─────────────────────────────────────────────────────────────┐
│                    USER REQUEST                              │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│  1. EXPLICIT PLUGIN FLAG (--appraiser, --retriever, etc.)   │
│     → Route to plugin; if fail → ERROR (user asked for it)  │
└─────────────────────┬───────────────────────────────────────┘
                      │ (no explicit flag)
                      ▼
┌─────────────────────────────────────────────────────────────┐
│  2. CONTEXTUAL PLUGIN MATCH (tags, source, project, content)│
│     → Try matching plugins in priority order                │
│     → On plugin error/timeout → log warning, try next       │
└─────────────────────┬───────────────────────────────────────┘
                      │ (no plugin match or all failed)
                      ▼
┌─────────────────────────────────────────────────────────────┐
│  3. CORE LOCAL LLM (Ollama: qwen2.5:7b / llama3.1:8b)       │
│     → Structured output via Pydantic/Instructor             │
│     → On LLM error/unavailable → log warning, fallback      │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│  4. HEURISTIC FALLBACK (Deterministic, zero dependencies)   │
│     → Always works, labeled `(engine: heuristic)`           │
│     → [Warning] shown to user                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 9. Jembatan ke Dokumen Lain

1. **`ARCHITECT.md` v2.0** — Plugin Host, Sandbox Manager, Capability Tokens, JSON-RPC Protocol
2. **`DESIGN.md` v2.0** — Plugin CLI, Manifest Schema, PDK, TUI Panel API, Theme System
3. **`GOVERNANCE.md`** — Plugin Review Process, Registry Curation, Security Policy
4. **`pdk/raphael-plugin-schema.json`** — JSON Schema for manifest + capability contracts
5. **`src/raphael/brain/contracts.py`** — Authoritative Pydantic models for all contracts
6. **`docs/adr/ADR-003-agent-structured-output.md`** — ADR for structured output contracts