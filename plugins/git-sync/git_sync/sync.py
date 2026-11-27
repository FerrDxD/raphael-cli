"""Git sync plugin for RAPHAEL.

Implements the `sync.git_sync` capability: pushes/pulls notes between
a local git vault and a remote (GitHub/GitLab).

For M3 (MVP), this is a stub that runs git commands (add, commit, push,
pull, status) in the vault directory. Full bidirectional sync with
conflict resolution follows in a later milestone.

Speaks JSON-RPC 2.0 over stdio.
"""

from __future__ import annotations

import json
import subprocess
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
                    "capabilities": ["sync.git_sync"],
                },
            }
        )

    if method == "sync.git_sync":
        params = req.get("params", {})
        token = params.get("_token", "")
        vault_state = params.get("vault_state", {}) or {}
        operation = params.get("operation", "status")

        # Security: require capability token
        if not token:
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "missing capability token"},
                }
            )

        result = _run_sync(vault_state, operation)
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


def _run_sync(vault_state: dict, operation: str) -> dict:
    """Run a git sync operation in the vault directory.

    MVP stub: executes git add/commit/push/pull via subprocess.
    Returns a SyncResult-shaped dict:
        {"success": bool, "synced_count": int, "conflicts": [], "error": null|string}
    """
    vault_path = (
        vault_state.get("vault_path")
        or vault_state.get("path")
        or vault_state.get("vault")
        or "."
    )
    repo = Path(vault_path).expanduser()

    def run(args: list[str]) -> tuple[int, str, str]:
        try:
            proc = subprocess.run(
                args,
                cwd=str(repo),
                capture_output=True,
                text=True,
                timeout=100,
            )
            return proc.returncode, proc.stdout, proc.stderr
        except FileNotFoundError:
            return -1, "", "git not found"
        except subprocess.TimeoutExpired:
            return -1, "", "git command timed out"

    conflicts: list[str] = []
    synced_count = 0
    error: str | None = None
    success = False

    if operation == "status":
        code, out, err = run(["git", "status", "--porcelain"])
        if code != 0:
            error = err or "git status failed"
        else:
            changed = [line for line in out.splitlines() if line.strip()]
            synced_count = len(changed)
            success = True

    elif operation == "push":
        code, out, err = run(["git", "add", "-A"])
        if code != 0:
            error = err or "git add failed"
        else:
            code, out, err = run(
                ["git", "commit", "-m", "chore: sync notes via raphael git-sync"]
            )
            # Commit may fail if there is nothing to commit; that is not an error.
            if code != 0 and "nothing to commit" not in (out + err):
                error = err or "git commit failed"
            else:
                code, out, err = run(["git", "push"])
                if code != 0:
                    error = err or "git push failed"
                else:
                    synced_count = 1
                    success = True

    elif operation == "pull":
        code, out, err = run(["git", "pull", "--rebase"])
        if code != 0:
            combined = (out + err).lower()
            if "conflict" in combined:
                conflicts = _parse_conflicts(out + err)
                error = "merge conflicts detected"
            else:
                error = err or "git pull failed"
        else:
            synced_count = 1
            success = True

    elif operation == "resolve":
        # MVP: no-op resolver; report conflicts as unresolved.
        success = True

    else:
        error = f"unknown operation: {operation}"

    return {
        "success": success,
        "synced_count": synced_count,
        "conflicts": conflicts,
        "error": error,
    }


def _parse_conflicts(output: str) -> list[str]:
    """Naively extract conflicted file paths from git output."""
    conflicts: list[str] = []
    for line in output.splitlines():
        if "conflict" in line.lower() or "both modified" in line.lower():
            conflicts.append(line.strip())
    return conflicts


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
