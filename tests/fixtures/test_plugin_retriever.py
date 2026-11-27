"""Minimal test plugin: JSON-RPC 2.0 over stdio.

Implements a `retriever.test_plugin_retriever` capability that returns
hardcoded hits. Used by integration tests to verify the plugin boundary
end-to-end without needing Ollama or external services.

Usage:
    python tests/fixtures/test_plugin_retriever.py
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
                    "capabilities": ["retriever.test_plugin_retriever"],
                },
            }
        )

    if method == "retrieve.test_plugin_retriever":
        params = req.get("params", {})
        query = params.get("query", "")
        token = params.get("_token", "")
        # Verify token present (security boundary check)
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "hits": [
                        {
                            "note_id": "plugin-note-1",
                            "title": f"Plugin hit for: {query[:30]}",
                            "score": 0.95,
                            "match_snippet": "plugin-generated snippet",
                            "source": "plugin:test_plugin_retriever",
                        }
                    ]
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
