"""Plugin capability contracts (AGENTS.md v2.0 §6).

Single source of truth for all plugin <-> core data contracts. Core models
(Note, Link, AppraisalResult, etc.) are imported from models.py; this module
adds plugin-specific wrappers and JSON Schema helpers used by the Plugin Host,
PDK, and contract tests.

Every plugin capability request/response is validated against these Pydantic
models before crossing the JSON-RPC boundary.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator
from typing import Annotated
from pydantic import StringConstraints

from raphael.models import (
    AppraisalResult,
    Category,
    Link,
    Note,
    SearchHit,
    SplitResult,
    SynthesisResult,
)

# ---------------------------------------------------------------------------
# Plugin manifest & capability metadata
# ---------------------------------------------------------------------------


class PluginManifest(BaseModel):
    """Parsed raphael-plugin.toml (matches pdk/raphael-plugin-schema.json)."""

    name: str = Field(pattern=r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", max_length=64)
    version: str
    description: str = ""
    author: str = ""
    license: str = ""
    repository: str | None = None
    raphael_version: str  # SemVer constraint, e.g. ">=0.4.0,<1.0.0"
    protocol_version: str  # e.g. "1.0.0"
    min_sandbox_version: str | None = None
    capabilities: dict[str, str]  # capability_type -> capability_name
    permissions: dict[str, list[str]] = Field(default_factory=dict)
    resources: dict[str, Any] = Field(default_factory=dict)
    entry_points: dict[str, str | list[str]] = Field(default_factory=dict)
    i18n: dict[str, str] = Field(default_factory=dict)
    plugin_ui: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _unwrap_plugin_section(cls, data: Any) -> Any:
        """Unwrap [plugin] TOML section into flat fields.

        raphael-plugin.toml uses:
            [plugin]
            name = "zotero"
            version = "1.0.0"
            ...
        which tomllib parses as {"plugin": {"name": "zotero", ...}}.
        This validator flattens it so Pydantic sees top-level fields.
        """
        if isinstance(data, dict) and "plugin" in data:
            plugin_data = data.pop("plugin")
            if isinstance(plugin_data, dict):
                data.update(plugin_data)
        return data


class CapabilityDeclaration(BaseModel):
    """One capability offered by a plugin, with its unique name."""

    type: Literal[
        "appraiser",
        "retriever",
        "synthesizer",
        "separator",
        "worker",
        "tui_panel",
        "sync",
        "exporter",
    ]
    name: str  # e.g. "zotero_appraiser"


# ---------------------------------------------------------------------------
# Capability token (JWT RS256 security boundary)
# ---------------------------------------------------------------------------


class CapabilityToken(BaseModel):
    """Signed token issued by core to a plugin for one capability.

    Plugin must present this token on every JSON-RPC call. Core verifies:
    RS256 signature, expiry, capability match, and nonce (replay protection).
    """

    plugin_name: str
    capability: str  # "appraiser", "retriever", etc.
    capability_name: str  # "zotero_appraiser"
    permissions: dict[str, list[str]] = Field(default_factory=dict)
    resources: dict[str, Any] = Field(default_factory=dict)
    vault_path: str
    db_path: str
    iat: int  # issued at (unix seconds)
    exp: int  # expires (1 hour TTL)
    nonce: str  # replay protection


# ---------------------------------------------------------------------------
# JSON-RPC envelope
# ---------------------------------------------------------------------------


class JSONRPCRequest(BaseModel):
    jsonrpc: Literal["2.0"] = "2.0"
    id: int | str
    method: str
    params: dict[str, Any] = Field(default_factory=dict)


class JSONRPCResponse(BaseModel):
    jsonrpc: Literal["2.0"] = "2.0"
    id: int | str
    result: Any | None = None
    error: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# Plugin capability request/response contracts
# ---------------------------------------------------------------------------


class AppraiseRequest(BaseModel):
    note: Note
    hint: str | None = None


class AppraiseResponse(BaseModel):
    title: str = Field(max_length=90)
    summary: str = Field(max_length=400)
    tags: list[Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$")]] = Field(
        max_length=6, default_factory=list
    )
    entities: list[Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$")]] = Field(
        max_length=10, default_factory=list
    )
    category: Category
    key_points: list[str] = Field(max_length=3, default=[])
    engine: str  # "plugin:zotero_appraiser"


class RetrieveRequest(BaseModel):
    query: str
    context: dict[str, Any] | None = None
    limit: int = Field(default=10, ge=1, le=50)


class PluginSearchHit(BaseModel):
    note_id: str
    title: str
    score: float = Field(ge=0, le=1)
    match_snippet: str
    source: str  # "core", "plugin:zotero_retriever"


class RetrieveResponse(BaseModel):
    hits: list[PluginSearchHit]


class SynthesizeRequest(BaseModel):
    notes: list[Note]
    instruction: str | None = None
    title: str | None = None


class SynthesizeResponse(BaseModel):
    title: str
    markdown: str
    sources: list[str]
    engine: str


class SplitRequest(BaseModel):
    text: str
    goal: str | None = None


class SplitTaskOut(BaseModel):
    title: str
    detail: str = ""
    priority: Literal["high", "medium", "low"] = "medium"
    estimate: str = ""


class SplitResponse(BaseModel):
    goal: str
    tasks: list[SplitTaskOut]
    engine: str


class WorkerJob(BaseModel):
    job_id: int
    job_type: Literal["APPRAISE", "EMBED", "FIND_LINKS", "SYNTHESIZE", "CUSTOM"]
    payload: dict[str, Any] = Field(default_factory=dict)


class WorkerExecuteRequest(BaseModel):
    job: WorkerJob


class WorkerExecuteResponse(BaseModel):
    success: bool
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


# ---------------------------------------------------------------------------
# TUI Panel contract
# ---------------------------------------------------------------------------


class TUIWidgetTree(BaseModel):
    """Opaque Textual widget JSON tree produced by a TUI panel plugin."""

    type: str
    props: dict[str, Any] = Field(default_factory=dict)
    children: list["TUIWidgetTree"] = Field(default_factory=list)


TUIWidgetTree.model_rebuild()


class TUIPanelContext(BaseModel):
    """Context passed to a TUI panel plugin on render."""

    current_note: Note | None = None
    vault_path: str
    locale: str
    theme: str
    visible_notes: list[Note] = Field(default_factory=list)


class TUIPanelResult(BaseModel):
    widget_tree: TUIWidgetTree
    title: str
    icon: str = "📋"
    slot: Literal["left", "right", "bottom", "tab"]
    focusable: bool = True


# ---------------------------------------------------------------------------
# Sync contract
# ---------------------------------------------------------------------------


class SyncVaultState(BaseModel):
    notes: list[Note]
    links: list[Link]
    rules: list[dict[str, Any]] = Field(default_factory=list)


class SyncResult(BaseModel):
    success: bool
    synced_count: int = 0
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


# ---------------------------------------------------------------------------
# Export contract
# ---------------------------------------------------------------------------


class ExportResult(BaseModel):
    content_base64: str
    mime_type: str
    filename: str


# ---------------------------------------------------------------------------
# Plugin call audit log entry (stored in plugin_calls table)
# ---------------------------------------------------------------------------


class PluginCallRecord(BaseModel):
    plugin_name: str
    capability: str
    method: str
    request_hash: str  # SHA-256 of request payload (PII-safe)
    response_hash: str | None = None
    duration_ms: int
    status: Literal["success", "error", "timeout", "sandbox_violation"]
    error_message: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# JSON Schema helpers (exported to pdk/raphael-plugin-schema.json)
# ---------------------------------------------------------------------------


CAPABILITY_SCHEMAS: dict[str, type[BaseModel]] = {
    "appraiser": AppraiseResponse,
    "retriever": RetrieveResponse,
    "synthesizer": SynthesizeResponse,
    "separator": SplitResponse,
    "worker": WorkerExecuteResponse,
    "tui_panel": TUIPanelResult,
    "sync": SyncResult,
    "exporter": ExportResult,
}


def capability_schema(capability_type: str) -> dict[str, Any]:
    """Return the JSON Schema for a capability's response model."""
    model = CAPABILITY_SCHEMAS.get(capability_type)
    if model is None:
        raise ValueError(f"unknown capability type: {capability_type}")
    return model.model_json_schema()


__all__ = [
    "PluginManifest",
    "CapabilityDeclaration",
    "CapabilityToken",
    "JSONRPCRequest",
    "JSONRPCResponse",
    "AppraiseRequest",
    "AppraiseResponse",
    "RetrieveRequest",
    "PluginSearchHit",
    "RetrieveResponse",
    "SynthesizeRequest",
    "SynthesizeResponse",
    "SplitRequest",
    "SplitTaskOut",
    "SplitResponse",
    "WorkerJob",
    "WorkerExecuteRequest",
    "WorkerExecuteResponse",
    "TUIWidgetTree",
    "TUIPanelContext",
    "TUIPanelResult",
    "SyncVaultState",
    "SyncResult",
    "ExportResult",
    "PluginCallRecord",
    "CAPABILITY_SCHEMAS",
    "capability_schema",
]