"""Export plugins for RAPHAEL.

Implements the `exporter.export_bibtex` capability: converts a RAPHAEL note
into BibTeX, LaTeX or HTML format based on the `format` parameter.

For M3 (MVP), this is a stub that performs deterministic text conversion.
Full citation-export integration (Zotero/BibLaTeX cross-refs) follows later.

Speaks JSON-RPC 2.0 over stdio.
"""

from __future__ import annotations

import base64
import html as html_mod
import json
import sys
from datetime import datetime, timezone


def _bibtex(note: dict) -> str:
    """Convert a note dict to a BibTeX @misc entry."""
    note_id = note.get("id", "unknown")
    title = note.get("title", "Untitled")
    body = note.get("body", "")
    tags = ", ".join(note.get("tags", [])) or ""
    created = note.get("created_at", datetime.now(timezone.utc).isoformat())

    def esc(s: str) -> str:
        return s.replace("{", "\\{").replace("}", "\\}")

    lines = [
        f"@misc{{raphael_{note_id},",
        f"  title = {{{esc(title)}}},",
        f"  abstract = {{{esc(body)}}},",
        f"  keywords = {{{esc(tags)}}},",
        f"  date = {{{esc(created)}}},",
        f"  note = {{Exported from RAPHAEL (id: {note_id})}},",
        "}",
    ]
    return "\n".join(lines) + "\n"


def _latex(note: dict) -> str:
    """Convert a note dict to a LaTeX article document."""
    title = note.get("title", "Untitled")
    body = note.get("body", "")
    tags = ", ".join(note.get("tags", [])) or ""

    def esc(s: str) -> str:
        # Backslash must be escaped FIRST so the backslashes introduced by
        # later replacements are not themselves re-escaped.
        for ch, rep in (
            ("\\", "\\textbackslash{}"),
            ("&", "\\&"),
            ("%", "\\%"),
            ("$", "\\$"),
            ("#", "\\#"),
            ("_", "\\_"),
            ("{", "\\{"),
            ("}", "\\}"),
            ("~", "\\textasciitilde{}"),
            ("^", "\\textasciicircum{}"),
        ):
            s = s.replace(ch, rep)
        return s

    today = datetime.now(timezone.utc).date().isoformat()
    lines = [
        "\\documentclass{article}",
        "\\usepackage[utf8]{inputenc}",
        "\\usepackage{hyperref}",
        f"\\title{{{esc(title)}}}",
        f"\\date{{{today}}}",
        "\\begin{document}",
        "\\maketitle",
        "\\section*{Catatan}",
        f"{esc(body)}",
        "\\section*{Tags}",
        f"{esc(tags)}",
        "\\end{document}",
    ]
    return "\n".join(lines) + "\n"


def _html(note: dict) -> str:
    """Convert a note dict to an HTML document."""
    title = note.get("title", "Untitled")
    body = note.get("body", "")
    tags = ", ".join(note.get("tags", [])) or ""
    note_id = note.get("id", "unknown")
    created = note.get("created_at", datetime.now(timezone.utc).isoformat())

    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"id\">\n"
        "<head>\n"
        '    <meta charset="utf-8">\n'
        f'    <title>{html_mod.escape(title)}</title>\n'
        "</head>\n"
        "<body>\n"
        f'    <article data-note-id="{html_mod.escape(str(note_id))}">\n'
        f"        <h1>{html_mod.escape(title)}</h1>\n"
        f'        <time datetime="{html_mod.escape(created)}">{html_mod.escape(created)}</time>\n'
        f'        <div class="tags">{html_mod.escape(tags)}</div>\n'
        f'        <div class="body">{html_mod.escape(body)}</div>\n'
        "    </article>\n"
        "</body>\n"
        "</html>\n"
    )


FORMATS: dict[str, tuple] = {
    "bibtex": (_bibtex, "application/x-bibtex", "note.bib"),
    "latex": (_latex, "application/x-latex", "note.tex"),
    "html": (_html, "text/html", "note.html"),
}


def _export_note(note: dict, fmt: str) -> dict:
    """Convert a note to the requested format and return an ExportResult dict."""
    if fmt not in FORMATS:
        raise ValueError(f"unsupported format: {fmt}")
    converter, mime, filename = FORMATS[fmt]
    content = converter(note)
    return {
        "content_base64": base64.b64encode(content.encode("utf-8")).decode("ascii"),
        "mime_type": mime,
        "filename": filename,
    }


def handle_request(line: str) -> str | None:
    """Handle a single JSON-RPC 2.0 request line, return a response line or None."""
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
                    "capabilities": ["exporter.export_bibtex"],
                },
            }
        )

    if method == "exporter.export_bibtex":
        params = req.get("params", {})
        token = params.get("_token", "")
        note = params.get("note", {})
        fmt = params.get("format", "bibtex")

        # Security: require capability token
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )

        try:
            result = _export_note(note, fmt)
        except ValueError as exc:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": str(exc)},
                }
            )

        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": result,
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
