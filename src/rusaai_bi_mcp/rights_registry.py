"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Registry hak cipta dan izin pemanfaatan per item disertasi.

Modul ini menyediakan parser catatan hak berbasis aturan fail-closed
serta kelas registri untuk mengindeks, meringkas, dan menyaring kandidat
disertasi yang terverifikasi boleh dimanfaatkan secara komersial.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Final

STATUS_VERIFIED_ALLOWED: Final[str] = "VERIFIED_ALLOWED"
STATUS_RESTRICTED: Final[str] = "RESTRICTED"
STATUS_UNKNOWN: Final[str] = "UNKNOWN"

_ALL_STATUSES: Final[tuple[str, ...]] = (
    STATUS_VERIFIED_ALLOWED,
    STATUS_RESTRICTED,
    STATUS_UNKNOWN,
)

_RE_CC_BY_NC_ND: Final[re.Pattern[str]] = re.compile(
    r"\bcc[\s\-]+by[\s\-]+nc[\s\-]+nd\b",
    re.IGNORECASE,
)
_RE_CC_BY_NC: Final[re.Pattern[str]] = re.compile(
    r"\bcc[\s\-]+by[\s\-]+nc\b",
    re.IGNORECASE,
)
_RE_CC_BY_ONLY: Final[re.Pattern[str]] = re.compile(
    r"\bcc[\s\-]+by\b(?![\s\-]+(?:nc|nd|sa)\b)",
    re.IGNORECASE,
)
_RE_ANY_CC: Final[re.Pattern[str]] = re.compile(
    r"\bcc[\s\-]+(?:by|zero|0)\b|\bcreative\s+commons\b",
    re.IGNORECASE,
)
_RE_NON_COMMERCIAL: Final[re.Pattern[str]] = re.compile(
    r"\bnon[\s\-]?commercial\b",
    re.IGNORECASE,
)


def parse_rights_note(note: str) -> dict[str, Any]:
    """Mengurai teks catatan hak disertasi menjadi struktur izin terstandar.

    Deteksi dilakukan secara case-insensitive dengan pendekatan fail-closed:
    jika lisensi tidak dikenali secara eksplisit, seluruh izin disetel ``False``
    dengan status ``UNKNOWN``.

    Args:
        note: Teks catatan hak cipta atau lisensi dari metadata disertasi.

    Returns:
        Kamus hasil evaluasi hak berisi ``license_id``, flag izin
        (``commercial_allowed``, ``derivative_allowed``, ``indexing_allowed``,
        ``fulltext_storage_allowed``, ``attribution_required``), ``status``,
        serta teks ``rights_note`` asli.
    """
    raw_note = note if isinstance(note, str) else ""

    license_id: str | None = None
    commercial_allowed = False
    derivative_allowed = False
    indexing_allowed = False
    fulltext_storage_allowed = False
    status = STATUS_UNKNOWN

    if _RE_CC_BY_NC_ND.search(raw_note):
        license_id = "CC-BY-NC-ND"
        commercial_allowed = False
        derivative_allowed = False
        indexing_allowed = False
        fulltext_storage_allowed = False
        status = STATUS_RESTRICTED
    elif _RE_CC_BY_NC.search(raw_note):
        license_id = "CC-BY-NC"
        commercial_allowed = False
        derivative_allowed = True
        indexing_allowed = False
        fulltext_storage_allowed = False
        status = STATUS_RESTRICTED
    elif _RE_CC_BY_ONLY.search(raw_note):
        license_id = "CC-BY"
        commercial_allowed = True
        derivative_allowed = True
        indexing_allowed = True
        fulltext_storage_allowed = True
        status = STATUS_VERIFIED_ALLOWED
    elif _RE_NON_COMMERCIAL.search(raw_note) and not _RE_ANY_CC.search(raw_note):
        license_id = None
        commercial_allowed = False
        derivative_allowed = False
        indexing_allowed = False
        fulltext_storage_allowed = False
        status = STATUS_RESTRICTED

    return {
        "license_id": license_id,
        "commercial_allowed": commercial_allowed,
        "derivative_allowed": derivative_allowed,
        "indexing_allowed": indexing_allowed,
        "fulltext_storage_allowed": fulltext_storage_allowed,
        "attribution_required": license_id is not None,
        "status": status,
        "rights_note": raw_note,
    }


