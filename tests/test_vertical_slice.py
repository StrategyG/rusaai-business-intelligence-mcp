"""End-to-end vertical slice: CSV contoh -> gateway -> quality -> KPI.

Hitungan tangan Desember 2026 koperasi-01:
completed 1.500.000 + 2.000.000 + 750.000 = 4.250.000
refunded 250.000 -> net 4.000.000. cancelled/pending dikecualikan.
Baris koperasi-02 (9.999.999) tidak boleh ikut.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.app import build_dispatcher

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def call(dispatcher, arguments):
    return dispatcher.handle(
        {"id": 1, "method": "tools/call", "params": {"name": "kpi_analyze", "arguments": arguments}}
    )


class VerticalSliceTest(unittest.TestCase):
    def setUp(self):
        self.dispatcher = build_dispatcher(
            authenticated_tenant_id="koperasi-01", data_dir=EXAMPLES
        )
        self.args = {
            "metric_id": "revenue_net_monthly",
            "period": "2026-12",
            "dataset_ref": "contoh-transaksi.csv",
            "target_idr": 5000000,
        }

    def test_kpi_end_to_end_hand_computed(self):
        resp = call(self.dispatcher, self.args)
        output = resp["result"]["structuredContent"]
        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["kpi"]["value_idr"], 4000000)
        self.assertEqual(output["kpi"]["variance_idr"], -1000000)
        self.assertEqual(output["kpi"]["variance_pct"], -0.2)
        self.assertNotIn("other_tenant_rows_excluded", output["source"])
        self.assertNotIn("total_rows_in_file", output["source"])
        self.assertEqual(output["source"]["hash_scope"], "tenant_rows")
        self.assertEqual(output["data_quality"]["quality_status"], "pass")
        self.assertTrue(output["evidence_refs"][0].startswith("sha256:"))

    def test_reproducible_same_result(self):
        first = call(self.dispatcher, self.args)["result"]["structuredContent"]
        second = call(self.dispatcher, self.args)["result"]["structuredContent"]
        self.assertEqual(first, second)

    def test_unauthenticated_rejected(self):
        dispatcher = build_dispatcher(data_dir=EXAMPLES)
        resp = call(dispatcher, self.args)
        self.assertIn("authenticated_tenant_required", resp["result"]["structuredContent"]["code"])

    def test_unknown_metric_rejected(self):
        resp = call(self.dispatcher, {**self.args, "metric_id": "tidak_ada"})
        self.assertEqual(resp["result"]["structuredContent"]["code"], "invalid_params")


if __name__ == "__main__":
    unittest.main()
