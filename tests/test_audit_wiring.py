"""Audit persisten terpasang di jalur tools/call, tahan restart."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import tempfile
import unittest
from pathlib import Path

from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.persistent_store import PersistentAuditLog

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _kpi():
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "kpi_analyze",
            "arguments": {
                "tenant_id": "koperasi-01",
                "metric_id": "revenue_net_monthly",
                "period": "2026-12",
                "dataset_ref": "contoh-transaksi.csv",
            },
        },
    }


class AuditWiringTest(unittest.TestCase):
    def test_audit_tercatat_dan_tahan_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "audit.db")
            log = PersistentAuditLog(db)
            dispatcher = build_dispatcher(
                authenticated_tenant_id="koperasi-01",
                data_dir=EXAMPLES,
                audit_log=log,
                actor_id="actor-a",
            )
            resp = dispatcher.handle(_kpi())
            self.assertIn("result", resp)
            # Panggilan gagal juga tercatat
            bad = _kpi()
            bad["params"]["arguments"]["tenant_id"] = "koperasi-02"
            resp2 = dispatcher.handle(bad)
            self.assertTrue(resp2["result"]["isError"])
            self.assertEqual(log.count(), 2)
            self.assertTrue(log.verify())
            log.close()
            reopened = PersistentAuditLog(db)
            self.assertEqual(reopened.count(), 2)
            self.assertTrue(reopened.verify())
            reopened.close()

    def test_audit_gagal_fail_closed(self):
        class BrokenLog:
            def append(self, **kwargs):
                raise OSError("disk penuh")

        dispatcher = build_dispatcher(
            authenticated_tenant_id="koperasi-01",
            data_dir=EXAMPLES,
            audit_log=BrokenLog(),
            actor_id="actor-a",
        )
        # Kontrak 27 Des 2026: tetap fail-closed (hasil tool ditahan),
        # tetapi sebagai error terstruktur, bukan exception yang
        # menjatuhkan transport HTTP/stdio tanpa respons.
        result = dispatcher.handle(_kpi())["result"]
        self.assertTrue(result["isError"])
        self.assertEqual(result["structuredContent"]["code"], "audit_failed")
        self.assertNotIn("kpi", str(result["structuredContent"]))


if __name__ == "__main__":
    unittest.main()
