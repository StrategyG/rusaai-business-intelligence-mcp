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
| Implementasi | 76 tool terdaftar, termasuk 5 tool Paid Ads lokal dan 7 tool S01–S16 |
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

### Integrasi marketing lokal melalui MCP

Keempat tool ini read-only dan dapat dipanggil dalam mode pilot read-only.
Gunakan objek contoh di bawah sebagai `params.arguments` pada `tools/call`.
Input berasal dari pengguna dan diproses di memori. Tidak ada token platform,
scraping, koneksi API, penyimpanan input oleh tool, atau inferensi LLM.
Pemetaan ini adalah kontrak input yang dapat diadaptasi dari laporan pengguna.
Nama kolom dan definisi metrik pada ekspor platform dapat berbeda.
Jika audit MCP diaktifkan di luar mode pilot read-only, konfigurasi audit
server yang sudah ada tetap berlaku. Gunakan data agregat tanpa PII.

**`marketing_normalize_insights`** menerima `platform` dan tepat satu dari
`rows` (array objek) atau `csv` (teks CSV dengan header). Maksimal 1.000
baris dan 500.000 karakter CSV. Contoh minimal.

```json
{"platform":"meta","rows":[{"date_start":"2026-12-01","impressions":1000,"clicks":20}]}
```

| Platform | Alias input → field output |
|---|---|
| Meta | `date_start → date`, `account_currency → currency`, `purchase_value → revenue` |
| YouTube | `day → date`, `channel_id → account_id`, `video_id → ad_id`, `thumbnail_impressions → impressions`, `thumbnail_clicks → clicks`, `ad_cost → spend`, `estimated_revenue → revenue` |
| TikTok | `stat_time_day → date`, `advertiser_id → account_id`, `cost → spend`, `conversion → conversions`, `purchase_value → revenue` |
| Shopee | `report_date → date`, `shop_id → account_id`, `product_ad_id → ad_id`, `expense → spend`, `orders → conversions`, `gmv → revenue` |

Nama field output juga dapat dipakai sebagai input. Setiap baris hasil
memuat `platform`, `account_id`, `campaign_id`, `ad_id`, `date`,
`impressions`, `clicks`, `spend`, `conversions`, `revenue`,
`currency`, `frequency`, dan lima field `utm_*`. Jumlah harus integer
nonnegatif. Nilai desimal nonnegatif sampai 10¹² dengan maksimal enam
digit desimal diterima sebagai angka atau string. Biaya, revenue, dan
frequency keluar sebagai string desimal. Field yang hilang bernilai
`null` dan dicantumkan di `missing`. Nilai rusak dan alias bertentangan
masuk `invalid` atau `conflicts`. Baris berstatus `needs_evidence` jika
tanggal harian ISO, impressions, atau clicks hilang, jika angka biaya
atau revenue tidak memiliki kode mata uang tiga huruf, atau jika
terdapat data rusak/konflik. Metadata opsional yang tidak tersedia
tetap ditandai tanpa memblokir baris. GMV, nilai pembelian, dan
estimasi revenue mempertahankan definisi sumber masing-masing.
Views tidak dipakai sebagai pengganti impressions atau clicks, dan
mata uang tidak dikonversi.

**`marketing_audit_utm`** menerima `rows` dan menghasilkan `utm`,
`missing`, serta `issues` per baris. Contoh.

```json
{"rows":[{"link_id":"launch-1","utm_source":"meta","utm_medium":"paid-social","utm_campaign":"paid-social-launch"}]}
```

