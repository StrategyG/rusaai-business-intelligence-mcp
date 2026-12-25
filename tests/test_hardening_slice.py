"""Regresi kritik ChatGPT vertical slice (25 Des 2026)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.data_gateway import CsvDataGateway
from rusaai_bi_mcp.data_quality import assess_rows

HEADER = "tenant_id,date,amount_idr,status,unit\n"


class HardeningTest(unittest.TestCase):
    def test_symlink_outside_data_dir_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            secret = Path(outside, "secret.csv")
            secret.write_text(HEADER + "koperasi-01,2026-12-01,100,completed,keuangan\n")
            link = Path(tmp, "link.csv")
            os.symlink(secret, link)
            gateway = CsvDataGateway(tmp)
            with self.assertRaises(PermissionError):
                gateway.load("link.csv", authenticated_tenant_id="koperasi-01")

    def test_duplicate_transaction_id_fails_quality(self):
        rows = [
            {"tenant_id": "a", "date": "2026-12-01", "amount_idr": 100,
             "status": "completed", "unit": "keuangan", "transaction_id": "tx-1"},
            {"tenant_id": "a", "date": "2026-12-01", "amount_idr": 100,
             "status": "completed", "unit": "keuangan", "transaction_id": "tx-1"},
        ]
        result = assess_rows(rows)
        self.assertEqual(result["quality_status"], "fail")
        self.assertIn("duplicate_transaction_id", [i["code"] for i in result["issues"]])

    def test_gateway_accepts_transaction_id_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "tx.csv").write_text(
                "tenant_id,date,amount_idr,status,unit,transaction_id\n"
                "koperasi-01,2026-12-01,100,completed,keuangan,tx-1\n"
            )
            result = CsvDataGateway(tmp).load(
                "tx.csv", authenticated_tenant_id="koperasi-01"
            )
            self.assertEqual(result["rows"][0]["transaction_id"], "tx-1")


if __name__ == "__main__":
    unittest.main()
