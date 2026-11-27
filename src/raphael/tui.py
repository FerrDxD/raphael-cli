"""``rph tui`` — Thought Acceleration dashboard.

Three panels (PRD §5.D):
1. Left   — projects, tags, and the note list.
2. Centre — the selected Markdown note.
3. Right  — the Raphael stream: ``[Report]`` / ``[Notice]`` in real time.

Plus plugin panel slots (M3 milestone): plugins can render widgets in
left/right/bottom/tab slots via the ``tui_panel`` capability.

Keyboard-first, Vim-flavoured (DESIGN.md §1.4): j/k or arrows to move, Enter to
open, / to filter, r to reload, q to quit.
"""

from __future__ import annotations

from rich.markdown import Markdown as RichMarkdown
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, Label, ListItem, ListView, RichLog, Static

from raphael.console import THEME
from raphael.config import load_settings
from raphael.models import Note
from raphael.plugins.host import PluginHost
from raphael.service import Raphael


# ---------------------------------------------------------------------------
# Layout presets
# ---------------------------------------------------------------------------

LAYOUTS: dict[str, dict[str, Any]] = {
    "default": {
        "slots": ["sidebar", "center", "stream"],
        "widths": {"sidebar": 32, "center": None, "stream": 42},
    },
    "writing": {
        "slots": ["sidebar", "center", "stream"],
        "widths": {"sidebar": 24, "center": None, "stream": 36},
    },
    "research": {
        "slots": ["sidebar", "center", "right-plugin", "stream"],
        "widths": {"sidebar": 28, "center": None, "right-plugin": 40, "stream": 32},
    },
    "kanban": {
        "slots": ["sidebar", "center-bottom", "stream"],
        "widths": {"sidebar": 30, "center-bottom": None, "stream": 40},
    },
}

from typing import Any  # noqa: E402


