# Pembagian Tugas — Phase 0 Foundation

Tanggal: 25 Desember 2026
Repo: StrategyG/rusaai-business-intelligence-mcp (publik, Apache-2.0)
Acuan: PRD v1.0.1 §19 (arsitektur), §26 Phase 0, §27 prioritas MVP, §31 matriks P0

## Prinsip

- Python stdlib-only untuk fondasi (jalan di PC i5/RAM 8 GB, tanpa dependensi).
- Kontrak dulu, kode menyusul: modul antarpekerja hanya bertemu di antarmuka
  yang tertulis di dokumen ini.
- Tidak ada klaim patuh MCP `2026-07-28` sebelum ADR SDK/protokol dan uji
  protokol nyata. Skeleton JSON-RPC saat ini adalah adapter internal.
- QC dari disk oleh Muse; pendapat kedua ChatGPT sesudah QC (ringkasan umum).
- Merge ke `main` tetap atas persetujuan eksplisit pemilik.

## Pembagian

### Gemini Neon (penalaran Tinggi, web) — coding modul murni

- **G1 `calculation_engine`**: NPV deterministik sesuai Lampiran A PRD —
  validasi `len(cash_flows) == periods + 1`, currency ISO 4217 pola
  `^[A-Z]{3}$`, tolak NaN/Infinity/currency campuran/panjang salah,
  skenario, `formula_version`, calculation trace, warnings.
  Stdlib saja, tanpa I/O, disertai unit test.
- **G2 `context + policy + audit`**: `TenantContext` (tenant wajib, tanpa
  fallback tenant default), policy decision, approval token terikat
  actor+action+payload hash+scope+expiry+policy version, audit event
  hash-chain tamper-evident in-memory. Stdlib saja, disertai unit test
  termasuk negative test lintas tenant.

Hasil Gemini adalah masukan kode: diuji ulang, diperbaiki, dan diintegrasikan
Muse. Gemini tidak mengelola akun/repo dan tidak memutuskan merge.

### Muse — orkestrasi, skeleton, integrasi, QC

- Paket `src/rusaai_bi_mcp/`: errors, tool registry 12 P0 (nama, deskripsi,
  inputSchema, anotasi read-only), dispatcher JSON-RPC internal
  (`server/discover`, `tools/list`, `tools/call`), entrypoint stdio.
- Wiring tool pertama: `business_context_get` dan
  `investment_npv_calculate` di atas modul G1/G2.
- Integrasi hasil Gemini, unit/contract test, pindai rahasia, branch + PR draft.
- Laporan status PASS/FAIL/BLOCKED/NOT VERIFIED berbasis bukti disk.

### ChatGPT — pendapat kedua QC

- Kritik asumsi dan cari kegagalan sesudah QC disk Muse, ringkasan umum
  tanpa data pribadi/akun/kredensial. Masukan, bukan keputusan.

### Pemilik

- Persetujuan merge, keputusan open decisions PRD §30 (organisasi pilot,
  sumber data pertama, warehouse), dan uji pilot nyata.

## Exit gate slice ini

1. Registry memuat tepat 12 tool P0, urutan deterministik.
2. `investment_npv_calculate` lulus golden test + penolakan input invalid
   sesuai §31.
3. Konteks tenant invalid ditolak; tidak ada fallback tenant default.
4. Audit hash-chain terverifikasi; approval token kedaluwarsa/hash beda ditolak.
5. Seluruh test hijau dari disk; rahasia 0 temuan.
6. Status protokol MCP `2026-07-28` tetap NOT VERIFIED sampai ADR + uji nyata.

## Hasil slice pertama (25 Des 2026)

- Gemini Neon penalaran Tinggi menyelesaikan G1+G2 (4 file, belum dijalankan
  oleh Gemini); Muse mengintegrasikan dan menguji ulang dari disk.
- Pendapat kedua ChatGPT mode Berpikir: Phase 0 lulus terbatas, MVP/pilot
  BLOCKED. Kritik yang diterapkan: batas identitas tenant (argumen tenant
  bukan bukti hak akses, cross-tenant ditolak bila tenant terautentikasi
  ditetapkan server), ApprovalLedger anti-replay satu kali, ekspor/impor
  audit JSONL dengan verifikasi integritas, registry mata uang aplikasi
  (kode tak dikenal ditolak).
- Bukti: 40/40 test PASS lokal, smoke stdio, pindai rahasia 0.
- Berikutnya menurut kritik (belum dikerjakan): vertical slice satu sumber
  data + satu metrik, uji interoperabilitas MCP resmi lebih awal,
  persistensi approval/audit, Policy Engine nyata. Jangan menambah 10 tool
  P0 sebelum jalur itu terbukti.

## Vertical slice 1 sumber + 1 metrik (25 Des 2026)

- Gemini Neon: `semantic.py` (metrik revenue_net_monthly kpi-v1) +
  `data_quality.py`. Muse: `data_gateway.py` CSV terkontrol (isolasi
  tenant terautentikasi, anti-traversal/symlink, lineage SHA-256 atas
  snapshot byte yang sama dengan yang diparsing), wiring `kpi_analyze`,
  dataset contoh berlabel contoh.
