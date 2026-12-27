# Status produksi — RusaAi Business Intelligence + Marketing MCP

Diperbarui 27 Des 2026. Status per gerbang berbasis bukti test lokal.
**Vonis: layak pilot terawasi, BELUM production-ready.** Dokumen ini
tidak boleh dibaca sebagai klaim siap produksi/jual.

## Terbukti (PASS, lokal)

| Gerbang | Bukti |
|---|---|
| Test suite | 215/215 PASS (`python3 -m unittest discover -s tests`) |
| CI lokal | `scripts/ci-local.sh` PASS (compileall + test + pindai pola rahasia) |
| Tool terpasang | 28 tool (12 BI P0 + 5 riset/RAG + 11 marketing/eksperimen/governance) |
| Auth | Bearer hash-only + expiry, tenant dari token, scope per tool `bi.read`/`research.read` deny-by-default, OAuth JWT RS256 + rotasi JWKS fail-closed + revocation |
| Transport | TLS langsung min 1.2, HTTP polos non-loopback ditolak, Origin/Host allowlist, batas body 1 MB, rate limit per tenant |
| Audit | SQLite hash-chain fail-closed, approval anti-replay tahan restart |
| Backup/restore | Uji backup/restore SQLite PASS (`tests/test_backup.py`) |
| Isolasi tenant | Lintas tenant ditolak (`cross_tenant_access_denied`) |
| Gerbang kejujuran | Tanpa evidence `needs_evidence`, SRM BLOCKED, compliance tidak pernah "legal", hak katalog 0/37 komersial |

## BLOCKED — butuh user / pihak eksternal

- Data bisnis nyata + semantik keuangan disetujui pemilik keuangan.
- Hak komersial katalog disertasi (0/37 VERIFIED_ALLOWED).
- Audit kripto OAuth eksternal; penghapusan jalur token statis.
- CI GitHub aktif (token scope workflow / aktivasi manual).
- Sertifikat TLS produksi/ACME; VPS permanen (container gratis tidur idle).
- Pilot berbayar / validasi pasar (≥3 transfer lunas, ≥2 aktif memakai).
- Docker build lokal NOT VERIFIED (daemon mati); image terbukti di SnapDeploy.

## Dilarang diklaim

Production-ready, konformansi MCP penuh, OAuth 2.1 compliant penuh,
audit immutable, disaster recovery, KPI data nyata, hak komersial
katalog, pendapatan.
