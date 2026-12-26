import tempfile
import unittest
from pathlib import Path

from rusaai_moderator.api_room import ApiRoom, ApiRoomError
from rusaai_moderator.room import Room


class FakeAdapter:
    def __init__(self, nama):
        self.nama = nama
        self.panggilan = []

    def tersedia(self):
        return True, "fake siap"

    def tanya(self, sistem, pesan):
        self.panggilan.append(pesan)
        return (f"Hasil: jawaban {self.nama} panggilan {len(self.panggilan)}. "
                "Bukti: uji adapter pengganti. Asumsi: belum nyata. "
                "Risiko: kualitas NOT VERIFIED.")


class TestApiRoom(unittest.TestCase):
    def _room(self, tmp):
        Room(tmp).buat("Room API Uji", "topik uji",
                       ["gemini", "chatgpt", "qwen_lokal"])
        adapters = {pid: FakeAdapter(pid)
                    for pid in ("gemini", "chatgpt", "qwen_lokal")}
        return ApiRoom(tmp, adapters=adapters), adapters

    def test_diskusi_penuh_independen_kritik_sintesis(self):
        with tempfile.TemporaryDirectory() as tmp:
            api_room, adapters = self._room(tmp)
            laporan = api_room.jalankan("Rencana penjualan pertama seller pemula")
            # 1 pembuka + 2 independen + 2 kritik + 1 sintesis
            self.assertEqual(laporan["total_pesan"], 6)
            self.assertTrue(Path(laporan["kesimpulan"]).exists())
            # Ronde independen: pengkritik belum melihat usulan pengusul
            self.assertNotIn("jawaban gemini", adapters["chatgpt"].panggilan[0])
            # Ronde kritik: pengkritik melihat usulan
            self.assertIn("jawaban gemini", adapters["chatgpt"].panggilan[1])
            self.assertEqual(len(laporan["qc_rubrik_enam_dimensi"]), 6)

    def test_privat_diblokir(self):
        with tempfile.TemporaryDirectory() as tmp:
            api_room, _ = self._room(tmp)
            with self.assertRaises(ApiRoomError):
                api_room.jalankan("PRIVAT: margin rahasia pelanggan")

    def test_kelas_c_diblokir_komersial(self):
        with tempfile.TemporaryDirectory() as tmp:
            Room(tmp).buat("Room Uji", "topik", ["gemini"])
            with self.assertRaises(ApiRoomError):
                ApiRoom(tmp, pengusul="elevenlabs",
                        adapters={"elevenlabs": FakeAdapter("elevenlabs"),
                                  "chatgpt": FakeAdapter("chatgpt"),
                                  "qwen_lokal": FakeAdapter("qwen_lokal")})


if __name__ == "__main__":
    unittest.main()
