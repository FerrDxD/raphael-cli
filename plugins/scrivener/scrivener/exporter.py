"""Scrivener exporter plugin for RAPHAEL.

Speaks JSON-RPC 2.0 over stdio. Implements the `exporter.scrivener_exporter`
capability: exports RAPHAEL notes to Scrivener-compatible formats (.rtf,
.fountain).

For M3 (MVP), this is a stub that writes the note body to an .rtf file in the
output path. Full .fountain screenplay export follows later.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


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
                    "capabilities": ["exporter.scrivener_exporter"],
                },
            }
        )

    if method == "exporter.scrivener_exporter":
        params = req.get("params", {})
        token = params.get("_token", "")
        note = params.get("note", {})
        format_ = params.get("format", "rtf")
        output_path = params.get("output_path", "")

        # Security: require capability token
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )

        # MVP stub: write note body to .rtf file in output path
        body = note.get("body", "")
        title = note.get("title", "Untitled")

        if format_ not in ("rtf", "fountain"):
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"unsupported format: {format_}"},
                }
            )

        if output_path:
            # output_path is the target file path; create its parent directory.
            target = Path(output_path).expanduser()
            target.parent.mkdir(parents=True, exist_ok=True)
        else:
            # Default: write into the Scrivener references vault.
            out = Path.home() / ".raphael" / "vault" / "references" / "scrivener"
            out.mkdir(parents=True, exist_ok=True)
            safe_title = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in title).strip() or "Untitled"
            ext = ".rtf" if format_ == "rtf" else ".fountain"
            target = out / f"{safe_title}{ext}"

        if format_ == "rtf":
            # Minimal RTF wrapper around the note body
            content = (
                "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}}\n"
                "\\f0\\fs24\n"
                + body.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
                + "\n}"
            )
        else:
            content = f"# {title}\n\n{body}\n"

        target.write_text(content, encoding="utf-8")

        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "success": True,
                    "format": format_,
                    "output_path": str(target),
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
