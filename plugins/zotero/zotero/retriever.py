"""Zotero retriever plugin for RAPHAEL.

Speaks JSON-RPC 2.0 over stdio. Implements the `retriever.zotero_retriever`
capability: searches a local Zotero library and returns hits as SearchHits.

For M1 (MVP), this is a stub that returns hardcoded example hits. The real
Zotero local API (http://127.0.0.1:23119) integration follows in M2/M3.
"""

from __future__ import annotations

import json
import sys
import uuid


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
                    "capabilities": ["retriever.zotero_retriever"],
                },
            }
        )

    if method == "retrieve.zotero_retriever":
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

        # MVP stub: return example academic hits
        hits = [
            {
                "note_id": f"zotero:stub-{i}",
                "title": f"Studi tentang {query[:40]} (contoh {i})",
                "score": 0.9 - (i * 0.05),
                "match_snippet": f"Contoh abstrak terkait '{query}' dari Zotero library.",
                "source": "plugin:zotero_retriever",
            }
            for i in range(min(limit, 3))
        ]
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
