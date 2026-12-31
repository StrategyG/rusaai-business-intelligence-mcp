# Audit Konsolidasi 76 Tool — 2027-01-01

Dasar: kritik Gemini Neon penalaran Tinggi + ChatGPT (surplus kode,
defisit cakupan blueprint 48 tool: 4 penuh, 22 sebagian, 22 celah).
Keputusan: bekukan tool baru, tidak menghapus tool aktif tanpa bukti
pemakaian, scoped loading per layar pilot.

## Ember audit

- **Pertahankan inti pilot (penopang 6 layar):** lihat
  `src/rusaai_bi_mcp/pilot_scopes.py` — gabungan unik ≤40 tool,
  5–8 tool per layar Dashboard/Produk/Sales Analytics/Marketing
  Center/AI Assistant/Activity & Integration.
- **Pertahankan Advanced:** sisa tool BI/eksperimen/riset/Sales S17
  tetap terdaftar, hanya tidak diekspos ke navigasi pilot.
- **Kandidat gabung:** `sales_performance_report` vs
  `financial_performance_analyze`; `reconcile_orders` vs
  `sales_order_reconcile`; `marketing_normalize_insights` vs
  `paid_ads_normalize`. Penggabungan menunggu bukti pemakaian pilot,
  bukan dilakukan sekarang.
- **Kandidat arsip:** tidak ada yang diarsipkan pada tahap ini;
  arsip tanpa data pemakaian berisiko menghapus fungsi yang dipakai.

## Kontrak

- Setiap tool scope pilot wajib terdaftar, skema objek tertutup
  (`additionalProperties: false`) — diuji `tests/test_pilot_scopes.py`.
- Layar tak dikenal ditolak, bukan fallback ke semua tool.
- Jembatan UI–MCP tetap read-only; write butuh persetujuan manusia.
