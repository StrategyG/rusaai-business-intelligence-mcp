"""Loader file token deployment harus menerima scope S17 sales.read/sales.write."""
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path

from rusaai_bi_mcp.serve import load_token_store


def write_tokens(scopes):
    token = "test-token"
    data = {hashlib.sha256(token.encode()).hexdigest(): {
        "tenant_id": "demo", "actor_id": "tester",
        "scopes": scopes, "expires_at": int(time.time()) + 3600}}
    fh = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump(data, fh)
    fh.close()
    return fh.name


class ServeTokenScopeTest(unittest.TestCase):
    def test_sales_scopes_accepted(self):
        store = load_token_store(write_tokens(
            ["bi.read", "research.read", "sales.read", "sales.write"]))
        self.assertIsNotNone(store)

    def test_unknown_scope_rejected(self):
        with self.assertRaises(ValueError):
            load_token_store(write_tokens(["admin.all"]))


if __name__ == "__main__":
    unittest.main()
