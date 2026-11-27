"""Obsidian sync plugin for RAPHAEL.

Implements the `sync.obsidian_sync` capability: pushes/pulls notes between
a local Obsidian vault and RAPHAEL vault.

For M2 (MVP), this is a stub. Full bidirectional sync with conflict
resolution follows in M3.
"""

from __future__ import annotations

import json
import sys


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
                    "capabilities": ["sync.obsidian_sync"],
                },
            }
        )

    if method.startswith("sync."):
        params = req.get("params", {})
        direction = params.get("direction", "pull")  # pull or push
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "success": True,
                    "synced_count": 0,
                    "direction": direction,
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
