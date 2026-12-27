import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["RUSA_ROOM_ROOT"] = tempfile.mkdtemp(prefix="rooms-mcp-test-")

from rusaai_moderator import mcp_room  # noqa: E402


def panggil(nama, args=None):
    balasan = mcp_room.tangani({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": nama, "arguments": args or {}}})
    hasil = balasan["result"]
    return hasil["isError"], hasil["content"][0]["text"]


class TestMcpRoom(unittest.TestCase):
    def test_initialize_dan_tools_list(self):
        r = mcp_room.tangani({"jsonrpc": "2.0", "id": 0,
                              "method": "initialize",
                              "params": {"protocolVersion": "2024-11-05"}})
        self.assertEqual(r["result"]["serverInfo"]["name"], "rusaai-room")
        r = mcp_room.tangani({"jsonrpc": "2.0", "id": 0,
                              "method": "tools/list"})
        nama = [t["name"] for t in r["result"]["tools"]]
        self.assertEqual(len(nama), 13)
        self.assertIn("room_api_jalankan", nama)

    def test_alur_room(self):
        err, teks = panggil("room_buat", {
            "nama_folder": "uji", "nama": "Uji", "topik": "Topik uji"})
        self.assertFalse(err, teks)
        err, teks = panggil("room_bicara", {
            "nama_folder": "uji", "isi": "Halo Room"})
        self.assertFalse(err, teks)
        err, teks = panggil("room_transkrip", {"nama_folder": "uji"})
        self.assertFalse(err, teks)
        data = json.loads(teks)
        self.assertGreaterEqual(data["total_pesan"], 2)
        err, teks = panggil("room_daftar")
        self.assertFalse(err, teks)
        self.assertIn("uji", teks)

    def test_path_traversal_diblokir(self):
        err, teks = panggil("room_status", {"nama_folder": "../keluar"})
        self.assertTrue(err)

    def test_api_jalankan_butuh_persetujuan_dan_cap(self):
        panggil("room_buat", {"nama_folder": "uji2", "nama": "Uji2",
                              "topik": "Topik"})
        err, teks = panggil("room_api_jalankan", {
            "nama_folder": "uji2", "topik": "Keputusan uji"})
        self.assertTrue(err)
        self.assertIn("BLOCKED", teks)
        err, teks = panggil("room_api_jalankan", {
            "nama_folder": "uji2", "topik": "Keputusan uji",
            "persetujuan_biaya": True, "cap_panggilan": 99})
        self.assertTrue(err)
        self.assertIn("cap_panggilan", teks)

    def test_api_status_tanpa_kunci_blocked_jujur(self):
        err, teks = panggil("room_api_status", {"nama_folder": "uji2"})
        self.assertFalse(err, teks)
        data = json.loads(teks)
        self.assertFalse(data["siap_semua"])

    def test_stdio_nyata(self):
        root = Path(__file__).resolve().parent.parent
        env = dict(os.environ)
        permintaan = "\n".join(json.dumps(x) for x in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]) + "\n"
        proses = subprocess.run(
            [sys.executable, "-m", "rusaai_moderator.mcp_room"],
            input=permintaan, capture_output=True, text=True,
            cwd=root, env=env, timeout=30)
        baris = [json.loads(b) for b in proses.stdout.splitlines() if b]
        self.assertEqual(len(baris), 2)
        self.assertEqual(len(baris[1]["result"]["tools"]), 13)


if __name__ == "__main__":
    unittest.main()
