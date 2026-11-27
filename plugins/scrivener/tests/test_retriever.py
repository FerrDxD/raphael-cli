"""Unit tests for the Scrivener retriever plugin.

Uses in-process mock JSON-RPC (calling handle_request directly) rather than
spawning a subprocess, since the plugin speaks JSON-RPC 2.0 over stdio.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

# Ensure the scrivener package is importable regardless of how tests are run.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scrivener.retriever import handle_request  # noqa: E402


class TestRetrieverHandshake(unittest.TestCase):
    def test_initialize_returns_capabilities(self):
        req = {"jsonrpc": "2.0", "id": "1", "method": "initialize", "params": {}}
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertEqual(resp["jsonrpc"], "2.0")
        self.assertEqual(resp["id"], "1")
        caps = resp["result"]["capabilities"]
        self.assertIn("retriever.scrivener_retriever", caps)
        self.assertIn("exporter.scrivener_exporter", caps)


class TestRetrieve(unittest.TestCase):
    def test_retrieve_with_token_returns_hits(self):
        req = {
            "jsonrpc": "2.0",
            "id": "2",
            "method": "retrieve.scrivener_retriever",
            "params": {"_token": "abc-token-123", "query": "test", "limit": 5},
        }
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertEqual(resp["jsonrpc"], "2.0")
        self.assertEqual(resp["id"], "2")
        self.assertIn("result", resp)
        self.assertIsInstance(resp["result"]["hits"], list)
        for hit in resp["result"]["hits"]:
            self.assertEqual(hit["source"], "plugin:scrivener_retriever")

    def test_retrieve_missing_token_rejected(self):
        req = {
            "jsonrpc": "2.0",
            "id": "3",
            "method": "retrieve.scrivener_retriever",
            "params": {"_token": "", "query": "test"},
        }
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertIn("error", resp)
        self.assertEqual(resp["error"]["code"], -32600)

    def test_retrieve_no_token_key_rejected(self):
        req = {
            "jsonrpc": "2.0",
            "id": "4",
            "method": "retrieve.scrivener_retriever",
            "params": {"query": "test"},
        }
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertIn("error", resp)
        self.assertEqual(resp["error"]["code"], -32600)


class TestPingShutdown(unittest.TestCase):
    def test_ping(self):
        req = {"jsonrpc": "2.0", "id": "5", "method": "ping", "params": {}}
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertEqual(resp["result"], {"ok": True})

    def test_shutdown(self):
        req = {"jsonrpc": "2.0", "id": "6", "method": "shutdown", "params": {}}
        resp = json.loads(handle_request(json.dumps(req)))
        self.assertEqual(resp["result"], {})


if __name__ == "__main__":
    unittest.main()