class RightsRegistry:
    """Registri hak per item disertasi dari sekumpulan rekaman katalog.

    Setiap rekaman diharapkan berupa mapping dengan kunci ``id`` dan
    ``rights_note``.
    """

    def __init__(self, records: Iterable[Mapping[str, Any]]) -> None:
        """Menginisialisasi registri dari daftar rekaman katalog disertasi.

        Args:
            records: Iterable berisi mapping dengan kunci wajib ``id`` dan
                kunci opsional ``rights_note`` (default string kosong jika
                tidak tersedia atau bernilai ``None``).

        Raises:
            ValueError: Jika ada rekaman yang tidak memiliki ``id`` yang valid.
        """
        self._entries: dict[str, dict[str, Any]] = {}

        for record in records:
            raw_id = record.get("id")
            if raw_id is None or not str(raw_id).strip():
                raise ValueError("Setiap rekaman katalog wajib memiliki 'id' non-kosong.")

            dissertation_id = str(raw_id)
            raw_note = record.get("rights_note")
            note = raw_note if isinstance(raw_note, str) else ""

            parsed = parse_rights_note(note)
            parsed["dissertation_id"] = dissertation_id
            self._entries[dissertation_id] = parsed

    def get(self, dissertation_id: str) -> dict[str, Any] | None:
        """Mengambil hasil evaluasi hak untuk satu ID disertasi.

        Args:
            dissertation_id: Pengenal unik disertasi.

        Returns:
            Salinan kamus hasil parse beserta ``dissertation_id``, atau
            ``None`` jika ID tidak ditemukan di registri.
        """
        entry = self._entries.get(dissertation_id)
        if entry is None:
            return None
        return dict(entry)

    def summary(self) -> dict[str, Any]:
        """Menghasilkan ringkasan jumlah dan daftar ID disertasi per status.

        Returns:
            Kamus berisi ``total``, ``counts`` (jumlah per status), dan
            ``ids_by_status`` (daftar ID per status).
        """
        ids_by_status: dict[str, list[str]] = {
            status: [] for status in _ALL_STATUSES
        }

        for dissertation_id, entry in self._entries.items():
            status = entry["status"]
            ids_by_status.setdefault(status, []).append(dissertation_id)

        counts: dict[str, int] = {
            status: len(ids) for status, ids in ids_by_status.items()
        }

        return {
            "total": len(self._entries),
            "counts": counts,
            "ids_by_status": ids_by_status,
        }

    def commercial_candidates(self) -> list[str]:
        """Mengembalikan daftar ID disertasi berstatus ``VERIFIED_ALLOWED``.

        Returns:
            Daftar ``dissertation_id`` yang lolos verifikasi izin komersial.
        """
        return [
            dissertation_id
            for dissertation_id, entry in self._entries.items()
            if entry["status"] == STATUS_VERIFIED_ALLOWED
        ]

# --- Perbaikan debat 25 Des: rights berbasis bukti, bukan label ---
# Metadata/URL/status katalog bukan bukti izin. Bukti kurang/konflik/
# kedaluwarsa/cakupan tidak cocok -> UNKNOWN/QUARANTINED, bukan CLEARED.
STATUS_QUARANTINED: Final[str] = "QUARANTINED"


def assess_rights(record: Mapping[str, Any], *, penggunaan: str,
                  hari_ini: str | None = None) -> dict[str, Any]:
    """Nilai hak untuk satu jenis penggunaan dari bukti tercatat.

    record wajib memuat bukti izin: rights_evidence (sumber bukti),
    rights_scope (cakupan: abstract/fulltext/metadata), rights_uses
    (daftar jenis penggunaan diizinkan), rights_valid_until (ISO date
    atau None), rights_checked_at (tanggal periksa), rights_conflict
    (True bila sumber bertentangan). Kurang satu -> UNKNOWN; konflik
    atau kedaluwarsa -> QUARANTINED. Tidak pernah CLEARED dari label.
    """
    from datetime import date as _date

    hari = hari_ini or _date.today().isoformat()
    parsed = parse_rights_note(str(record.get("rights_note") or ""))
    bukti = record.get("rights_evidence")
    cakupan = record.get("rights_scope")
    uses = record.get("rights_uses")
    berlaku = record.get("rights_valid_until")
    diperiksa = record.get("rights_checked_at")
    hasil = {
        "dissertation_id": str(record.get("id") or ""),
        "penggunaan": penggunaan,
        "license_id": parsed["license_id"],
        "rights_evidence": bukti, "rights_scope": cakupan,
        "rights_uses": uses, "rights_valid_until": berlaku,
        "rights_checked_at": diperiksa,
        "status": STATUS_UNKNOWN, "alasan": "",
    }
    if record.get("rights_conflict"):
        hasil.update(status=STATUS_QUARANTINED,
                     alasan="sumber rights bertentangan: karantina")
        return hasil
    if berlaku and str(berlaku) < hari:
        hasil.update(status=STATUS_QUARANTINED,
                     alasan="izin kedaluwarsa %s" % berlaku)
        return hasil
    if not bukti or not cakupan or not diperiksa or not isinstance(uses, (list, tuple)):
        hasil["alasan"] = ("bukti/cakupan/jenis penggunaan/tanggal periksa "
                           "tidak lengkap: UNKNOWN, bukan izin")
        return hasil
    if penggunaan not in uses:
        hasil["alasan"] = ("penggunaan %r di luar cakupan izin %r "
                           "(mis. lisensi abstrak != full-text komersial)"
                           % (penggunaan, list(uses)))
        return hasil
    if penggunaan in ("commercial_use", "commercial") and not parsed["commercial_allowed"]:
        hasil.update(status=STATUS_RESTRICTED,
                     alasan="lisensi melarang penggunaan komersial")
        return hasil
    if parsed["status"] == STATUS_UNKNOWN:
        hasil["alasan"] = "lisensi tidak dikenali: UNKNOWN"
        return hasil
    hasil.update(status=STATUS_VERIFIED_ALLOWED,
                 alasan="bukti+cukupan+penggunaan+masa berlaku lengkap")
    return hasil
