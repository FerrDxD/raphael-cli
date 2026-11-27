"""Academic-cite synthesizer plugin for RAPHAEL.

Speaks JSON-RPC 2.0 over stdio. Implements two synthesizer capabilities:

* ``synthesizer.academic_cite_apa`` — APA-style citations with an
  alphabetical reference list at the end of the synthesized markdown.
* ``synthesizer.academic_cite_ieee`` — IEEE-style numbered citations with
  a numbered reference list.

For M3 (MVP), this is a stub that merges note bodies into one markdown
document and appends a reference list built from each note's metadata
(id, title, source, created_at). Real citation parsing / bibliography
generation follows in a later milestone.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import Any


def _note_ref_apa(note: dict[str, Any], index: int) -> str:
    """Build one APA-style reference entry for a note."""
    title = note.get("title") or note.get("id") or f"Note {index}"
    source = note.get("source") or "RAPHAEL vault"
    note_id = note.get("id") or f"note-{index}"
    created = note.get("created_at") or ""
    date_part = ""
    if created:
        try:
            dt = datetime.fromisoformat(str(created))
            date_part = f" ({dt.year})"
        except ValueError:
            date_part = ""
    return f"{index}. {title}{date_part}. {source} [{note_id}]."


def _note_ref_ieee(note: dict[str, Any], index: int) -> str:
    """Build one IEEE-style numbered reference entry for a note."""
    title = note.get("title") or note.get("id") or f"Note {index}"
    source = note.get("source") or "RAPHAEL vault"
    note_id = note.get("id") or f"note-{index}"
    return f"[{index}] {title}, {source} [{note_id}]."


def _synthesize(
    notes: list[dict[str, Any]],
    style: str,
    instruction: str | None,
    title: str | None,
) -> dict[str, Any]:
    """Merge note bodies into markdown with a citation reference list."""
    synth_title = title or "Academic Synthesis"
    parts: list[str] = [f"# {synth_title}\n"]

    if instruction:
        parts.append(f"_Instruction:_ {instruction}\n")

    for i, note in enumerate(notes, 1):
        note_title = note.get("title") or note.get("id") or f"Untitled {i}"
        body = note.get("body") or ""
        parts.append(f"## {note_title}\n\n{body}\n")

    parts.append("\n## References\n")
    if style == "ieee":
        for i, note in enumerate(notes, 1):
            parts.append(_note_ref_ieee(note, i) + "\n")
    else:
        for i, note in enumerate(notes, 1):
            parts.append(_note_ref_apa(note, i) + "\n")

    markdown = "\n".join(parts)
    sources = [note.get("id") or f"note-{i}" for i, note in enumerate(notes, 1)]

    return {
        "title": synth_title,
        "markdown": markdown,
        "sources": sources,
        "engine": f"plugin:academic_cite_{style}",
    }


def handle_request(line: str) -> str | None:
    try:
        req = json.loads(line)
    except json.JSONDecodeError:
        return None

    method = req.get("method", "")
    req_id = req.get("id")

    if method == "initialize":
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tokens": [],
                    "capabilities": [
                        "synthesizer.academic_cite_apa",
                        "synthesizer.academic_cite_ieee",
                    ],
                },
            }
        )

    if method == "synthesize.academic_cite_apa":
        params = req.get("params", {})
        token = params.get("_token", "")
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )
        notes = params.get("notes", [])
        instruction = params.get("instruction")
        title = params.get("title")
        result = _synthesize(notes, "apa", instruction, title)
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result})

    if method == "synthesize.academic_cite_ieee":
        params = req.get("params", {})
        token = params.get("_token", "")
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )
        notes = params.get("notes", [])
        instruction = params.get("instruction")
        title = params.get("title")
        result = _synthesize(notes, "ieee", instruction, title)
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result})

    if method == "ping":
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": {"ok": True}})

    if method == "shutdown":
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": {}})

    return json.dumps(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"method not found: {method}"},
        }
    )


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        response = handle_request(line)
        if response is not None:
            sys.stdout.write(response + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
