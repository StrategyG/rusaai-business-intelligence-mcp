"""CLI RusaAi Moderator.

  python -m rusaai_moderator.cli status
  python -m rusaai_moderator.cli diskusi "tugas bisnis Anda" [--non-komersial]
  python -m rusaai_moderator.cli paket "tugas"   # paket prompt manual semua AI

Kunci API dibaca dari environment user (GEMINI_API_KEY, OPENAI_API_KEY, dst),
tidak pernah dari chat dan tidak pernah ditampilkan.
"""
import argparse
import json
import sys

from .adapters import buat_adapter
from .manual import SesiManual
from .moderator import RuangDiskusi
from .room import Room
from .registry import DILARANG, PROVIDERS


def cmd_status() -> int:
    print(f"{'AI':28} {'Kelas':5} {'Jalur':12} {'Peran':11} Status koneksi")
    for p in PROVIDERS:
        ok, alasan = buat_adapter(p).tersedia()
        tanda = "SIAP " if ok else "BELUM"
        print(f"{p.nama:28} {p.kelas_gratis:5} {p.jalur:12} "
              f"{p.peran_diskusi:11} [{tanda}] {alasan}")
    for nama, alasan in DILARANG.items():
        print(f"{nama:28} {'-':5} {'dilarang':12} {'-':11} {alasan}")
    return 0


def cmd_diskusi(tugas: str, komersial: bool) -> int:
    hasil = RuangDiskusi(komersial=komersial).diskusi(tugas)
    print(f"STATUS: {hasil.status}  (komersial={komersial})")
    for g in hasil.transkrip:
        print(f"[{g.ronde}] {g.provider} ({g.peran}) -> {g.status}")
    print("\n=== OUTPUT FINAL ===\n")
    print(hasil.output_final)
    if hasil.paket_manual:
        print(f"\n=== {len(hasil.paket_manual)} PAKET MANUAL DIBUAT ===")
        for paket in hasil.paket_manual:
            print(paket)
    print("\nQC:", json.dumps(hasil.qc, ensure_ascii=False))
    return 0 if hasil.status != "BLOCKED" else 2