`source`, `medium`, dan `campaign` wajib. `term` dan `content`
opsional, tetapi nilai kosong yang dikirim ditandai. Normalisasi
menggunakan huruf kecil, trim, dan mengganti rentetan spasi dengan
tanda hubung. Perubahan casing/spasi tetap dicatat sebagai isu.
Slug harus terdiri dari token ASCII alfanumerik yang bisa dipisah
tanda hubung atau garis bawah, dengan panjang maksimal 80 karakter.
Medium yang diizinkan adalah `paid-social`, `organic-social`,
`marketplace`, `email`, dan `cpc`. Meta, YouTube, dan TikTok
menerima dua medium sosial atau `cpc`. Shopee menerima
`marketplace` atau `cpc`. Campaign wajib berawalan
`<medium>-` diikuti nama campaign. `link_id` yang sama dengan UTM
ternormalisasi berbeda ditandai pada semua baris terkait. Nilai
wajib yang hilang menghasilkan `needs_evidence`. Pelanggaran pada
data yang cukup menghasilkan `invalid`.

**`marketing_detect_creative_fatigue`** menerima `rows` harian
dengan `creative_id` atau `ad_id`. Gunakan satu ID unik per creative,
scope platform/akun/kampanye yang konsisten, dan satu baris per hari.
Contoh.

```json
{"rows":[{"ad_id":"a","date":"2026-12-01","impressions":1000,"clicks":100},{"ad_id":"a","date":"2026-12-02","impressions":1000,"clicks":80}]}
```

Dua observasi terbaru harus berurutan dan masing-masing memiliki
minimal 1.000 impressions. Sinyal muncul bila CTR (clicks dibagi
impressions) turun ≥20%, atau frequency, CPM (spend per 1.000
impressions), atau CPC (spend per click) naik ≥20% relatif terhadap
hari pertama. CPM/CPC memerlukan mata uang yang sama pada kedua hari.
Metrik dengan denominator tidak valid atau baseline nol tidak
dibandingkan. Output per creative memuat tanggal, volume,
nilai sebelum/sesudah, perubahan relatif, ambang dan indikator
per metrik, serta alasan metrik yang tidak dapat dibandingkan.
Hasil `needs_evidence` diberikan jika tidak ada metrik yang bisa
dibandingkan, atau jika observasi tidak memenuhi syarat. Sinyal
ini bersifat deskriptif dan tidak membuktikan penyebab.

**`marketing_calculate_cac_ltv_payback`** menerima total spend
akuisisi, jumlah pelanggan baru terverifikasi, mata uang, dan
revenue serta margin kontribusi aktual untuk setiap bulan dalam
horizon kohort yang sama. Contoh.

```json
{"spend":"120","new_customers":4,"currency":"IDR","horizon_months":2,"months":[{"month":1,"revenue":"100","contribution_margin_rate":"0.5"},{"month":2,"revenue":"160","contribution_margin_rate":"0.5"}]}
```

CAC = spend ÷ pelanggan baru. LTV kontribusi teramati = jumlah
(revenue bulanan × margin kontribusi 0..1) ÷ pelanggan baru.
Payback adalah bulan pertama ketika kontribusi kumulatif menutup
spend, bulan 0 untuk spend nol, atau `null` bila belum tercapai
dalam horizon yang diberikan. Hasil contoh adalah CAC `30.000000`,
LTV `32.500000` dan payback bulan 2. Horizon 1–120 bulan harus lengkap,
termasuk bulan yang teramati dengan revenue nol. Conversions umum
tidak diasumsikan sebagai pelanggan baru. Tidak ada ekstrapolasi
retensi. Bukti tidak cukup menghasilkan `needs_evidence` dengan
`missing_or_invalid`, tanpa mengeluarkan angka perkiraan.

### Paid Ads lokal

Lima tool berikut memakai input pengguna di memori dan tersedia dalam
`RUSA_BI_PILOT_READ_ONLY=1`. Gunakan contoh JSON sebagai
`params.arguments` pada `tools/call`. Modul ini tidak membutuhkan token,
tidak mengambil data dari platform melalui API atau scraping, serta tidak
membuat, mengaktifkan, atau membelanjakan anggaran kampanye. Gunakan data
agregat tanpa PII. Konfigurasi audit MCP yang sudah ada tetap berlaku.