class RaphaelTUI(App):
    """Full-screen terminal dashboard with plugin panel slots."""

    CSS = """
    Screen { background: $surface; }
    #body { height: 1fr; }
    #sidebar { width: 32; border-right: solid $primary-darken-2; }
    #center { width: 1fr; border-right: solid $primary-darken-2; }
    #stream { width: 42; }
    .panel-title {
        text-style: bold;
        color: $accent;
        padding: 0 1;
        background: $panel;
    }
    #notes { height: 1fr; background: $surface; }
    #filter { dock: bottom; display: none; }
    #filter.visible { display: block; }
    #note-view { padding: 0 1; height: 1fr; overflow-y: auto; }
    #meta { color: $text-muted; padding: 0 1; height: auto; }
    #stream-log { height: 1fr; padding: 0 1; }
    ListItem { padding: 0 1; }
    /* Plugin panel slots */
    #plugin-panels { height: 1fr; }
    .plugin-slot { border-left: solid $primary-darken-2; }
    .plugin-title {
        text-style: bold;
        color: $accent;
        padding: 0 1;
        background: $panel;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("j", "cursor_down", "Down"),
        ("k", "cursor_up", "Up"),
        ("enter", "open_note", "Open"),
        ("slash", "search", "Filter"),
        ("r", "reload", "Reload"),
        ("g", "focus_stream", "Stream"),
        ("1", "focus_sidebar", "Sidebar"),
        ("2", "focus_center", "Center"),
        ("3", "focus_stream", "Stream"),
    ]

    def __init__(self, layout: str = "default") -> None:
        super().__init__()
        self.service: Raphael | None = None
        self._notes: list[Note] = []
        self._current: Note | None = None
        self.layout_name = layout
        self.layout = LAYOUTS.get(layout, LAYOUTS["default"])
        self.plugin_host: PluginHost | None = None
        self._plugin_panels: dict[str, Any] = {}  # slot -> widget tree

    # ------------------------------------------------------------------
    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="body"):
            with Vertical(id="sidebar"):
                yield Static("Notes", classes="panel-title")
                yield ListView(id="notes")
                yield Input(placeholder="filter...", id="filter")
            with Vertical(id="center"):
                yield Static("Note", classes="panel-title")
                yield Static(id="meta")
                yield Static(id="note-view")
            with Vertical(id="stream"):
                yield Static("Raphael Stream", classes="panel-title")
                yield RichLog(id="stream-log", wrap=True, markup=True, highlight=False)
            # Plugin panel container (hidden by default, populated by plugins)
            with Vertical(id="plugin-panels"):
                yield Static(id="plugin-container")
        yield Footer()

    # ------------------------------------------------------------------
    def on_mount(self) -> None:
        try:
            self.service = Raphael(load_settings())
        except Exception as exc:  # noqa: BLE001
            self.exit(message=f"cannot open vault: {exc}")
            return

        # Initialize plugin host for TUI panels
        try:
            self.plugin_host = PluginHost(
                vault_path=self.service.settings.vault_dir,
                db_path=self.service.settings.db_path,
            )
            manifests = self.plugin_host.discover_plugins()
            # Enable tui_panel plugins
            for m in manifests:
                for cap_type, cap_name in m.capabilities.items():
                    if cap_type == "tui_panel":
                        self.plugin_host.enable(m)
                        self._stream(
                            f"[notice]Panel plugin dimuat[/] {m.name} → {cap_name}"
                        )
        except Exception as exc:  # noqa: BLE001
            self._stream(f"[warning]Plugin host gagal:[/] {exc}")

        self._stream("[report]RAPHAEL[/] siap. j/k navigasi · enter buka · / filter · r reload")
        self.action_reload()
        notes = self.query_one("#notes", ListView)
        notes.focus()

    def on_unmount(self) -> None:
        if self.service is not None:
            self.service.close()
        if self.plugin_host is not None:
            self.plugin_host.shutdown_all()

    # ------------------------------------------------------------------
    # data
    # ------------------------------------------------------------------
    def action_reload(self) -> None:
        if self.service is None:
            return
        try:
            self._notes = self.service.recent_notes(limit=100)
        except Exception as exc:  # noqa: BLE001
            self._stream(f"[error]gagal memuat catatan:[/] {exc}")
            return
        self._render_list(self._notes)
        self._stream(
            f"[report]Vault[/] {len(self._notes)} catatan · "
            f"{self.service.db.count_notes()} terindeks"
        )
        if self._notes:
            self.query_one("#notes", ListView).index = 0
            self._show_note(self._notes[0])

        # Render plugin panels
        self._render_plugin_panels()

    def _render_list(self, notes: list[Note]) -> None:
        view = self.query_one("#notes", ListView)
        view.clear()
        for note in notes:
            label = Text()
            label.append(note.id, style="cyan")
            label.append("  ")
            label.append(note.title or "(untitled)", style="bold")
            view.append(ListItem(Label(label)))

    def _filter(self, query: str) -> None:
        if self.service is None:
            return
        query = query.strip()
        if not query:
            self._render_list(self._notes)
            return
        try:
            hits = self.service.search(query, limit=40)
        except Exception as exc:  # noqa: BLE001
            self._stream(f"[error]pencarian gagal:[/] {exc}")
            return
        notes = [n for n in (self.service.db.get_note(h.note_id) for h in hits) if n is not None]
        self._render_list(notes)
        self._stream(f"[report]Filter[/] '{query}' → {len(notes)} hasil")

    # ------------------------------------------------------------------
    # note rendering
    # ------------------------------------------------------------------
    def _show_note(self, note: Note) -> None:
        if self.service is None:
            return
        self._current = note
        meta = self.query_one("#meta", Static)
        stamp = note.updated_at.strftime("%d %b %Y %H:%M") if note.updated_at else "-"
        tags = " ".join(f"#{tag}" for tag in note.tags)
        meta.update(Text.from_markup(f"[cyan]{note.id}[/]  [dim]{stamp}[/]  [magenta]{tags}[/]"))

        body = self.query_one("#note-view", Static)
        body.update(RichMarkdown(note.body or "_(kosong)_"))

        self._stream(f"[report]Buka[/] {note.id} — {note.title}")
        links = self.service.links_for(note.id, limit=3)
        for link in links:
            other_id = (
                link.target_note_id if link.source_note_id == note.id else link.source_note_id
            )
            other = self.service.db.get_note(other_id)
            if other is None:
                continue
            self._stream(
                f"[notice]Terkait[/] {other.title} "
                f"[dim]{link.similarity_score:.0%} · {link.relation_type}[/]"
            )
        if note.appraisal_status == "pending":
            self._stream("[warning]Menunggu appraisal[/] jalankan `rph daemon start`.")

        # Notify plugin panels of note change
        self._notify_plugin_panels(note)

    def _stream(self, markup: str) -> None:
        try:
            self.query_one("#stream-log", RichLog).write(Text.from_markup(markup))
        except Exception:  # noqa: BLE001 - stream must never break the UI
            pass

    # ------------------------------------------------------------------
    # Plugin panel support (M3-06)
    # ------------------------------------------------------------------
    def _render_plugin_panels(self) -> None:
        """Render all enabled tui_panel plugins into their slots."""
        if self.plugin_host is None:
            return
        container = self.query_one("#plugin-container", Static)
        container.update("")

        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type != "tui_panel":
                    continue
                try:
                    token = proc.issue_token(
                        capability="tui_panel",
                        capability_name=cap_name,
                        permissions=proc.manifest.permissions,
                        resources=proc.manifest.resources,
                        vault_path=str(self.service.settings.vault_dir),
                        db_path=str(self.service.settings.db_path),
                    )
                    signed = proc.token_manager.sign(token)
                    import json

                    req = {
                        "jsonrpc": "2.0",
                        "id": f"tui-{cap_name}",
                        "method": f"tui_panel.{cap_name}",
                        "params": {
                            "context": {
                                "current_note": (
                                    self._current.model_dump() if self._current else None
                                ),
                                "vault_path": str(self.service.settings.vault_dir),
                                "locale": "id_ID",
                                "theme": "default",
                                "visible_notes": [
                                    n.model_dump() for n in self._notes[:20]
                                ],
                            },
                            "_token": signed,
                        },
                    }
                    proc.proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
                    proc.proc.stdin.flush()
                    # Read response (simplified blocking read)
                    import time

                    deadline = time.monotonic() + 5.0
                    while time.monotonic() < deadline:
                        line = proc.proc.stdout.readline()
                        if not line:
                            time.sleep(0.05)
                            continue
                        resp = json.loads(line.decode("utf-8").strip())
                        if resp.get("id") == f"tui-{cap_name}":
                            if resp.get("error") is None:
                                self._display_plugin_panel(
                                    cap_name, resp["result"], proc
                                )
                            else:
                                self._stream(
                                    f"[error]Panel {cap_name}: {resp['error']}[/]"
                                )
                            break
                except Exception as exc:  # noqa: BLE001
                    self._stream(f"[warning]Panel {cap_name} gagal:[/] {exc}")

    def _display_plugin_panel(
        self, cap_name: str, result: dict, proc: Any
    ) -> None:
        """Display a plugin panel widget in the TUI."""
        from raphael.brain.contracts import TUIPanelResult

        panel = TUIPanelResult(**result)
        slot = panel.slot

        # Create a simple text representation of the panel
        container = self.query_one("#plugin-container", Static)
        current = ""
        new_content = f"{current}\n\n[panel-title]{panel.title} {panel.icon}[/]\n[dim]Slot: {slot}[/]\n[dim]Engine: plugin:{cap_name}[/]\n"
        container.update(new_content)

        self._stream(
            f"[notice]Panel ditampilkan[/] {panel.title} ({slot})"
        )

    def _notify_plugin_panels(self, note: Note) -> None:
        """Notify all tui_panel plugins of note change."""
        if self.plugin_host is None:
            return
        for name in self.plugin_host.list_plugins():
            proc = self.plugin_host.get(name)
            if proc is None:
                continue
            for cap_type, cap_name in proc.manifest.capabilities.items():
                if cap_type == "tui_panel":
                    # Plugin can react via its own JSON-RPC channel
                    pass

    # ------------------------------------------------------------------
    # events
    # ------------------------------------------------------------------
    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.item is None:
            return
        view = self.query_one("#notes", ListView)
        index = view.index if view.index is not None else None
        visible = self._visible_notes()
        if index is not None and 0 <= index < len(visible):
            self._show_note(visible[index])

    def _visible_notes(self) -> list[Note]:
        view = self.query_one("#notes", ListView)
        notes: list[Note] = []
        for item in view.children:
            label = item.query_one(Label)
            text = getattr(label, "renderable", None)
            if text is None:
                text = str(label)
            raw = text.plain if isinstance(text, Text) else str(text)
            note_id = raw.split("  ")[0].strip()
            note = next((n for n in self._notes if n.id == note_id), None)
            if note is not None:
                notes.append(note)
        return notes

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        self.action_open_note()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "filter":
            self._filter(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "filter":
            event.input.remove_class("visible")
            self.query_one("#notes", ListView).focus()

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def action_cursor_down(self) -> None:
        view = self.query_one("#notes", ListView)
        if view.index is None:
            view.index = 0
        elif view.index < len(view.children) - 1:
            view.index += 1

    def action_cursor_up(self) -> None:
        view = self.query_one("#notes", ListView)
        if view.index is None:
            view.index = 0
        elif view.index > 0:
            view.index -= 1

    def action_open_note(self) -> None:
        if self._current is None:
            return
        self._show_note(self._current)

    def action_search(self) -> None:
        box = self.query_one("#filter", Input)
        box.add_class("visible")
        box.focus()

    def action_focus_stream(self) -> None:
        self.query_one("#stream-log", RichLog).focus()

    def action_focus_sidebar(self) -> None:
        self.query_one("#notes", ListView).focus()

    def action_focus_center(self) -> None:
        self.query_one("#note-view", Static).focus()


def run_tui(layout: str = "default") -> None:
    """Entry point used by ``rph tui``.

    Args:
        layout: Layout preset name (default, writing, research, kanban).
    """
    app = RaphaelTUI(layout=layout)
    app.run()