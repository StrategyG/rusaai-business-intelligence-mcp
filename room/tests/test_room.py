"""Uji fitur Room dengan adapter pengganti (bukan AI nyata)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rusaai_moderator.adapters import AdapterError, BaseAdapter
from rusaai_moderator.registry import by_id
from rusaai_moderator.room import Room


class FakeAdapter(BaseAdapter):
    def __init__(self, provider):
        super().__init__(provider)
        self.konteks_terakhir = ""

    def tersedia(self):
        return True, "uji"

    def tanya(self, sistem, pesan):
        self.panggilan += 1
        self.konteks_terakhir = pesan
        return (f"Menanggapi transkrip sebagai {self.p.nama}. "
                "Hasil: uji. Bukti: uji. Asumsi: uji. Risiko: uji.")


class TestRoom(unittest.TestCase):
    def _room(self, d):
        adapters = {pid: FakeAdapter(by_id(pid))
                    for pid in ("antigravity", "qwen_lokal")}
        room = Room(Path(d) / "room", adapters=adapters)
        room.buat("Rapat Bisnis", "Rencana promosi 7 hari modal Rp0")
        return room, adapters

    def test_buat_dan_status(self):
        with tempfile.TemporaryDirectory() as d:
            room, _ = self._room(d)
            s = room.status()
            self.assertEqual(s["nama"], "Rapat Bisnis")
            self.assertEqual(len(s["peserta"]), 6)
            jalur = {p["id"]: p["jalur"] for p in s["peserta"]}
            self.assertEqual(jalur["antigravity"], "otomatis-cli")
            self.assertEqual(jalur["chatgpt"], "manual-web")
            self.assertTrue((Path(d) / "room" / "transkrip.md").exists())

    def test_peserta_cli_bicara_membaca_transkrip(self):
        with tempfile.TemporaryDirectory() as d:
            room, adapters = self._room(d)
            room.bicara_user("Fokus ke video produk pertama dulu.")
            m = room.bicara_otomatis("antigravity")
            self.assertIn("Antigravity", m["pengirim"])
            # konteks yang diterima memuat pesan user sebelumnya
            self.assertIn("video produk pertama",
                          adapters["antigravity"].konteks_terakhir)

    def test_manual_tidak_bisa_otomatis(self):
        with tempfile.TemporaryDirectory() as d:
            room, _ = self._room(d)
            with self.assertRaises(AdapterError):
                room.bicara_otomatis("chatgpt")

    def test_paket_dan_impor_manual(self):
        with tempfile.TemporaryDirectory() as d:
            room, _ = self._room(d)
            paket = room.paket_manual("gemini")
            self.assertIn("tanpa API", paket.read_text())
            f = Path(d) / "jawaban.txt"
            f.write_text("Hasil: riset uji. Bukti: b. Asumsi: a. Risiko: r.")
            m = room.impor("gemini", f)
            self.assertEqual(m["pengirim"], "Gemini")

    def test_giliran_dan_simpulan(self):
        with tempfile.TemporaryDirectory() as d:
            room, _ = self._room(d)
            hasil = room.giliran()
            status = {h["provider"]: h["status"] for h in hasil}
            self.assertEqual(status["antigravity"], "OK")
            self.assertEqual(status["qwen_lokal"], "OK")
            self.assertEqual(status["chatgpt"], "MANUAL")
            kesimpulan = room.simpulkan()
            self.assertIn("STATUS QC: PASS", kesimpulan.read_text())


if __name__ == "__main__":
    unittest.main()