**`paid_ads_normalize`** menerima `platform` dan tepat satu dari `rows`
(array objek) atau `csv` (teks dengan header). Batasnya 1.000 baris atau
500.000 karakter CSV. Contoh.

```json
{"platform":"google","rows":[{"campaign.id":"c1","ad_group.id":"g1","segments.date":"2026-12-01","metrics.impressions":1000,"metrics.clicks":50,"metrics.cost_micros":"20000000","customer.currency_code":"USD"}]}
```

Setiap baris output memuat `platform`, `campaign_id/name`,
`ad_set_id/name`, `ad_id/name` (masing-masing ID dan nama adalah dua field),
`status`, `date`, `impressions`, `clicks`, `spend`, `conversions`,
`revenue`, dan `currency`. Nama kanonis juga diterima sebagai input.
Tabel ini mendefinisikan alias untuk fixture atau laporan yang disesuaikan
pengguna. Nama kolom dan definisi atribusi pada ekspor asli dapat berbeda.

| `platform` | Alias input → field kanonis |
|---|---|
| `meta` | `date_start → date`, `adset_id/name → ad_set_id/name`, `effective_status → status`, `purchase_value → revenue`, `account_currency → currency` |
| `google` | `segments.date → date`, `campaign.id/name → campaign_id/name`, `ad_group.id/name → ad_set_id/name`, `ad_group_ad.ad.id/name → ad_id/name`, `ad_group_ad.status → status`, `metrics.impressions/clicks/conversions → impressions/clicks/conversions`, `metrics.cost_micros → spend`, `metrics.conversions_value → revenue`, `customer.currency_code → currency` |
| `tiktok` | `stat_time_day → date`, `adgroup_id/name → ad_set_id/name`, `operation_status → status`, `cost → spend`, `conversion → conversions`, `purchase_value → revenue` |
| `shopee` | `report_date → date`, `product_ad_id/name → ad_id/name`, `expense → spend`, `orders → conversions`, `gmv → revenue` |
| `tokopedia` | `report_date → date`, `topads_campaign_id/name → campaign_id/name`, `product_ad_id/name → ad_id/name`, `ad_cost → spend`, `orders → conversions`, `sales_value → revenue` |
| `linkedin` | `report_date → date`, `campaign_group_id/name → campaign_id/name`, `linkedin_campaign_id/name → ad_set_id/name`, `creative_id/name → ad_id/name`, `costInLocalCurrency → spend`, `externalWebsiteConversions → conversions` |
| `x` | `report_date → date`, `line_item_id/name → ad_set_id/name`, `promoted_tweet_id/name → ad_id/name`, `billed_charge_local_micro → spend` |
| `pinterest` | `report_date → date`, `ad_group_id/name → ad_set_id/name`, `pin_promotion_id/name → ad_id/name`, `spend_in_micro_dollar → spend`, `total_conversions → conversions`, `conversion_value → revenue` |

Kolom biaya satuan mikro harus integer dan dibagi 1.000.000. Mata
uang harus dinyatakan oleh pengguna, tanpa konversi kurs. ID dikirim
sebagai string agar awalan nol dipertahankan. Status menerima
`active/enabled/enable`, `paused/pause`, `disabled/disable`,
`archived`, dan `deleted/removed` tanpa membedakan kapitalisasi.
Field yang hilang, rusak, atau bertentangan bernilai `null` dan
ditandai di `missing`, `invalid`, atau `conflicts`. Bukti minimum
adalah ID kampanye, tanggal ISO harian, impressions, clicks, spend,
dan currency. Metadata lain dapat tetap kosong dengan catatan.
Input numerik nonnegatif dibatasi sampai 10¹² dan enam digit desimal.
Impressions dan clicks harus integer. Conversions dapat pecahan
untuk laporan atribusi. Spend, conversions, dan revenue keluar
sebagai string desimal.

