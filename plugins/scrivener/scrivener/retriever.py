"""Scrivener retriever plugin for RAPHAEL.

Speaks JSON-RPC 2.0 over stdio. Implements the `retriever.scrivener_retriever`
capability: searches Scrivener project files (.scriv project folders) and
returns hits as SearchHits.

For M3 (MVP), this is a stub that scans .rtf/.txt files in Scrivener
project paths. Full Scrivener binder integration follows later.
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
                    "capabilities": [
                        "retriever.scrivener_retriever",
                        "exporter.scrivener_exporter",
                    ],
                },
            }
        )

    if method == "retrieve.scrivener_retriever":
        params = req.get("params", {})
        token = params.get("_token", "")
        query = params.get("query", "")
        limit = params.get("limit", 10)

        # Security: require capability token
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )

        # MVP stub: scan .rtf/.txt files in Scrivener project paths
        scrivener_paths = [
            Path.home() / "Documents" / "Scrivener",
            Path.home() / "Scrivener",
        ]
        hits = []
        for project in scrivener_paths:
            if not project.exists():
                continue
            for ext in ("*.rtf", "*.txt"):
                for file in project.rglob(ext):
                    if len(hits) >= limit:
                        break
                    try:
                        content = file.read_text(encoding="utf-8", errors="ignore")
                    except Exception:
                        continue
                    if query.lower() in content.lower():
                        hits.append(
                            {
                                "note_id": f"scrivener:{file.stem}",
                                "title": file.stem,
                                "score": 0.88,
                                "match_snippet": content[:200].replace("\n", " "),
                                "source": "plugin:scrivener_retriever",
                            }
                        )
            if len(hits) >= limit:
                break

        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"hits": hits},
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
