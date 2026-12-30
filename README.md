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
| Katalog rancangan | 68 tool dalam rancangan, bukan jumlah fitur aktif. PRD awal mencatat 42. |
| Implementasi | 58 tool terdaftar (38 sebelumnya + 20 [S17 Sales & CRM](docs/S17.md) baru, belum pilot) |
| Produksi | **10/13 gerbang (76,92%). Belum production-ready** — layak pilot terawasi di luar S17; gerbang tersisa di [`docs/STATUS-PRODUKSI.md`](docs/STATUS-PRODUKSI.md) |

QC 100% PASS hanya berlaku untuk dokumen. Status itu tidak boleh dibaca
sebagai bukti server berjalan atau siap produksi.

## Pilot seller

Mulai dari [panduan satu halaman](docs/PILOT-SELLER.md) dan [runbook operator](docs/RUNBOOK.md#operasi-pilot). Impor CSV/JSON terpisah dari MCP. Gunakan `seller.csv` untuk KPI dan finansial tenant terautentikasi. Periode tanpa baris menghasilkan `needs_evidence`. Periksa laporan penolakan sebelum memakai snapshot.

Benchmark lokal HTTP dengan audit SQLite menghasilkan 227,690 req/s pada burst 120 permintaan, p95 25,982 ms, 0 error. Batas 120/60 detik per tenant per proses. Image non-root dan konfigurasi Nginx diuji lokal. Belum ada bukti hosting permanen, pilot berbayar atau hak komersial katalog.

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

## Analitik seller

Sepuluh tool read-only menghitung input panggilan saja. Gunakan integer JSON 0–10¹² (uang dalam satuan yang sama), maksimal 1.000 elemen per array. Lihat inputSchema lewat tools/list untuk batas khusus. Field hilang atau sampel kurang menghasilkan `needs_evidence`. Tipe salah, field asing, dan nilai di luar batas menghasilkan `invalid_params`. Jangan kirim identitas pembeli. Rasio dalam 0–1 kecuali skor churn. Urutan hasil mengikuti input kanal atau skenario.

| Tool | Data dan interpretasi |
|---|---|
| cohort_retention_analyze | cohorts berisi size dan returning (pembeli unik per bulan mulai bulan 1). Potong ekor yang belum teramati. Penyebut hanya cohort yang sudah mencapai bulan itu. |
| customer_lifetime_value_estimate | Minimal 2 customers aktif sepanjang observed_months. (revenue − variable_cost) per pelanggan per bulan × lifetime_months asumsi − cac per pelanggan. Tanpa diskonto. |
| price_elasticity_estimate | observations minimal 4 periode sebanding, 3 price berbeda, units positif. Slope regresi log unit pada log harga dapat terpengaruh promo dan stok. |
| churn_risk_score | Persentase dari minimal 5 gaps_days yang lebih pendek dari days_since_order. Indikator keterlambatan, bukan probabilitas churn. |
| inventory_demand_forecast | daily_units berurutan sampai kemarin minimal 14 hari. Rata-rata per hari dalam minggu selama lead_days (1–365), dibulatkan ke atas lalu dikurangi on_hand dan in_transit yang tiba tepat waktu. Tanpa safety stock. |
| ad_budget_allocate | Minimal 2 channels. Alokasikan budget menurut contribution_before_ads/spend menurun hingga cap tiap kanal. Rasio ≤1 dilewati. Asumsi imbal hasil konstan, seri mengikuti urutan input. |
| funnel_attribution_analyze | Minimal 2 channels berkunjungan dan 1 konversi total. Sesi last-touch eksklusif visits ≥ carts ≥ orders. Pangsa pesanan deskriptif, checkout_rate null bila carts nol. |
| sales_anomaly_detect | current dibanding history minimal 7 periode sebanding. Nilai absolut modified z >3,5 ditandai. MAD nol perlu bukti tambahan. |
| scenario_monte_carlo_simulate | Bootstrap 2.000 kali seed 42 dari minimal 14 daily_units bervariasi, days 1–90. Laba = unit × (price − unit_cost) − fixed_cost seluruh horizon. Hari dianggap independen, risiko musiman bisa bias. |
| break_even_sensitivity_analyze | Minimal 2 scenarios berbeda. Unit impas = pembulatan ke atas fixed_cost dibagi margin price − unit_cost. Null jika biaya tetap positif tak tertutup. |

Contoh `inventory_demand_forecast` dengan input berikut menghasilkan lead_demand 10 dan order_units 5.

```json
{"daily_units":[1,2,3,4,5,6,7,8,9,10,11,12,13,14],"lead_days":2,"on_hand":3,"in_transit":2}
```

### Kill-switch HTTP Growth OS

Set `RUSA_BI_PILOT_READ_ONLY=1` sebelum startup untuk menonaktifkan
`POST /growth-os/upload` meski kebijakan mengizinkan write. Dataset
yang sudah ada dapat dibaca sesuai scope dan status kill-switch.
Server membaca env saat dibuat. Nilai kosong, `0`, `false`, `no`,
dan `off` mematikan mode ini. Nilai lain mengaktifkannya.

`make_server(kill_switch=manager, kill_switch_audit=callback, ...)`
mendukung kebijakan dan audit dari host Python. Kunci global adalah
`*`, tenant berasal dari bearer token, connector adalah `growth-os`,
dan tool adalah `dataset` atau `upload`. Status disabled di lapisan
mana pun menolak. Upload memerlukan status enabled eksplisit di
semua lapisan. Entrypoint CLI mulai tanpa status eksplisit sehingga
upload ditolak sejak startup. Status manager bersifat in-memory.
Callback audit menerima keputusan termasuk penolakan mode pilot.
Default mencatat operasi, keputusan, serta alasan tanpa token atau
payload. Kegagalan evaluasi atau audit menghasilkan HTTP 503.

### Verifikasi PostgreSQL 16 Growth OS

Job CI `postgres-rls` memakai database PostgreSQL 16 sementara. Untuk
mengulang dengan database uji kosong, atur koneksi `psql` ke database
tersebut. Jalankan migrasi dua kali, lalu jalankan fixture integrasi.

```sh
psql -X -v ON_ERROR_STOP=1 -f db/growth_os_pg16.sql
psql -X -v ON_ERROR_STOP=1 -f db/growth_os_pg16.sql
psql -X -v ON_ERROR_STOP=1 -f tests/sql/growth_os_rls.sql
```

Jalankan migrasi dengan identitas administrasi terpisah. Login runtime
mewarisi role `growth_os_app` dan tidak boleh menjadi owner tabel,
superuser, memiliki `BYPASSRLS`, atau mewarisi hak administratif.
Untuk setiap transaksi, ambil tenant dari identitas terautentikasi,
jalankan `SELECT set_config('app.tenant_id', <parameter tenant>, true)`
dengan parameter terikat, lalu jalankan query pada koneksi yang sama.
Commit atau rollback sebelum koneksi dikembalikan ke pool. RLS
mempercayai nilai tersebut, sehingga akses SQL langsung dengan
identitas runtime harus terbatas pada aplikasi.

### Penyimpanan PostgreSQL opsional untuk HTTP

Set `RUSA_BI_PG_DSN` saat startup dengan login terbatas yang mewarisi
`growth_os_app` dan provision tenant di `growth_tenants`. Terapkan
migrasi terlebih dahulu, termasuk kolom payload baru. Pasang driver
opsional dengan `python -m pip install 'psycopg[binary]>=3.2,<4'`.
Tanpa DSN, endpoint tetap menggunakan file CSV lokal. File lokal
tidak disalin otomatis. Dengan DSN dan tanpa driver, startup menolak
dengan pesan eksplisit. Galat PostgreSQL menghasilkan HTTP 503 tanpa
menampilkan DSN atau berpindah ke CSV.

Upload tetap melalui scope, kill-switch dan sanitasi CSV yang sama.
Payload tersanitasi disimpan pada `growth_datasets`. Metadata lama
tanpa payload menghasilkan daftar kosong. Server menggunakan satu
koneksi PostgreSQL di bawah lock, menyetel tenant dari token dengan
`set_config(..., true)`, lalu commit atau rollback per request.
Koneksi bermasalah dibuang dan koneksi aktif ditutup saat server
ditutup. Job `postgres-rls` menguji SQL dan HTTP dengan login terbatas
pada PostgreSQL 16 sementara.

### Pilot lokal read-only

Jalankan HTTP dengan `RUSA_BI_PILOT_READ_ONLY=1 PYTHONPATH=src python3 -m rusaai_bi_mcp.serve`
dan file token lokal seperti di runbook. Untuk MCP stdio, gunakan
`RUSA_BI_PILOT_READ_ONLY=1 PYTHONPATH=src python3 -m rusaai_bi_mcp`.
HTTP menolak upload dengan `403 pilot_read_only`. Dispatcher menolak
tool bertanda non-read-only dengan `isError=true` dan kode
`pilot_read_only`, termasuk Sales write, registrasi plan, dan cek
evaluasi yang mencatat *look*. Parameter dan header tidak mengubah
mode yang ditetapkan saat startup.

Server menonaktifkan penambahan entri audit SQLite untuk MCP
dalam mode ini. Pembacaan Sales membuka database SQLite yang sudah
diprovisikan dengan `mode=ro`, tanpa migrasi maupun append audit Sales.
Log operasional HTTP tetap tersedia. Reproduksi fixture lokal dengan
`PYTHONPATH=src python3 -m unittest discover -s tests -p test_pilot_read_only.py -v`.
Tes memakai server HTTP loopback `make_server`, dispatcher dan
entrypoint MCP stdio. Verifikasi lokal memakai Debian 13 dan Python
3.12.14, dengan PostgreSQL 16 untuk varian database. Hasil ini berlaku
untuk pilot lokal dengan fixture dan tidak menilai lingkungan target.