- Bukti: end-to-end hitungan tangan Desember Rp4.000.000 net, reproduksibel.
- Kritik ChatGPT Berpikir: masih scaffolding, nilai BI NOT PROVEN,
  hardening sebelum ekspansi. Diterapkan: kolom opsional transaction_id +
  duplikat ID = quality fail (KPI ditahan), test symlink keluar direktori.
- Gerbang berikutnya (belum): autentikasi transport nyata, kontrak
  semantik refund disetujui pemilik keuangan, completeness/manifest
  sumber, CI + konformansi MCP resmi, pilot data nyata terekonsiliasi.

## Hardening CI + autentikasi transport (25 Des 2026)
- Gemini Neon: `auth.py` (TokenStore hash-only, compare_digest) + `rate_limit.py` (sliding window thread-safe) + test.
- Muse: `http_server.py` (Bearer wajib, tenant dari token, Origin allowlist, batas body 1MB, rate limit per tenant, healthz), `.github/workflows/ci.yml` (Python 3.11/3.12 + secret scan), `scripts/ci-local.sh`.
- Temuan uji integrasi: `kpi_analyze` semula mengabaikan argumen tenant yang berbeda (mengembalikan data tenant sendiri, aman tapi tidak konsisten); diperbaiki menjadi penolakan `cross_tenant_access_denied`, dan kode error PermissionError kini diteruskan apa adanya oleh dispatcher.
- Bukti: **93/93 test PASS** termasuk server HTTP nyata (tanpa token 401, token salah 401, token B minta tenant A ditolak, Origin asing 403, content-type salah 415).
- Batas: bukan klaim patuh Streamable HTTP MCP 2026-07-28; TLS/rotasi token deployment; run CI GitHub bergantung keberhasilan push workflow (scope token).
- Kritik ChatGPT Berpikir (09:39-09:41 WIB): PARTIAL HARDENING, BLOCKED FOR REAL-DATA PILOT; risiko TLS, isolasi lapisan data, siklus hidup token, audit in-memory, DoS. Diterapkan sekarang: expiry token + validasi Host allowlist (94/94 PASS). Urutan disarankan peninjau: prasyarat keamanan -> persistensi audit -> konformansi protokol -> pilot data nyata.

## Persistensi audit + approval (25 Des 2026)
- Gemini Neon: `persistent_store.py` (PersistentAuditLog hash-chain SQLite WAL/FULL, payload hanya hash; PersistentApprovalLedger anti-replay hash-only) + test tahan-restart/manipulasi.
- Muse: audit hook fail-closed di dispatcher, wiring tenant+actor dari token HTTP, test wiring.
- Bukti: **105/105 test PASS**.
- Batas: SQLite satu node, tanpa backup/retensi/anchor eksternal; belum ada tool tulis yang memakai approval.
- Kritik ChatGPT Berpikir: HOLD pilot/produksi; risiko anchor eksternal, SQLite SPOF/backup, approval belum end-to-end, TLS, konformansi. Urutan saran: konformansi protokol -> TLS/deployment+restore -> tool tulis ber-approval staging -> pilot data nyata.

## Konformansi protokol MCP 2026-07-28 (25 Des 2026)
- Sumber: dokumentasi SDK resmi modelcontextprotocol.io (stateless, server/discover, _meta per request, header routing, resultType, ttlMs/cacheScope, isError).
- Gemini Neon: `protocol.py` validator envelope+header (error -32020/-32022/-32602) + 14 test.
- Muse: bentuk hasil dispatcher 2026-07-28, penegakan envelope/header di HTTP, `scripts/conformance_sdk_client.py`.
- Bukti: **120/120 test PASS**; klien **MCP Python SDK resmi 2.4.1** discover + list_tools (12) + call_tool kpi_analyze Rp4.000.000 = **CONFORMANCE PASS** terhadap server HTTP repo ini.
- Batas: bukan suite konformansi resmi penuh; resources/prompts/subscriptions/MRTR belum; OAuth 2.1 belum (Bearer statis); TLS belum.
- Kritik ChatGPT Berpikir: PARTIAL PASS konformansi, lanjut bersyarat read-only terbatas; urutan TLS/deployment -> OAuth 2.1 -> pilot data read-only -> tool tulis ber-approval.

## TLS + deployment hardening (25 Des 2026)
- Gemini Neon: `backup.py` backup/restore SQLite terverifikasi integrity + rotasi + test.
- Muse: TLS langsung min 1.2, HTTP polos non-loopback ditolak, `serve.py` env config token hash-only, Dockerfile non-root+healthcheck, test HTTPS nyata.
- Bukti: **129/129 test PASS**. Docker build belum diuji bila docker tidak tersedia di lingkungan ini (dicatat apa adanya).
- Batas: sertifikat produksi/ACME, OAuth 2.1, anchor audit eksternal belum.
