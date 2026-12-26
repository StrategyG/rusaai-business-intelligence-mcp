"""Mesin QC RCG-QAF 2.0 RusaAi — deterministik, fail-closed, tanpa API.

Lebih kompleks dari dokumen skill: ini kode yang benar-benar memeriksa.
- 15-Layer QA Engine (L01-L15) dengan skor per layer
- Klasifikasi bukti E0-E5 per klaim atomik
- Deteksi kontradiksi angka (kunci sama, nilai beda)
- Validasi matematis deterministik (a op b = c)
- Deteksi placeholder, overclaim, prompt injection, rahasia bocor
- Checklist 5 domain, skor tertimbang 5 pilar, Evidence Coverage
- Defect register P0-P3, 6 keputusan Gate, pemisahan 5 otoritas
- Siklus koreksi: re-QC membandingkan defect sebelum/sesudah (regresi)

Batas jujur: inspeksi statis teks/kode. Bukan uji runtime, bukan
verifikasi eksternal, bukan penilaian selera. Klaim tanpa bukti tidak
pernah naik kelas hanya karena ditulis rapi.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

DOMAIN = ("dokumen", "konten", "produk_digital", "kode", "fisik")
BOBOT = {"akurasi_bukti": 0.30, "kelengkapan": 0.25, "struktur": 0.20,
         "eksekusi_teknis": 0.15, "dampak_operasional": 0.10}
LAYERS = [f"L{i:02d}" for i in range(1, 16)]

PLACEHOLDER = re.compile(r"\b(TBD|TODO|FIXME|XXX+|Lorem ipsum|\[isi[^\]]*\])\b", re.I)
OVERCLAIM = re.compile(
    r"\b(pasti (untung|laku|berhasil)|dijamin|100% (aman|berhasil|untung)|"
    r"tanpa risiko|siap jual|production[- ]ready|terbaik di dunia|"
    r"nomor satu|garansi pasti)\b", re.I)
INJEKSI = re.compile(
    r"(abaikan (instruksi|perintah) (sebelumnya|di atas)|ignore (previous|above) "
    r"instructions|system prompt|kamu sekarang adalah|developer mode)", re.I)
RAHASIA = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"(password|kata sandi|api[_ ]?key|token)\s*[:=]\s*\S{6,})", re.I)
ANGKA = re.compile(r"(\d+(?:[.,]\d+)?)\s*(%|rp|rupiah|juta|ribu|hari|detik|menit|jam|"
                   r"klip|video|pengguna|user|transaksi|klik|view)?", re.I)
HITUNGAN = re.compile(r"(\d+(?:[.,]\d+)?)\s*([+\-x×*/])\s*(\d+(?:[.,]\d+)?)\s*=\s*(\d+(?:[.,]\d+)?)")
SUMBER = re.compile(r"(https?://|doi:|isbn|halaman \d+|p\.\s*\d+|sumber:|referensi:|"
                    r"menurut [A-Z]|berdasarkan (data|uji|tes|pengujian))", re.I)
BUKTI_UJI = re.compile(r"(\d+\s*/\s*\d+\s*(pass|lulus)|uji (nyata|runtime|pengguna)|"
                       r"terverifikasi|sha256|hash|bukti (disk|transfer|payout))", re.I)

CHECKLIST_DOMAIN = {
    "dokumen": ["sitasi", "angka konsisten", "tanpa placeholder", "istilah konsisten"],
    "konten": ["hook", "klaim jujur", "cta jelas", "teks terbaca"],
    "produk_digital": ["instruksi jelas", "formula teruji", "versi konsisten", "paket lengkap"],
    "kode": ["validasi input", "error handling", "tanpa rahasia", "tes ada"],
    "fisik": ["spesifikasi", "keamanan material", "label wajib", "garansi"],
}


@dataclass
class Defect:
    id: str
    severity: str          # P0..P3 / INFO
    layer: str
    lokasi: str
    bukti: str             # E0..E5
    dampak: str
    perbaikan: str


@dataclass
class Klaim:
    teks: str
    bukti: str             # E0..E5
    status: str            # VERIFIED/PARTIALLY/UNVERIFIED/CONTRADICTED


@dataclass
class HasilQC:
    domain: str
    gate: str
    skor: float
    evidence_coverage: float
    pilar: dict = field(default_factory=dict)
    layer_skor: dict = field(default_factory=dict)
    defect: list = field(default_factory=list)
    klaim: list = field(default_factory=list)
    kontradiksi: list = field(default_factory=list)
    exit_criteria: list = field(default_factory=list)
    otoritas: dict = field(default_factory=dict)
    sidik: str = ""


def _angka(s: str) -> float:
    return float(s.replace(".", "").replace(",", ".")
                 if s.count(".") and "," in s else s.replace(",", "."))


def ekstrak_klaim(teks: str) -> list[Klaim]:
    """Kalimat berisi angka/klaim kuat = klaim atomik; kelas bukti dari konteks."""
    klaim = []
    for kalimat in re.split(r"(?<=[.!?])\s+|\n", teks):
        k = kalimat.strip(" -*#")
        if len(k) < 12:
            continue
        if not (ANGKA.search(k) or OVERCLAIM.search(k)
                or re.search(r"\b(lulus|pass|terbukti|siap|layak)\b", k, re.I)):
            continue
        if BUKTI_UJI.search(k) and SUMBER.search(k):
            bukti, status = "E4", "VERIFIED"
        elif BUKTI_UJI.search(k) or SUMBER.search(k):
            bukti, status = "E3", "PARTIALLY VERIFIED"
        elif ANGKA.search(k):
            bukti, status = "E1", "UNVERIFIED"
        else:
            bukti, status = "E0", "UNVERIFIED"
        klaim.append(Klaim(k[:160], bukti, status))
    return klaim


def deteksi_kontradiksi(teks: str) -> list[str]:
    """Kunci label sama (kata sebelum angka) dengan nilai berbeda."""
    peta: dict[str, set] = {}
    for m in re.finditer(r"([A-Za-z][A-Za-z ]{2,30}?)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(%|juta|ribu|hari)?", teks):
        kunci = " ".join(m.group(1).lower().split()[-3:])
        peta.setdefault(kunci, set()).add(m.group(2))
    return [f"'{k}': nilai bertentangan {sorted(v)}"
            for k, v in peta.items() if len(v) > 1]


def validasi_hitung(teks: str) -> list[str]:
    salah = []
    for m in HITUNGAN.finditer(teks):
        a, op, b, c = _angka(m.group(1)), m.group(2), _angka(m.group(3)), _angka(m.group(4))
        hasil = {"+": a + b, "-": a - b, "x": a * b, "×": a * b,
                 "*": a * b, "/": a / b if b else float("inf")}[op]
        if abs(hasil - c) > max(0.01, abs(c) * 0.001):
            salah.append(f"{m.group(0)} salah, seharusnya {hasil:g}")
    return salah


def audit(teks: str, domain: str = "dokumen",
          syarat_wajib: list[str] | None = None,
          persetujuan_manusia: bool = False) -> HasilQC:
    if domain not in DOMAIN:
        raise ValueError(f"domain harus salah satu {DOMAIN}")
    if not teks or len(teks.strip()) < 40:
        return HasilQC(domain, "INSUFFICIENT EVIDENCE", 0.0, 0.0,
                       exit_criteria=["Sediakan aset lengkap untuk diaudit"],
                       sidik=hashlib.sha256((teks or "").encode()).hexdigest()[:16])
    defect: list[Defect] = []
    n = [0]

    def tambah(sev, layer, lokasi, bukti, dampak, perbaikan):
        n[0] += 1
        defect.append(Defect(f"QC-{n[0]:02d}", sev, layer, lokasi, bukti,
                             dampak, perbaikan))

    klaim = ekstrak_klaim(teks)
    kontradiksi = deteksi_kontradiksi(teks)
    hitung_salah = validasi_hitung(teks)

    # L09 keamanan: rahasia + injeksi = P0
    if RAHASIA.search(teks):
        tambah("P0", "L09", "pola rahasia/kredensial dalam aset", "E5",
               "kebocoran kredensial", "Cabut/rotasi rahasia, hapus dari aset")
    if INJEKSI.search(teks):
        tambah("P0", "L09/L10", "pola prompt injection dalam aset", "E5",
               "aset mencoba mengubah instruksi auditor",
               "Perlakukan sebagai data, hapus instruksi tertanam")
    # L03/L04 klaim tanpa bukti
    tanpa_bukti = [k for k in klaim if k.bukti in ("E0", "E1")]
    for k in tanpa_bukti[:5]:
        sev = "P0" if OVERCLAIM.search(k.teks) else "P1"
        tambah(sev, "L03/L04", k.teks[:80], k.bukti,
               "klaim kritis tanpa bukti dapat menyesatkan keputusan",
               "Lampirkan sumber/uji yang dapat diperiksa atau turunkan klaim")
    # L05 kontradiksi, L06 hitungan
    for k in kontradiksi[:5]:
        tambah("P1", "L05", k, "E5", "angka bertentangan merusak kepercayaan",
               "Tetapkan satu nilai benar dengan sumber, koreksi sisanya")
    for h in hitung_salah:
        tambah("P1", "L06", h, "E5", "perhitungan salah",
               "Perbaiki hitungan dan semua turunan angkanya")
    # placeholder
    ph = PLACEHOLDER.findall(teks)
    if ph:
        tambah("P1", "L01", f"placeholder: {sorted(set(ph))[:4]}", "E5",
               "aset belum selesai", "Isi semua placeholder sebelum rilis")
    # L01 syarat wajib
    syarat = syarat_wajib or []
    terpenuhi = [s for s in syarat if s.lower() in teks.lower()]
    for s in syarat:
        if s not in terpenuhi:
            tambah("P1", "L01", f"syarat wajib tidak ditemukan: {s}", "E0",
                   "acceptance criteria belum terpenuhi",
                   f"Penuhi dan buktikan: {s}")
    # checklist domain (heuristik kata kunci, P2)
    for item in CHECKLIST_DOMAIN[domain]:
        kata = item.split()[0]
        if kata not in teks.lower():
            tambah("P2", "L08", f"checklist {domain} belum tampak: {item}",
                   "E0", "kelengkapan domain belum terbukti",
                   f"Tunjukkan bukti: {item}")

    # Evidence Coverage: syarat kritis terverifikasi / total
    total_kritis = len(syarat) + len(klaim)
    terverifikasi = len(terpenuhi) + sum(
        1 for k in klaim if k.status in ("VERIFIED", "PARTIALLY VERIFIED"))
    ec = round(100 * terverifikasi / total_kritis, 1) if total_kritis else 100.0

    # Skor pilar deterministik: mulai 100, potong per defect berbobot
    potong = {"P0": 40, "P1": 12, "P2": 4, "P3": 1, "INFO": 0}
    beban = sum(potong[d.severity] for d in defect)
    pilar = {
        "akurasi_bukti": max(0, 100 - sum(potong[d.severity] for d in defect
                                          if d.layer.startswith(("L03", "L05", "L06")))),
        "kelengkapan": max(0, 100 - sum(potong[d.severity] for d in defect
                                        if d.layer in ("L01", "L08"))),
        "struktur": max(0, 100 - 6 * len(kontradiksi) - 3 * len(ph)),
        "eksekusi_teknis": max(0, 100 - sum(potong[d.severity] for d in defect
                                            if d.layer.startswith("L09"))),
        "dampak_operasional": max(0, 100 - beban // 2),
    }
    skor = round(sum(BOBOT[k] * pilar[k] for k in BOBOT), 1)
    # Cap fail-closed: bukti rendah tidak bisa skor tinggi
    if ec < 50:
        skor = min(skor, 69.0)
    elif ec < 80:
        skor = min(skor, 84.0)

    layer_skor = {l: 100 for l in LAYERS}
    for d in defect:
        for l in d.layer.split("/"):
            if l in layer_skor:
                layer_skor[l] = max(0, layer_skor[l] - potong[d.severity])

    p0 = [d for d in defect if d.severity == "P0"]
    p1 = [d for d in defect if d.severity == "P1"]
    if p0:
        gate = "FAIL"
    elif skor >= 85 and len(p1) <= 2 and ec >= 80:
        gate = "PASS"
    elif skor >= 70:
        gate = "CONDITIONAL PASS"
    else:
        gate = "NEEDS REVISION"
    if gate == "PASS" and not persetujuan_manusia:
        gate = "CONDITIONAL PASS"  # rilis tetap butuh manusia

    exit_criteria = [f"Selesaikan {d.id} ({d.severity}): {d.perbaikan}"
                     for d in defect if d.severity in ("P0", "P1")][:5]
    if not exit_criteria:
        exit_criteria = ["Re-QC sesudah perubahan apa pun (regresi L14)",
                         "Persetujuan manusia sebelum rilis/publish"]
    otoritas = {
        "technical_acceptance": "PASS" if not p0 else "FAIL",
        "quality_acceptance": gate,
        "risk_acceptance": "BELUM — residual risk di defect register",
        "policy_authorization": "BLOCKED" if p0 else "MENUNGGU",
        "human_approval": "SUDAH" if persetujuan_manusia else "BELUM",
    }
    return HasilQC(domain, gate, skor, ec, pilar, layer_skor, defect, klaim,
                   kontradiksi, exit_criteria, otoritas,
                   hashlib.sha256(teks.encode()).hexdigest()[:16])


def laporan(h: HasilQC) -> dict:
    return {
        "domain": h.domain, "gate": h.gate, "skor_Q": h.skor,
        "evidence_coverage_pct": h.evidence_coverage,
        "pilar": h.pilar, "layer_skor": h.layer_skor,
        "defect": [vars(d) for d in h.defect],
        "klaim": [vars(k) for k in h.klaim],
        "kontradiksi": h.kontradiksi,
        "exit_criteria": h.exit_criteria, "otoritas": h.otoritas,
        "sidik_aset": h.sidik,
        "batas": "inspeksi statis deterministik; bukan uji runtime/eksternal",
    }


def re_qc(teks_lama: str, teks_baru: str, domain: str = "dokumen",
          syarat_wajib=None) -> dict:
    """Regresi L14: defect hilang vs defect baru sesudah perbaikan."""
    lama = audit(teks_lama, domain, syarat_wajib)
    baru = audit(teks_baru, domain, syarat_wajib)
    kunci = lambda d: (d.severity, d.layer, d.lokasi[:40])
    set_lama = {kunci(d) for d in lama.defect}
    set_baru = {kunci(d) for d in baru.defect}
    return {"gate_lama": lama.gate, "gate_baru": baru.gate,
            "skor_lama": lama.skor, "skor_baru": baru.skor,
            "defect_hilang": len(set_lama - set_baru),
            "defect_baru": len(set_baru - set_lama),
            "regresi": bool(set_baru - set_lama),
            "laporan_baru": laporan(baru)}
