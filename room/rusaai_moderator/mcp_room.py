"""MCP Room RusaAi — server MCP stdio tanpa dependensi eksternal.

Mengekspos fitur Room (chat diskusi antar-AI + Room API) sebagai tool MCP
agar bisa dipanggil RusaAi / klien MCP lain. Protokol: JSON-RPC 2.0 lewat
stdio, metode initialize, ping, tools/list, tools/call.

Gerbang yang tetap berlaku:
- Kunci API hanya dari environment proses server (BYOA), tidak pernah
  diterima lewat argumen tool dan tidak pernah dikembalikan.
- room_api_jalankan membelanjakan kuota API akun user: wajib
  persetujuan_biaya=true dan cap_panggilan yang menyebut batasnya.
- Data bertanda PRIVAT diblokir ke API eksternal (diwarisi ApiRoom).
- Folder Room dibatasi di dalam RUSA_ROOM_ROOT (anti path traversal).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from .api_room import ApiRoom, ApiRoomError
from .room import Room

ROOT = Path(os.environ.get("RUSA_ROOM_ROOT", "rooms-mcp")).resolve()
NAMA_VALID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
VERSI = "1.0.0"


def _folder(nama: str) -> Path:
    if not NAMA_VALID.match(nama or ""):
        raise ValueError(
            "nama room tidak valid: huruf/angka/-/_ saja, maks 64 karakter")
    mentah = ROOT / nama
    if mentah.is_symlink():
        raise ValueError("folder room berupa symlink ditolak")
    folder = mentah.resolve()
    if not folder.is_relative_to(ROOT):
        raise ValueError("folder room di luar RUSA_ROOM_ROOT")
    return folder


def _room_ada(nama: str) -> Path:
    folder = _folder(nama)
    if not (folder / "room.json").exists():
        raise ValueError(f"room '{nama}' belum ada; buat dulu dengan room_buat")
    return folder


# -- implementasi tool -------------------------------------------------------

def tool_room_daftar(_args: dict) -> dict:
    ROOT.mkdir(parents=True, exist_ok=True)
    rooms = []
    for d in sorted(ROOT.iterdir()):
        if (d / "room.json").exists():
            try:
                s = Room(d).status()
                rooms.append({"nama_folder": d.name, "nama": s["nama"],
                              "topik": s["topik"],
                              "total_pesan": s["total_pesan"]})
            except Exception as e:  # room rusak dilaporkan, bukan disembunyikan
                rooms.append({"nama_folder": d.name, "error": str(e)})
    return {"root": str(ROOT), "rooms": rooms}


def tool_room_buat(args: dict) -> dict:
    folder = _folder(args["nama_folder"])
    if (folder / "room.json").exists():
        raise ValueError(f"room '{args['nama_folder']}' sudah ada")
    return Room(folder).buat(args["nama"], args["topik"],
                             args.get("peserta"))


def tool_room_status(args: dict) -> dict:
    return Room(_room_ada(args["nama_folder"])).status()


def tool_room_bicara(args: dict) -> dict:
    return Room(_room_ada(args["nama_folder"])).bicara_user(args["isi"])


def tool_room_transkrip(args: dict) -> dict:
    folder = _room_ada(args["nama_folder"])
    state = json.loads((folder / "room.json").read_text(encoding="utf-8"))
    maks = int(args.get("maks_pesan", 50))
    return {"nama": state["nama"], "topik": state["topik"],
            "total_pesan": len(state["pesan"]),
            "pesan": state["pesan"][-maks:]}


def tool_room_simpulkan(args: dict) -> dict:
    folder = _room_ada(args["nama_folder"])
    berkas = Room(folder).simpulkan()
    return {"berkas": str(berkas),
            "isi": berkas.read_text(encoding="utf-8")}


def tool_room_giliran(args: dict) -> dict:
    """Tanpa API: peserta CLI/lokal bicara, manual dilaporkan."""
    return {"hasil": Room(_room_ada(args["nama_folder"])).giliran()}


def tool_room_paket(args: dict) -> dict:
    """Tanpa API: paket prompt untuk ditempel ke AI web gratis."""
    berkas = Room(_room_ada(args["nama_folder"])).paket_manual(
        args["peserta"])
    return {"berkas": berkas.name,
            "isi": berkas.read_text(encoding="utf-8")}


def tool_room_impor(args: dict) -> dict:
    """Tanpa API: impor jawaban AI web yang disalin user."""
    from .registry import by_id
    folder = _room_ada(args["nama_folder"])
    isi = (args.get("isi") or "").strip()
    if not isi:
        raise ValueError("isi jawaban kosong")
    peserta = by_id(args["peserta"])
    return Room(folder).tambah_pesan(
        peserta.nama, peserta.peran_diskusi, isi)


DIMENSI = ["problem_completeness", "design_completeness",
           "technical_feasibility", "stakeholder_alignment",
           "evidence_traceability", "risk_validation"]


def tool_room_evaluasi(args: dict) -> dict:
    """Evaluasi multi-kriteria (GDSS): skor alternatif per 6 dimensi."""
    folder = _room_ada(args["nama_folder"])
    alternatif = args.get("alternatif") or []
    if not alternatif:
        raise ValueError("alternatif kosong")
    hasil = []
    for alt in alternatif:
        skor = alt.get("skor") or {}
        for d in DIMENSI:
            v = skor.get(d)
            if not isinstance(v, (int, float)) or not 0 <= v <= 5:
                raise ValueError(
                    f"skor {d} untuk {alt.get('nama')} wajib 0-5")
        total = sum(skor[d] for d in DIMENSI)
        hasil.append({
            "nama": alt.get("nama"), "skor": skor, "total": total,
            "lulus": total >= 24 and all(skor[d] > 0 for d in DIMENSI)})
    hasil.sort(key=lambda x: -x["total"])
    laporan = {"penilai": args.get("penilai"),
               "catatan": "lulus >=24/30 dan tidak ada dimensi 0; "
                          "penilai bukan pembuat rancangan",
               "alternatif": hasil,
               "terbaik": hasil[0]["nama"] if hasil else None}
    (folder / "EVALUASI-MULTIKRITERIA.json").write_text(
        json.dumps(laporan, ensure_ascii=False, indent=2),
        encoding="utf-8")
    return laporan


def _api_room(args: dict) -> ApiRoom:
    return ApiRoom(
        _room_ada(args["nama_folder"]),
        pengusul=args.get("pengusul", "gemini"),
        pengkritik=args.get("pengkritik", "chatgpt"),
        sintesis=args.get("sintesis", "qwen_lokal"))


def tool_room_api_status(args: dict) -> dict:
    peserta = _api_room(args).status_peserta()
    return {"siap_semua": all(p["siap"] for p in peserta),
            "peserta": peserta,
            "catatan": "kunci API dibaca dari environment server, "
                       "tidak diterima/dikembalikan lewat tool"}


def tool_room_api_jalankan(args: dict) -> dict:
    if args.get("persetujuan_biaya") is not True:
        raise ValueError(
            "BLOCKED: diskusi API membelanjakan kuota akun user; "
            "wajib persetujuan_biaya=true dari pemilik akun")
    cap = args.get("cap_panggilan")
    if not isinstance(cap, int) or cap < 5:
        raise ValueError(
            "BLOCKED: cap_panggilan wajib bilangan bulat >= 5 "
            "(satu diskusi penuh memakai 5 panggilan)")
    if cap > 5:
        raise ValueError(
            "cap_panggilan melebihi kebutuhan satu diskusi (5); "
            "jalankan satu diskusi per persetujuan")
    if len(args.get("topik", "")) > 4000:
        raise ValueError("BLOCKED: topik melebihi 4000 karakter "
                         "(batas payload/biaya)")
    kunci_idem = args.get("idempotency_key")
    ledger = ROOT / ".api-ledger.json"
    ROOT.mkdir(parents=True, exist_ok=True)
    catatan = []
    if ledger.exists():
        try:
            catatan = json.loads(ledger.read_text(encoding="utf-8"))
        except Exception:
            catatan = []
    from datetime import date
    hari_ini = [c for c in catatan if c.get("tanggal") == date.today().isoformat()]
    batas_harian = int(os.environ.get("RUSA_ROOM_API_HARIAN", "3"))
    if len(hari_ini) >= batas_harian:
        raise ValueError(
            f"BLOCKED: batas harian {batas_harian} diskusi API tercapai")
    if kunci_idem and any(c.get("idempotency_key") == kunci_idem
                          for c in catatan):
        raise ValueError("BLOCKED: idempotency_key sudah pernah "
                         "dieksekusi, tidak diulang")
    try:
        hasil = _api_room(args).jalankan(args["topik"])
    except ApiRoomError as e:
        raise ValueError(f"BLOCKED: {e}") from e
    catatan.append({"tanggal": date.today().isoformat(),
                    "room": args["nama_folder"],
                    "idempotency_key": kunci_idem, "panggilan_api": 5})
    ledger.write_text(json.dumps(catatan, ensure_ascii=False),
                      encoding="utf-8")
    return {"status": "SELESAI", "panggilan_api": 5, "hasil": hasil}


def tool_qc_audit(args: dict) -> dict:
    """QC RCG-QAF 2.0 deterministik atas teks aset (tanpa API)."""
    from .qc import audit, laporan
    teks = args.get("teks", "")
    if len(teks) > 200_000:
        raise ValueError("teks QC maks 200.000 karakter")
    return laporan(audit(
        teks, args.get("domain", "dokumen"),
        args.get("syarat_wajib") or None,
        bool(args.get("persetujuan_manusia", False))))


TOOLS = [
    ("qc_audit",
     "QC RCG-QAF 2.0 deterministik fail-closed: 15 layer, bukti E0-E5, "
     "klaim atomik, kontradiksi, hitungan, overclaim/injeksi/rahasia, "
     "skor 5 pilar, defect P0-P3, 6 keputusan Gate. Tanpa API.",
     {"type": "object",
      "properties": {"teks": {"type": "string"},
                     "domain": {"type": "string", "default": "dokumen"},
                     "syarat_wajib": {"type": "array",
                                      "items": {"type": "string"}},
                     "persetujuan_manusia": {"type": "boolean"}},
      "required": ["teks"]}, tool_qc_audit),
    ("room_daftar", "Daftar semua Room di RUSA_ROOM_ROOT.",
     {"type": "object", "properties": {}}, tool_room_daftar),
    ("room_buat", "Buat Room chat diskusi baru yang persisten.",
     {"type": "object",
      "properties": {
          "nama_folder": {"type": "string"},
          "nama": {"type": "string"},
          "topik": {"type": "string"},
          "peserta": {"type": "array", "items": {"type": "string"}}},
      "required": ["nama_folder", "nama", "topik"]}, tool_room_buat),
    ("room_status", "Status Room: peserta, peran, total pesan.",
     {"type": "object", "properties": {"nama_folder": {"type": "string"}},
      "required": ["nama_folder"]}, tool_room_status),
    ("room_bicara", "Pemilik keputusan bicara di dalam Room.",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "isi": {"type": "string"}},
      "required": ["nama_folder", "isi"]}, tool_room_bicara),
    ("room_transkrip", "Baca transkrip Room (pesan terakhir).",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "maks_pesan": {"type": "integer", "default": 50}},
      "required": ["nama_folder"]}, tool_room_transkrip),
    ("room_simpulkan", "Susun kesimpulan Room + QC sintesis terakhir.",
     {"type": "object", "properties": {"nama_folder": {"type": "string"}},
      "required": ["nama_folder"]}, tool_room_simpulkan),
    ("room_giliran",
     "Tanpa API: satu putaran peserta CLI/lokal bicara bergiliran; "
     "peserta manual-web dilaporkan menunggu paket+impor.",
     {"type": "object", "properties": {"nama_folder": {"type": "string"}},
      "required": ["nama_folder"]}, tool_room_giliran),
    ("room_paket",
     "Tanpa API: buat paket prompt untuk ditempel user ke AI web gratis.",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "peserta": {"type": "string"}},
      "required": ["nama_folder", "peserta"]}, tool_room_paket),
    ("room_impor",
     "Tanpa API: impor jawaban AI web yang disalin user ke Room.",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "peserta": {"type": "string"},
                     "isi": {"type": "string"}},
      "required": ["nama_folder", "peserta", "isi"]}, tool_room_impor),
    ("room_evaluasi",
     "Evaluasi multi-kriteria GDSS: skor tiap alternatif rancangan "
     "pada 6 dimensi (0-5), lulus >=24/30 tanpa dimensi 0.",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "penilai": {"type": "string"},
                     "alternatif": {"type": "array"}},
      "required": ["nama_folder", "alternatif"]}, tool_room_evaluasi),
    ("room_api_status",
     "Cek kesiapan peserta Room API (kunci dari environment server).",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "pengusul": {"type": "string", "default": "gemini"},
                     "pengkritik": {"type": "string", "default": "chatgpt"},
                     "sintesis": {"type": "string", "default": "qwen_lokal"}},
      "required": ["nama_folder"]}, tool_room_api_status),
    ("room_api_jalankan",
     "Jalankan satu diskusi API penuh: independen, kritik bukti "
     "tandingan, jawaban kritik, sintesis, QC. Membelanjakan kuota "
     "API akun user (5 panggilan); wajib persetujuan_biaya=true dan "
     "cap_panggilan=5.",
     {"type": "object",
      "properties": {"nama_folder": {"type": "string"},
                     "topik": {"type": "string"},
                     "persetujuan_biaya": {"type": "boolean"},
                     "cap_panggilan": {"type": "integer"},
                     "idempotency_key": {"type": "string"},
                     "pengusul": {"type": "string", "default": "gemini"},
                     "pengkritik": {"type": "string", "default": "chatgpt"},
                     "sintesis": {"type": "string", "default": "qwen_lokal"}},
      "required": ["nama_folder", "topik", "persetujuan_biaya",
                   "cap_panggilan"]}, tool_room_api_jalankan),
]
TOOL_MAP = {nama: fn for nama, _d, _s, fn in TOOLS}


# -- protokol MCP (JSON-RPC 2.0 stdio) ---------------------------------------

def tangani(pesan: dict) -> dict | None:
    metode = pesan.get("method", "")
    id_ = pesan.get("id")
    if metode.startswith("notifications/"):
        return None
    if metode == "initialize":
        hasil = {
            "protocolVersion": pesan.get("params", {}).get(
                "protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "rusaai-room", "version": VERSI},
        }
    elif metode == "ping":
        hasil = {}
    elif metode == "tools/list":
        hasil = {"tools": [{"name": n, "description": d, "inputSchema": s}
                           for n, d, s, _f in TOOLS]}
    elif metode == "tools/call":
        params = pesan.get("params", {})
        nama = params.get("name", "")
        if nama not in TOOL_MAP:
            return {"jsonrpc": "2.0", "id": id_,
                    "error": {"code": -32602,
                              "message": f"tool tidak dikenal: {nama}"}}
        try:
            data = TOOL_MAP[nama](params.get("arguments") or {})
            hasil = {"content": [{"type": "text",
                                  "text": json.dumps(data,
                                                     ensure_ascii=False)}],
                     "isError": False}
        except Exception as e:
            teks = str(e).replace(str(ROOT), "<root>")
            hasil = {"content": [{"type": "text", "text": teks}],
                     "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": id_,
                "error": {"code": -32601,
                          "message": f"metode tidak dikenal: {metode}"}}
    return {"jsonrpc": "2.0", "id": id_, "result": hasil}


def main() -> None:
    for baris in sys.stdin:
        baris = baris.strip()
        if not baris:
            continue
        if len(baris) > 1_000_000:
            sys.stdout.write(json.dumps(
                {"jsonrpc": "2.0", "id": None,
                 "error": {"code": -32600,
                           "message": "payload melebihi 1 MB"}},
                ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue
        try:
            pesan = json.loads(baris)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps(
                {"jsonrpc": "2.0", "id": None,
                 "error": {"code": -32700, "message": "parse error"}},
                ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue
        balasan = tangani(pesan)
        if balasan is not None:
            sys.stdout.write(json.dumps(balasan, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
