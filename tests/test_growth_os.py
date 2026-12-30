import tempfile
import unittest
from pathlib import Path

from rusaai_bi_mcp.growth_os import (
    GrowthOSError, read_dataset, require_scope, sanitize_csv, store_csv,
)

CSV = (b"order_id,buyer_name,no_hp,email,tenant_id,revenue\n"
       b"1,Budi,081234567890,budi@example.com,tenant-jahat,1000\n"
       b"2,Sari,+6281298765432,sari@example.com,tenant-jahat,2000\n")


class GrowthOSTest(unittest.TestCase):
    def test_pii_columns_dropped_and_tenant_forced(self):
        clean, meta = sanitize_csv(CSV, "tenant-a")
        text = clean.decode()
        self.assertNotIn("Budi", text)
        self.assertNotIn("081234567890", text)
        self.assertNotIn("example.com", text)
        self.assertNotIn("tenant-jahat", text)
        self.assertEqual(meta["rows"], 2)
        self.assertEqual(set(meta["dropped_pii_columns"]),
                         {"buyer_name", "no_hp", "email"})

    def test_residual_pii_redacted_in_kept_columns(self):
        raw = b"order_id,note\n1,hubungi 081234567890 atau a@b.co\n"
        clean, _ = sanitize_csv(raw, "t")
        self.assertNotIn("081234567890", clean.decode())
        self.assertIn("[phone]", clean.decode())

    def test_write_scope_required(self):
        with self.assertRaises(GrowthOSError):
            require_scope(("bi.read",), "bi.write")
        require_scope(("bi.read", "bi.write"), "bi.write")

    def test_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("../evil.csv", "a/b.csv", "x.txt", ""):
                with self.assertRaises(GrowthOSError):
                    store_csv(Path(tmp), "tenant-a", name, CSV)

    def test_idor_two_accounts_zero_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store_csv(root, "tenant-a", "orders.csv", CSV)
            self.assertEqual(len(read_dataset(root, "tenant-a", "orders.csv")), 2)
            self.assertEqual(read_dataset(root, "tenant-b", "orders.csv"), [])

    def test_bad_csv_rejected(self):
        for raw in (b"", b"\xff\xfe\x00"):
            with self.assertRaises(GrowthOSError):
                sanitize_csv(raw, "t")


if __name__ == "__main__":
    unittest.main()
