"""Unit tests for the Scrivener exporter plugin.

Uses in-process mock JSON-RPC (calling handle_request directly) rather than
spawning a subprocess, since the plugin speaks JSON-RPC 2.0 over stdio.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure the scrivener package is importable regardless of how tests are run.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scrivener.exporter import handle_request  # noqa: E402


class TestExporter(unittest.TestCase):
    def test_export_to_rtf(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = os.path.join(tmpdir, "test_export.rtf")
            req = {
                "jsonrpc": "2.0",
                "id": "1",
                "method": "exporter.scrivener_exporter",
                "params": {
                    "_token": "abc-token-123",
                    "note": {"title": "Test Note", "body": "Hello Scrivener"},
                    "format": "rtf",
                    "output_path": out_path,
                },
            }
            resp = json.loads(handle_request(json.dumps(req)))
            self.assertEqual(resp["jsonrpc"], "2.0")
            self.assertEqual(resp["id"], "1")
            self.assertTrue(resp["result"]["success"])
            self.assertEqual(resp["result"]["format"], "rtf")
            self.assertTrue(Path(out_path).exists())
            content = Path(out_path).read_text(encoding="utf-8")
            self.assertIn("Hello Scrivener", content)
            self.assertIn("{\\rtf1", content)

    def test_export_missing_token_rejected(self):
        req = {
            "jsonrpc": "2.0",
            "id": "2",
            "method": "exporter.scrivener_exporter",
            "params": {
                "_token": "",
                "note": {"title": "Test", "body": "body"},
                "format": "rtf",
            },
        }
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertIn("error", resp)
        self.assertEqual(resp["error"]["code"], -32600)

    def test_unsupported_format_rejected(self):
        req = {
            "jsonrpc": "2.0",
            "id": "3",
            "method": "exporter.scrivener_exporter",
            "params": {
                "_token": "abc-token-123",
                "note": {"title": "Test", "body": "body"},
                "format": "docx",
            },
        }
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertIn("error", resp)

    def test_ping(self):
        req = {"jsonrpc": "2.0", "id": "4", "method": "ping", "params": {}}
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertEqual(resp["result"], {"ok": True})

    def test_shutdown(self):
        req = {"jsonrpc": "2.0", "id": "5", "method": "shutdown", "params": {}}
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertEqual(resp["result"], {})


if __name__ == "__main__":
    unittest.main()