def cmd_paket(tugas: str) -> int:
    """Paket prompt untuk ditempel user ke tiap AI gratis web miliknya."""
    ruang = RuangDiskusi(komersial=True)
    hasil = ruang.diskusi(tugas)  # peserta API ikut jalan bila kunci ada
    for paket in hasil.paket_manual:
        print(paket)
    if not hasil.paket_manual:
        print("Tidak ada peserta manual; semua peserta jalur API/lokal.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rusaai-moderator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    d = sub.add_parser("diskusi")
    d.add_argument("tugas")
    d.add_argument("--non-komersial", action="store_true",
                   help="izinkan provider kelas C (hanya draf, bukan bisnis)")
    pk = sub.add_parser("paket")
    pk.add_argument("tugas")
    # Mode TANPA API (utama): paket tempel -> impor jawaban -> ronde berikut
    mm = sub.add_parser("manual-mulai")
    mm.add_argument("tugas")
    mm.add_argument("--folder", default="sesi-diskusi")
    mi = sub.add_parser("manual-impor")
    mi.add_argument("folder"); mi.add_argument("provider"); mi.add_argument("file")
    ml = sub.add_parser("manual-lanjut")
    ml.add_argument("folder")
    ms = sub.add_parser("manual-status")
    ms.add_argument("folder")
    mo = sub.add_parser("manual-otomatis",
                        help="Antigravity CLI menjawab ronde ini (tanpa API)")
    mo.add_argument("folder")
    # Fitur Room: setiap AI berdiskusi via CLI
    rb = sub.add_parser("room-buat")
    rb.add_argument("folder"); rb.add_argument("nama"); rb.add_argument("topik")
    rb.add_argument("--peserta", default="",
                    help="daftar id dipisah koma, kosong = peserta default")
    for nama_cmd in ("room-status", "room-giliran", "room-simpulkan"):
        sp = sub.add_parser(nama_cmd); sp.add_argument("folder")
    for nama_cmd in ("room-gabung", "room-bicara", "room-paket"):
        sp = sub.add_parser(nama_cmd)
        sp.add_argument("folder"); sp.add_argument("provider")
    ri = sub.add_parser("room-impor")
    ri.add_argument("folder"); ri.add_argument("provider"); ri.add_argument("file")
    ru = sub.add_parser("room-user")
    ru.add_argument("folder"); ru.add_argument("isi")
    # Fitur Room API: seluruh AI berdiskusi via API resmi (BYOA)
    for nama_cmd in ("room-api-status", "room-api-jalankan"):
        sp = sub.add_parser(nama_cmd)
        sp.add_argument("folder")
        sp.add_argument("--pengusul", default="gemini")
        sp.add_argument("--pengkritik", default="chatgpt")
        sp.add_argument("--sintesis", default="qwen_lokal")
        if nama_cmd == "room-api-jalankan":
            sp.add_argument("topik")
    qa = sub.add_parser("qc-audit", help="QC RCG-QAF 2.0 deterministik")
    qa.add_argument("file")
    qa.add_argument("--domain", default="dokumen",
                    choices=["dokumen", "konten", "produk_digital",
                             "kode", "fisik"])
    qa.add_argument("--syarat", default="",
                    help="syarat wajib dipisah titik koma")
    qa.add_argument("--setuju-manusia", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "qc-audit":
        from pathlib import Path
        from .qc import audit, laporan
        teks = Path(args.file).read_text(encoding="utf-8", errors="replace")
        syarat = [s.strip() for s in args.syarat.split(";") if s.strip()]
        lap = laporan(audit(teks, args.domain, syarat or None,
                            args.setuju_manusia))
        print(json.dumps(lap, indent=2, ensure_ascii=False))
        return 0 if lap["gate"] not in ("FAIL", "INSUFFICIENT EVIDENCE") else 2
    if args.cmd.startswith("room-api-"):
        from .api_room import ApiRoom, ApiRoomError
        try:
            api_room = ApiRoom(args.folder, pengusul=args.pengusul,
                               pengkritik=args.pengkritik,
                               sintesis=args.sintesis)
            if args.cmd == "room-api-status":
                print(json.dumps(api_room.status_peserta(), indent=2,
                                 ensure_ascii=False))
            else:
                laporan = api_room.jalankan(args.topik)
                print(json.dumps(laporan, indent=2, ensure_ascii=False))
        except (ApiRoomError, KeyError, ValueError) as e:
            print("BLOCKED:", e)
            return 2
        return 0
    if args.cmd.startswith("room-"):
        from .adapters import AdapterError
        room = Room(args.folder)
        try:
            if args.cmd == "room-buat":
                peserta = [s.strip() for s in args.peserta.split(",") if s.strip()]
                print(json.dumps(room.buat(args.nama, args.topik,
                                           peserta or None),
                                 indent=2, ensure_ascii=False))
            elif args.cmd == "room-status":
                print(json.dumps(room.status(), indent=2, ensure_ascii=False))
            elif args.cmd == "room-gabung":
                print(json.dumps(room.gabung(args.provider),
                                 indent=2, ensure_ascii=False))
            elif args.cmd == "room-bicara":
                m = room.bicara_otomatis(args.provider)
                print(f"[{m['no']}] {m['pengirim']}:\n{m['isi']}")
            elif args.cmd == "room-paket":
                print("Paket dibuat:", room.paket_manual(args.provider))
            elif args.cmd == "room-impor":
                m = room.impor(args.provider, args.file)
                print(f"[{m['no']}] {m['pengirim']} terimpor ke Room")
            elif args.cmd == "room-user":
                m = room.bicara_user(args.isi)
                print(f"[{m['no']}] User: {m['isi']}")
            elif args.cmd == "room-giliran":
                for h in room.giliran():
                    print(h)
            elif args.cmd == "room-simpulkan":
                print("Kesimpulan:", room.simpulkan())
                print("Transkrip:", f"{args.folder}/transkrip.md")
        except (AdapterError, ValueError, KeyError) as e:
            print("BLOCKED:", e)
            return 2
        return 0
    if args.cmd.startswith("manual-"):
        sesi = SesiManual(getattr(args, "folder", "sesi-diskusi"))
        if args.cmd == "manual-mulai":
            for f in sesi.mulai(args.tugas):
                print("Paket dibuat:", f)
            print("Tempel tiap paket ke AI web gratis Anda, salin jawabannya, "
                  "lalu: manual-impor <folder> <provider> <file-jawaban>")
            return 0
        if args.cmd == "manual-impor":
            print("Terimpor:", sesi.impor(args.provider, args.file))
            return 0
        if args.cmd == "manual-otomatis":
            from .adapters import AdapterError
            try:
                jawaban = sesi.jalankan_otomatis()
            except AdapterError as e:
                print("Antigravity belum bisa otomatis di mesin ini:", e)
                print("Jalankan perintah ini di runtime Colab v11 tempat "
                      "agy sudah login, atau pakai paket manual.")
                return 2
            print("Antigravity menjawab dan terimpor:\n")
            print(jawaban)
            return 0
        if args.cmd == "manual-lanjut":
            ronde, berkas = sesi.lanjut()
            print("Ronde sekarang:", ronde)
            for f in berkas:
                print("Berkas:", f)
            return 0
        print(json.dumps(sesi.status(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "status":
        return cmd_status()
    if args.cmd == "diskusi":
        return cmd_diskusi(args.tugas, komersial=not args.non_komersial)
    return cmd_paket(args.tugas)


if __name__ == "__main__":
    sys.exit(main())