**`paid_ads_calculate_metrics`** menerima `spend`, `revenue`,
`conversions`, `impressions`, dan `clicks` yang teramati untuk
cakupan, periode atribusi, dan satuan uang yang sama. Contoh.

```json
{"spend":20,"revenue":100,"conversions":"2.5","impressions":1000,"clicks":50}
```

Result `metrics` mencatat rumus, nilai, status, dan alasan per metrik.
ROAS = revenue ÷ spend, CPA = spend ÷ conversions, CPC = spend ÷ clicks,
CPM = 1.000 × spend ÷ impressions, CTR = clicks ÷ impressions (rasio).
Input yang hilang/rusak atau pembagi nol menghasilkan `null` dan
`needs_evidence` pada metrik terkait. Metrik lain tetap dihitung.
Rasio dan hasil pembagian ditampilkan dengan enam digit desimal.

**`paid_ads_budget_pacing`** menerima `rows` harian berisi `date`
dan `spend`, serta `daily_budget` dan/atau `total_budget` positif.
Contoh.

```json
{"daily_budget":40,"rows":[{"date":"2026-12-01","spend":25}]}
```

Output `days` memuat spend dan spend kumulatif, serta sisa dan utilisasi
budget harian jika tersedia. Budget total memerlukan `period_start`
dan `period_end` inklusif serta observasi berurutan dari awal periode.
Target kumulatif dihitung linier dari budget total × proporsi hari
berjalan. Rasio pacing membandingkan spend kumulatif dengan target
itu. Sisa negatif menandai kelebihan spend. Proyeksi default `null`.
Untuk proyeksi, tetapkan tanggal periode dan
`"projection":"observed_daily_average"`. Rumusnya spend kumulatif ÷
hari teramati × hari periode. Budget, tanggal, atau spend yang tidak
cukup menghasilkan `needs_evidence`. Hari yang hilang tidak dianggap nol.

**`paid_ads_validate_draft`** hanya memvalidasi objek `draft`.
Contoh.

```json
{"draft":{"status":"paused","budget_cap":100,"human_approval":true}}
```

Output `valid` mensyaratkan status persis `paused`, cap positif
dan `human_approval` boolean `true`. Nilai yang hilang, status
lain, atau approval berupa string menghasilkan `rejected` dengan
alasan. Deklarasi tersebut berasal dari input dan tidak membuktikan
identitas pemberi persetujuan. Output selalu menyatakan draf harus
tetap paused, tidak ada tindakan eksternal, dan persetujuan manusia
harus diverifikasi sebelum tindakan apa pun di luar sistem.

**`paid_ads_detect_spend_anomaly`** menerima `rows` harian berurutan
tanpa tanggal ganda dan `daily_budget` positif opsional. Contoh.

```json
{"daily_budget":15,"rows":[{"date":"2026-12-01","spend":10},{"date":"2026-12-02","spend":10},{"date":"2026-12-03","spend":10},{"date":"2026-12-04","spend":20}]}
```

Baseline adalah median sampai tujuh hari sebelumnya, minimal tiga
hari dan median positif. Spend ≥2× median menandai lonjakan,
spend ≤0,5× median menandai penurunan, dan spend > budget harian
menandai penembusan budget. Output berisi spend, budget, median,
rasio, ambang, dan alasan. Hari tanpa pembanding mendapat
`needs_evidence`; pemeriksaan budget tetap berjalan jika budget
diberikan. Sinyal ini deskriptif dan tidak menetapkan penyebab.

### Pemetaan S01–S16

[Pemetaan 48 rancangan](docs/mapping-48-tools.md) mencatat cakupan pada
basis 69 tool, fungsi terdekat, dan batas yang masih terbuka. Dokumen
juga memuat skema dan contoh panggilan untuk tujuh tool read-only baru.
Tool ini tersedia dalam `RUSA_BI_PILOT_READ_ONLY=1` dan memproses data
yang disuplai pengguna. Konfigurasi audit MCP yang sudah ada tetap berlaku.
