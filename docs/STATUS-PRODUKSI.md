# Status produksi — RusaAi Business Intelligence + Marketing MCP

Evaluasi lokal pada branch pilot-ops, baseline e40b2d6.
**Vonis: layak pilot terawasi, BELUM production-ready.** Dokumen ini
tidak boleh dibaca sebagai klaim siap produksi/jual.

## Skor gerbang

**10/13 = 76,92%** dengan bobot sama, menggunakan pengelompokan di bawah. Ini hitungan gerbang pilot, bukan probabilitas aman produksi. Bukti lokal baru memperkuat gerbang teknis tanpa menutup tiga gerbang eksternal.

- [x] 1. Suite regresi lokal, compile dan pemindaian pola rahasia.
- [x] 2. Registrasi 38 tool dan jalur HTTP lokal.
- [x] 3. Validasi input dan abstain saat bukti kurang.
- [x] 4. Auth, expiry dan scope teruji lokal.
- [x] 5. Isolasi tenant untuk snapshot, metadata hasil dan rencana eksperimen.
- [x] 6. Impor CSV/JSON sampai KPI dan finansial sintetis.
- [x] 7. Audit SQLite dengan verifikasi rantai hash.
- [x] 8. Backup/restore SQLite dan snapshot tenant ke direktori kosong.
- [x] 9. Burst HTTP lokal 120 request, 227,690 req/s, p95 25,982 ms, 0 error, probe 121 ditolak 429.
- [x] 10. Build Docker lokal UID 10001, healthz 200, Compose config dan nginx -t.
- [ ] 11. Hosting permanen, TLS tepercaya, monitoring, pemulihan dan review keamanan independen di lingkungan tujuan.
- [ ] 12. Pilot berbayar, minimal tiga pembayaran lunas dan dua aktif, rekonsiliasi data riil disetujui pemilik keuangan.
- [ ] 13. Lisensi komersial katalog terdokumentasi per sumber. Saat ini 0/37 VERIFIED_ALLOWED.

[Prosedur dan batas bukti](RUNBOOK.md#operasi-pilot) · [Onboarding seller](PILOT-SELLER.md)

## Rincian bukti

| Gerbang | Bukti |
|---|---|
| Test suite | 257/257 PASS lokal Python 3.12.14 (baseline e40b2d6 246/246) (`python -m unittest discover -s tests -v`) |
| CI lokal | `scripts/ci-local.sh` PASS (compileall + test + pindai pola rahasia) |
| Tool terpasang | 38 tool di source termasuk [10 analitik seller](../README.md#analitik-seller). Belum diverifikasi dengan data produksi atau di-deploy. |
| Auth | Bearer hash-only + expiry, tenant dari token, scope per tool `bi.read`/`research.read` deny-by-default, OAuth JWT RS256 + rotasi JWKS fail-closed + revocation |
| Transport | TLS langsung min 1.2, HTTP polos non-loopback ditolak, Origin/Host allowlist, batas body 1 MB, rate limit per tenant |
| Audit | SQLite hash-chain fail-closed, approval anti-replay tahan restart |
| Backup/restore | Uji backup/restore SQLite PASS (`tests/test_backup.py`) |
| Isolasi tenant | Lintas tenant ditolak (`cross_tenant_access_denied`) |
| Audit kripto internal 27 Des | Modulus RSA <2048 ditolak, token >8192 ditolak, header crit/typ dicek, iat masa depan + masa berlaku >24 jam ditolak, scope wildcard JWT dicabut, kunci JSON duplikat ditolak, validasi actor/expiry token statis; regresi di test_oauth_resource. Audit eksternal tetap BLOCKED |
| TLS | `validate_tls_certfile()` fail-closed kedaluwarsa saat startup; rencana produksi `docs/TLS-PRODUKSI.md`; sertifikat CA tetap BLOCKED |
| CI GitHub | `.github/workflows/ci.yml` mendefinisikan matriks Python 3.11–3.13. Status eksekusi mengikuti checks pada PR. |
| Pengerasan input 27 Des malam | Validasi ketat tool promosi (tipe/rentang/cap observasi 3660 hari, rasio habit 0..100, NaN ditolak), dispatcher tidak crash oleh handler rusak (internal_error tanpa bocor detail), output non-finite ditolak, kegagalan audit fail-closed terstruktur, JSON transport menolak NaN/Infinity + kunci duplikat; regresi `tests/test_mcp_hardening_20261227.py` (12 test) |
| Gerbang kejujuran | Tanpa evidence `needs_evidence`, SRM BLOCKED, compliance tidak pernah "legal", hak katalog 0/37 komersial |

## BLOCKED — butuh user / pihak eksternal

- Data bisnis nyata + semantik keuangan disetujui pemilik keuangan.
- Hak komersial katalog disertasi (0/37 VERIFIED_ALLOWED).
- Audit kripto OAuth eksternal; penghapusan jalur token statis.

- Sertifikat TLS produksi/ACME; VPS permanen (container gratis tidur idle).
- Pilot berbayar / validasi pasar (≥3 transfer lunas, ≥2 aktif memakai).
- Uji Compose end-to-end dengan sertifikat tepercaya, scan CVE image dan validasi kapasitas berkelanjutan belum dilakukan.

## Dilarang diklaim

Production-ready, konformansi MCP penuh, OAuth 2.1 compliant penuh,
audit immutable, disaster recovery, KPI data nyata, hak komersial
katalog, pendapatan.
