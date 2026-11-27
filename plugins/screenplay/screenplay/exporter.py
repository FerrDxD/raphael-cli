"""Screenplay exporter plugin for RAPHAEL.

Speaks JSON-RPC 2.0 over stdio. Implements the `exporter.screenplay_fountain`
capability: exports a RAPHAEL note to Fountain-format screenplay text.

MVP stub: converts note body to Fountain format (title page, scene headings,
dialogue, action). Full screenplay parsing (dual dialogue, transitions,
boneyard) follows in M3/M4.
"""

from __future__ import annotations

import base64
import json
import sys


def _is_character(line: str) -> bool:
    """Heuristic: an ALL-CAPS short line is a character cue."""
    if not line or len(line) > 40:
        return False
    return line == line.upper() and any(c.isalpha() for c in line)


def _to_fountain(note: dict, fmt: str) -> str:
    """Convert a note dict to Fountain-format screenplay text."""
    title = note.get("title", "Untitled Screenplay")
    body = note.get("body", "")
    lines = body.splitlines() if body else [""]

    fountain_lines: list[str] = []
    # Title page (Fountain: title block before the first scene heading)
    fountain_lines.append(title)
    fountain_lines.append("")
    fountain_lines.append("Written by RAPHAEL")
    fountain_lines.append("")

    prev_was_character = False
    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()
        upper = stripped.upper()

        if not stripped:
            fountain_lines.append("")
            prev_was_character = False
            continue

        # Scene heading: INT./EXT. ... - DAY/NIGHT (or SCENE: prefix)
        if upper.startswith(("INT.", "EXT.")) or stripped.startswith("SCENE:"):
            fountain_lines.append("")
            fountain_lines.append(stripped)
            prev_was_character = False
            continue

        # Character cue: ALL-CAPS short line
        if _is_character(stripped):
            fountain_lines.append("")
            fountain_lines.append(stripped)
            prev_was_character = True
            continue

        # Parenthetical: wrapped in parentheses
        if stripped.startswith("(") and stripped.endswith(")"):
            fountain_lines.append("  " + stripped)
            prev_was_character = False
            continue

        # Dialogue: line immediately following a character cue
        if prev_was_character:
            fountain_lines.append(stripped)
            prev_was_character = False
            continue

        # Action: everything else
        fountain_lines.append(stripped)

    return "\n".join(fountain_lines)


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
                    "capabilities": ["exporter.screenplay_fountain"],
                },
            }
        )

    if method == "exporter.screenplay_fountain":
        params = req.get("params", {})
        token = params.get("_token", "")
        note = params.get("note", {})
        fmt = params.get("format", "fountain")

        # Security: require capability token
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )

        if fmt != "fountain":
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"unsupported format: {fmt}"},
                }
            )

        fountain_text = _to_fountain(note, fmt)
        content_base64 = base64.b64encode(fountain_text.encode("utf-8")).decode("ascii")
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content_base64": content_base64,
                    "mime_type": "text/x-fountain",
                    "filename": "screenplay.fountain",
                },
            }
        )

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
