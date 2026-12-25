"""Perbaikan debat 25 Des: rights berbasis bukti + join guard."""
import unittest

from rusaai_bi_mcp.join_guard import validate_join
from rusaai_bi_mcp.rights_registry import assess_rights

BASE = {"id": "D1", "rights_note": "CC BY", "rights_evidence": "halaman repo",
        "rights_scope": "abstract", "rights_uses": ["metadata_read"],
        "rights_checked_at": "2026-12-25"}
META = {"grain": "month", "unit": "IDR", "period": "2026-11",
        "metric_definition": "gross_revenue"}


class RightsEvidenceTest(unittest.TestCase):
    def test_kedaluwarsa_kuarantina(self):
        r = assess_rights({**BASE, "rights_valid_until": "2020-01-01"},
                          penggunaan="metadata_read", hari_ini="2026-12-25")
        self.assertEqual(r["status"], "QUARANTINED")

    def test_cakupan_abstrak_bukan_komersial(self):
        r = assess_rights(BASE, penggunaan="commercial_use",
                          hari_ini="2026-12-25")
        self.assertEqual(r["status"], "UNKNOWN")

    def test_konflik_kuarantina_dan_bukti_kurang_unknown(self):
        self.assertEqual(assess_rights(
            {**BASE, "rights_conflict": True}, penggunaan="metadata_read",
            hari_ini="2026-12-25")["status"], "QUARANTINED")
        self.assertEqual(assess_rights(
            {"id": "D2", "rights_note": "CC BY"}, penggunaan="metadata_read",
            hari_ini="2026-12-25")["status"], "UNKNOWN")


class JoinGuardTest(unittest.TestCase):
    def test_duplikat_dan_definisi_beda_ditolak(self):
        j = validate_join([{"k": "A", "value": 1}, {"k": "A", "value": 2}],
                          [{"k": "A", "value": 1}], key="k",
                          left_meta=META, right_meta=META)
        self.assertFalse(j["allowed"])
        j = validate_join([{"k": "A", "value": 10}], [{"k": "A", "value": 8}],
                          key="k", left_meta=META,
                          right_meta={**META, "metric_definition": "net_revenue"})
        self.assertFalse(j["allowed"])

    def test_join_bersih_lolos_dengan_rekonsiliasi(self):
        j = validate_join([{"k": "A", "value": 10}], [{"k": "A", "value": 10}],
                          key="k", left_meta=META, right_meta=META)
        self.assertTrue(j["allowed"])
        self.assertEqual(j["reconciliation"]["left_total"], 10.0)


if __name__ == "__main__":
    unittest.main()
