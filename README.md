# RusaAi Business Intelligence MCP

MCP server untuk analisis bisnis, perencanaan strategis, evaluasi investasi,
analisis pasar, pengelolaan kinerja, perbaikan operasi, dan dukungan keputusan
eksekutif — dengan kalkulasi deterministik, bukti yang dapat ditelusuri, dan
persetujuan manusia untuk tindakan material.

Nama teknis: `rusaai-business-intelligence-mcp`

## Status

| Item | Status |
|---|---|
| PRD | v1.0.1 — [`docs/PRD_RusaAi_Business_Intelligence_MCP_v1.0.1.md`](docs/PRD_RusaAi_Business_Intelligence_MCP_v1.0.1.md) |
| QC dokumen | **25/25 PASS** (pemeriksaan statis dokumen, PRD §32) |
| Katalog tool | 42 tool unik — 12 P0 + 18 P1 + 12 P2 |
| Implementasi | 28 tool terpasang (12 BI P0 + 5 riset/RAG + 11 marketing/eksperimen/governance), 215/215 test lokal PASS (27 Des 2026) |
| Produksi | **Belum production-ready** — layak pilot terawasi; gerbang tersisa di [`docs/STATUS-PRODUKSI.md`](docs/STATUS-PRODUKSI.md) |

QC 100% PASS hanya berlaku untuk dokumen. Status itu tidak boleh dibaca
sebagai bukti server berjalan atau siap produksi.

## Posisi dalam ekosistem RusaAi

- **RusaAi Host/Orchestrator** — orkestrasi lintas-MCP, routing, dan policy.
- **Business MCP (repo ini)** — spesialis analisis bisnis dan keputusan;
  satu MCP server modular dengan domain internal terpisah.
- **Verity MCP** — MCP terpisah untuk verifikasi bukti, kualitas sumber, dan
  konsistensi klaim. Verity tidak mengambil alih analisis atau otorisasi.

Prinsip yang mengikat implementasi (PRD §3.2): business-led, evidence-first,
metric integrity, deterministic calculations, explainability, separation of
duties, human control, modular and replaceable, tenant isolation, dan
outcome over activity.

## Tool prioritas P0 (12)

`business_context_get` · `business_diagnose` · `business_model_analyze` ·
`strategic_environment_analyze` · `kpi_analyze` ·
`financial_performance_analyze` · `investment_npv_calculate` ·
`market_research_synthesize` · `operational_efficiency_analyze` ·
`risk_assess` · `investment_business_case_create` ·
`executive_decision_brief`

Matriks acceptance test per tool P0 ada di PRD §31. Urutan implementasi MVP
yang disarankan ada di PRD §27: fondasi tenant/identity/policy/audit dulu,
baru KPI catalog dan Calculation Engine, lalu tool analisis.

## Baseline protokol

- MCP specification `2026-07-28` (PRD §19, Lampiran C).
- Versi protokol dan SDK dikunci lewat keputusan arsitektur saat implementasi;
  PRD tidak mengunci bahasa pemrograman, database, atau vendor.

## Keputusan terbuka sebelum implementasi

Lihat PRD §30. Ringkasnya: organisasi pilot, sumber data pertama
(CSV/XLSX terkontrol + connector), warehouse yang sudah dimiliki organisasi,
semantic layer allowlist, refresh batch harian untuk MVP, IDR default,
Bahasa Indonesia default, dan kontrak Verity
(claim + evidence references + policy context → verification status + reasons
+ limitations).

## Lisensi

Repository ini dilisensikan di bawah **Apache License 2.0** — lihat
[`LICENSE`](LICENSE) dan [`NOTICE`](NOTICE).

## Menjalankan dan menguji secara lokal

Butuh Python 3.11+ dan OpenSSL CLI untuk rangkaian tes TLS. Dari root
checkout, jalankan `bash scripts/ci-local.sh` untuk compile, seluruh tes
dan pemindaian pola rahasia. `python3 scripts/rusaai_client_demo.py`
menjalankan proses MCP stdio dan menampilkan discover, daftar tool dan
tiga panggilan tanpa kredensial atau API eksternal.

Untuk smoke test HTTP loopback dengan bearer sintetis, jalankan
`python3 -m unittest discover -s tests -p test_http_server.py -v`.
Tes menjalankan server HTTP sebenarnya pada port sementara. Untuk
menjalankan entrypoint sendiri, gunakan `PYTHONPATH=src python3 -m
rusaai_bi_mcp.serve` dengan konfigurasi di [runbook](docs/RUNBOOK.md).
