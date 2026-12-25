import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.data_gateway import CsvDataGateway

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class CsvDataGatewayTest(unittest.TestCase):
    def test_tenant_isolation_and_lineage(self):
        gateway = CsvDataGateway(EXAMPLES)
        result = gateway.load("contoh-transaksi.csv", authenticated_tenant_id="koperasi-01")
        self.assertEqual(result["source"]["total_rows_in_file"], 8)
        self.assertEqual(result["source"]["rows_for_tenant"], 7)
        self.assertEqual(result["source"]["other_tenant_rows_excluded"], 1)
        self.assertTrue(all(r["tenant_id"] == "koperasi-01" for r in result["rows"]))
        self.assertEqual(len(result["source"]["sha256"]), 64)
        self.assertEqual(result["source"]["freshness_last_date"], "2026-12-22")

    def test_path_traversal_rejected(self):
        gateway = CsvDataGateway(EXAMPLES)
        with self.assertRaises(PermissionError):
            gateway.load("../README.md", authenticated_tenant_id="koperasi-01")
        with self.assertRaises(PermissionError):
            gateway.load("/etc/passwd", authenticated_tenant_id="koperasi-01")

    def test_authenticated_tenant_required(self):
        gateway = CsvDataGateway(EXAMPLES)
        with self.assertRaises(PermissionError):
            gateway.load("contoh-transaksi.csv", authenticated_tenant_id="")

    def test_invalid_columns_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "bad.csv").write_text("a,b,c\n1,2,3\n")
            gateway = CsvDataGateway(tmp)
            with self.assertRaises(ValueError):
                gateway.load("bad.csv", authenticated_tenant_id="koperasi-01")


if __name__ == "__main__":
    unittest.main()
