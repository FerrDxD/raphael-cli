"""Obsidian retriever plugin for RAPHAEL.

Speaks JSON-RPC 2.0 over stdio. Implements the `retriever.obsidian_retriever`
capability: searches an Obsidian vault (Markdown files) and returns hits.

For M2 (MVP), this is a stub that scans local Markdown files. The full
Obsidian integration (dataview, wikilinks, graph) follows in M3.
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
                        "retriever.obsidian_retriever",
                        "sync.obsidian_sync",
                    ],
                },
            }
        )

    if method.startswith("retrieve."):
        params = req.get("params", {})
        query = params.get("query", "")
        token = params.get("_token", "")
        limit = params.get("limit", 10)

        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )

        # MVP stub: scan local Markdown files in vault paths
        vault_paths = [
            Path.home() / "Documents" / "Obsidian",
            Path.home() / "Obsidian",
        ]
        hits = []
        for vault in vault_paths:
            if not vault.exists():
                continue
            for md_file in vault.rglob("*.md"):
                if len(hits) >= limit:
                    break
                try:
                    content = md_file.read_text(encoding="utf-8")
                except Exception:
                    continue
                if query.lower() in content.lower():
                    hits.append(
                        {
                            "note_id": f"obsidian:{md_file.stem}",
                            "title": md_file.stem,
                            "score": 0.85,
                            "match_snippet": content[:200].replace("\n", " "),
                            "source": "plugin:obsidian_retriever",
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

    if method.startswith("sync."):
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "success": True,
                    "synced_count": 0,
                    "message": "Obsidian sync stub - full sync in M3",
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
