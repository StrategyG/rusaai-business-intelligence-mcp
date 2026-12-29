# Status produksi — RusaAi Business Intelligence + Marketing MCP

Diperbarui 27 Des 2026. Status per gerbang berbasis bukti test lokal.
**Vonis: layak pilot terawasi, BELUM production-ready.** Dokumen ini
tidak boleh dibaca sebagai klaim siap produksi/jual.

## Terbukti (PASS, lokal)

| Gerbang | Bukti |
|---|---|
| Test suite | 246/246 PASS lokal Python 3.12.14 (baseline e97ab5b 236/236) (`python -m unittest discover -s tests -v`) |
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
- CI GitHub hijau harus dibuktikan lewat checks untuk commit PR.
- Sertifikat TLS produksi/ACME; VPS permanen (container gratis tidur idle).
- Pilot berbayar / validasi pasar (≥3 transfer lunas, ≥2 aktif memakai).
- Docker build lokal NOT VERIFIED (daemon mati); image terbukti di SnapDeploy.

## Dilarang diklaim

Production-ready, konformansi MCP penuh, OAuth 2.1 compliant penuh,
audit immutable, disaster recovery, KPI data nyata, hak komersial
katalog, pendapatan.
