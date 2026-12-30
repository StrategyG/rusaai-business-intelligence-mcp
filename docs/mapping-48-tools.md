# Pemetaan S01–S16 ke MCP

Basis `aa96b4d178ed273440675b24f4e3560a83ac0628` memiliki **69 tool aktif**.
Sumber rancangan adalah daftar nama 48 tool dari penugasan dan konteks
[Growth OS](growth-os/README.md). Nama-nama itu belum memiliki kontrak
input/output terperinci di repo. Kolom «kemampuan dan batas» menyatakan
cakupan yang dipakai untuk menilai tiap nama. «Penuh» berlaku pada
cakupan yang disebut di baris itu. «Sebagian» berarti handler MCP mencakup
bagian fungsional. «Celah» berarti tidak ada handler MCP untuk fungsi inti.
Helper internal dicantumkan sebagai bukti, tanpa dihitung sebagai tool aktif.
Referensi file Python berada di `src/rusaai_bi_mcp/`.

| # | Rancangan | Status di basis | Tool aktif terdekat | Kemampuan dan batas | Implementasi PR |
|---:|---|---|---|---|---|
| 1 | `market_snapshot` | Sebagian | `market_research_synthesize` | `app.py::_make_market` menyintesis sumber katalog, tanpa snapshot ukuran, permintaan dan pasokan pasar yang terukur. | Tetap terbuka. |
| 2 | `market_trends` | Celah | `market_research_synthesize` | `app.py::_make_market` memakai katalog. Tidak membandingkan observasi pasar antarperiode. | Perbandingan seri bulanan dari input. |
| 3 | `market_gap` | Sebagian | `strategic_environment_analyze` | `analysis_tools.py::strategic_environment_analyze` menyusun analisis strategis. Tidak mengukur gap supply vs demand per segmen. | Tetap terbuka. |
| 4 | `product_passport` | Celah | `business_context_get` | `app.py::_make_business_context_get` membaca konteks tenant, tanpa identitas SKU, atribut, dan provenance produk. | Tetap terbuka. Perlu kontrak atribut SKU dan provenance yang dapat diperiksa. |
| 5 | `product_rank` | Celah | `ad_budget_allocate` | `seller_tools.py::ad_budget_allocate` mengurutkan kanal untuk alokasi. Tidak meranking produk dengan kriteria eksplisit. | Peringkat per metrik teramati. |
| 6 | `product_compare` | Celah | `break_even_sensitivity_analyze` | `seller_tools.py::break_even_sensitivity_analyze` membandingkan skenario impas, tanpa tabel pembanding SKU lintas atribut dengan satuan konsisten. | Tetap terbuka. Perlu definisi atribut antar-SKU, satuan dan aturan normalisasi lintas atribut. |
| 7 | `competitor_snapshot` | Sebagian | `strategic_environment_analyze` | `analysis_tools.py::strategic_environment_analyze` menyajikan analisis persaingan, tanpa profil terukur per pesaing pada tanggal tertentu. | Tetap terbuka. |
| 8 | `competitor_benchmark` | Celah | `strategic_environment_analyze` | `analysis_tools.py::strategic_environment_analyze` tidak menghitung pembanding terukur untuk entitas dan periode yang setara. | Tetap terbuka. Perlu definisi metrik dan data pembanding setara dari pengguna. |
| 9 | `competitor_gaps` | Sebagian | `strategic_environment_analyze` | `analysis_tools.py::strategic_environment_analyze` membahas persaingan, tanpa menghitung gap fitur, harga, atau layanan relatif tiap pesaing. | Tetap terbuka. |
| 10 | `audience_segments` | Celah | `cohort_retention_analyze` | `seller_tools.py::cohort_retention_analyze` memakai kohort yang sudah dibentuk. Tidak membentuk segmen audiens. | Tetap terbuka. Perlu definisi segmen agregat dan batas privasi yang eksplisit. |
| 11 | `audience_fit` | Sebagian | `map_ocean_to_funnel` | `promotion_tools.py::map_ocean_to_funnel` memberi hipotesis funnel dan menolak profiling personal. Tidak memvalidasi kecocokan penawaran pada segmen yang teramati. | Tetap terbuka. |
| 12 | `audience_brief` | Celah | `map_ocean_to_funnel` | `promotion_tools.py::map_ocean_to_funnel` memberi hipotesis, tanpa brief audiens dari data agregat dan bukti per klaim. | Tetap terbuka. Perlu skema bukti agregat dan aturan untuk klaim audiens. |
| 13 | `content_brief` | Celah | `executive_decision_brief` | `decision_tools.py::executive_decision_brief` membuat brief keputusan, tanpa spesifikasi tujuan, audiens, format, dan CTA konten. | Tetap terbuka. Perlu format brief per kanal dan standar bukti per klaim. |
| 14 | `content_variants` | Celah | `map_ocean_to_funnel` | `promotion_tools.py::map_ocean_to_funnel` memberi arah funnel; tidak menghasilkan varian konten. | Tetap terbuka. Tunda sampai tersedia template deterministik dan aturan variasi yang disepakati. |
| 15 | `content_qc` | Sebagian | `validate_marketing_compliance` | `promotion_tools.py::validate_marketing_compliance` memeriksa klaim dan consent. Tidak ada QC format, CTA dan standar redaksi per kanal. | Tetap terbuka. |
| 16 | `distribution_plan` | Celah | `ad_budget_allocate` | `seller_tools.py::ad_budget_allocate` mengalokasikan budget. Tidak merencanakan slot kalender distribusi. | Tetap terbuka. Perlu kalender, inventaris kanal dan kebijakan pemilihan slot. Validator yang baru hanya memeriksa slot yang diusulkan. |
| 17 | `distribution_validate` | Sebagian | `marketing_audit_utm` | `marketing_insights.py::marketing_audit_utm` mengaudit link, tanpa mendeteksi benturan slot kalender per kanal. | Validator benturan jadwal manual. |
| 18 | `distribution_record_manual` | Celah | `sales_activity_log` | `sales.py::activity_log` menulis aktivitas lead, tanpa registrasi distribusi konten. | Tetap terbuka. Perlu ledger dan otorisasi tulis. |
| 19 | `funnel_report` | Sebagian | `funnel_attribution_analyze` | `seller_tools.py::funnel_attribution_analyze` memberi rasio cart dan checkout per kanal. Belum memiliki laporan tahap arbitrer dan periode. | Tetap terbuka. |
| 20 | `conversion_diagnose` | Sebagian | `business_diagnose` | `analysis_tools.py::business_diagnose` memisah fakta dan hipotesis kasus bisnis. Tidak mengidentifikasi bottleneck funnel dari bukti terstruktur. | Tetap terbuka. |
| 21 | `conversion_compare` | Sebagian | `evaluate_ab_test` | `experiment_tools.py::evaluate_ab_test` fokus pada treatment/control. Tidak menawarkan perbandingan deskriptif antarperiode dengan label sendiri dan tanpa asumsi eksperimen. | Selisih dua tingkat konversi teramati. |
| 22 | `performance_score` | Celah | `sales_performance_report` | `sales.py::performance_report` menghitung jumlah dan omzet, tanpa skor berbobot yang ditetapkan pengguna. | Tetap terbuka. Perlu metrik, satuan, bobot dan rubrik yang disetujui. Rubrik belum ditentukan. |
| 23 | `performance_baseline` | Sebagian | `sales_forecast` | `sales.py::forecast` memakai baseline weekday untuk prediksi order. Belum membentuk baseline multi-KPI dengan periode/acuan eksplisit. | Tetap terbuka. |
| 24 | `performance_validate` | Sebagian | `kpi_analyze` | `app.py::_make_kpi_analyze` memeriksa kelayakan input KPI. Tidak memvalidasi laporan kinerja lintas KPI terhadap sumber pembanding. | Tetap terbuka. |
| 25 | `ingest_report` | Sebagian | `marketing_normalize_insights` | `marketing_insights.py::marketing_normalize_insights` parsing CSV/objek di memori. Persistensi Growth OS dilakukan oleh `http_server.py::make_server` pada upload, tanpa MCP ingest. | Tetap terbuka. Cakupan parsing sudah ada dan ingest permanen butuh otorisasi. |
| 26 | `reconcile_orders` | Sebagian | `sales_order_reconcile` | `sales.py::order_reconcile` membandingkan satu nilai order SQLite. `reconciliation.py::reconcile_csv` menghitung rollup, tanpa pencocokan dua daftar order per ID. | Rekonsiliasi dua daftar lokal. |
| 27 | `attribution_report` | Penuh | `funnel_attribution_analyze` | `seller_tools.py::funnel_attribution_analyze` memberi order share dan rasio funnel untuk sesi last-touch yang saling eksklusif. Cakupan pemetaan adalah atribusi deskriptif last-touch. | Gunakan tool aktif. |
| 28 | `calculate_profit` | Sebagian | `sales_margin_report` | `sales.py::margin_report` menghitung omzet dikurangi biaya variabel. Belum memisahkan refund, fee, biaya ads, dan biaya tetap dari input laporan. | Perhitungan IDR dari enam komponen eksplisit. |
| 29 | `profit_scenario` | Sebagian | `scenario_monte_carlo_simulate` | `seller_tools.py::scenario_monte_carlo_simulate` memakai observasi order, harga dan biaya. Belum membandingkan skenario spesifik dengan beberapa jenis biaya secara berdampingan. | Tetap terbuka. |
| 30 | `profit_break_even` | Penuh | `break_even_sensitivity_analyze` | `seller_tools.py::break_even_sensitivity_analyze` menghitung unit impas dari biaya tetap, harga dan unit cost per skenario. | Gunakan tool aktif. |
| 31 | `screen_integrity` | Sebagian | `sales_anomaly_detect` | `seller_tools.py::sales_anomaly_detect` menandai deviasi historis. Tidak memeriksa aturan integritas order atau manipulasi attribution. | Tetap terbuka. |
| 32 | `integrity_case` | Celah | `risk_assess` | `analysis_tools.py::risk_assess` menilai risiko dan mitigasi, tanpa case ledger dan bukti terhubung. | Tetap terbuka. Perlu lifecycle kasus. |
| 33 | `review_integrity` | Celah | `validate_marketing_compliance` | `promotion_tools.py::validate_marketing_compliance` menyaring materi pemasaran, tanpa review kasus integritas dan keputusan reviewer. | Tetap terbuka. Butuh bukti dan otoritas reviewer. |
| 34 | `plan_experiment` | Penuh | `design_ab_test`, `register_experiment_plan` | `experiment_tools.py::design_ab_test` merancang ukuran sampel A/B. `governance_tools.py::register_plan_persistent` mengunci plan. Penguncian diblokir dalam pilot read-only. | Gunakan tool aktif. |
| 35 | `evaluate_experiment` | Penuh | `evaluate_ab_test`, `check_evaluation_allowed`, `adjust_multiple_testing` | `experiment_tools.py::evaluate_ab_test` mengevaluasi dua proporsi. `governance_tools.py::check_evaluation_persistent` dan `adjust_multiple_testing` menyediakan kontrol evaluasi A/B. Pencatatan look diblokir saat read-only. | Gunakan tool aktif. |
| 36 | `recommend_action` | Sebagian | `sales_next_best_action`, `executive_decision_brief` | `sales.py::next_best_action` berbasis tahap lead. `decision_tools.py::executive_decision_brief` merangkum opsi, tanpa lintas-domain policy evaluasi dan evidence yang terikat tindakan. | Tetap terbuka. |
| 37 | `learning_train` | Celah | `sales_forecast` | `sales.py::forecast` memakai baseline weekday. Tidak melatih model. | Tetap terbuka. Training nyata di luar tugas. |
| 38 | `learning_compare` | Sebagian | `evaluate_ab_test` | `experiment_tools.py::evaluate_ab_test` menerima hitungan uji dua proporsi. Tidak membandingkan versi model pada dataset evaluasi tetap dan metrik model. | Tetap terbuka. |
| 39 | `learning_promote` | Celah | `sales_quote_request_approval` | `sales.py::quote_request_approval` hanya mengubah status quotation. Tidak ada registry atau promosi model. | Tetap terbuka. Perlu state, approval dan rollback. |
| 40 | `evidence_search` | Sebagian | `search_dissertations`, `search_evidence` | `app.py::_search` mencari metadata katalog dan `_evidence` abstain dari full-text. Tidak ada pencarian bukti lintas sumber yang berizin. | Tetap terbuka. |
| 41 | `evidence_verify` | Sebagian | `inspect_source_rights` | `app.py::_rights` melaporkan hak akses. Tidak memverifikasi sumber, isi dan dukungan bukti terhadap klaim. | Tetap terbuka. |
| 42 | `evidence_graph` | Celah | `inspect_source_rights` | `app.py::_rights` mengembalikan metadata satu sumber. Tidak memetakan hubungan klaim ke bukti. | Graf referensi dari input, tanpa verifikasi faktual. |
| 43 | `policy_check` | Sebagian | `validate_marketing_compliance`, `paid_ads_validate_draft` | `promotion_tools.py::validate_marketing_compliance` dan `paid_ads.py::paid_ads_validate_draft` menerapkan aturan domain. Tidak ada pemeriksaan kebijakan lintas-domain yang berversi. | Tetap terbuka. |
| 44 | `approval_status` | Celah | `sales_quote_validate` | `sales.py::quote_validate` membaca status quotation. `context_policy_audit.py::verify_approval_token` helper internal, tanpa query persetujuan umum pada MCP. | Tetap terbuka. Perlu sumber approval otoritatif. |
| 45 | `audit_query` | Celah | Tidak ada | `app.py::build_dispatcher` memasang audit append. `persistent_store.py::PersistentAuditLog` helper penyimpanan, tanpa query audit MCP berscope. | Tetap terbuka. Perlu akses, tenant dan redaksi audit. |
| 46 | `save_checkpoint` | Celah | Tidak ada | `backup.py::backup_sqlite` menulis backup sebagai helper admin, tanpa checkpoint MCP. | Tetap terbuka. Menulis state persisten. |
| 47 | `restore_checkpoint` | Celah | Tidak ada | `backup.py::restore_sqlite` memulihkan file sebagai helper admin, tanpa operasi MCP. | Tetap terbuka. Mengganti state persisten. |
| 48 | `job_status` | Celah | Tidak ada | `dispatcher.py::Dispatcher.handle` memanggil handler secara sinkron, tanpa antrean, job id atau backend status. | Tetap terbuka. Perlu job nyata dan otorisasi. |

Ringkasan pada basis: **4 penuh, 22 sebagian, 22 celah = 48**.

## Kontrak tool baru

Semua tool baru memproses objek dari pengguna di memori. Tidak ada akses
file, database, platform, penyimpanan state, atau inferensi ML/LLM dari
handler. Skema input dapat ditemukan di `tools/list`. JSON berikut adalah
contoh `params.arguments` untuk `tools/call`. Bukti hilang atau tidak
valid menghasilkan `needs_evidence` dengan alasan. Koleksi maksimal
1.000 entri. ID dan label maksimal 128 karakter tanpa spasi di awal/akhir.
Angka input berupa integer dengan besaran maksimal 10¹². Gunakan input
dengan metrik, satuan, cakupan, dan definisi yang sama untuk setiap analisis.

| Tool | Contoh input | Output contoh dan batas |
|---|---|---|
| `market_trends` | `{"metric":"orders","unit":"order","rows":[{"period":"2026-11","value":10},{"period":"2026-12","value":12}]}` | `comparisons` berisi nilai sebelum/sesudah, perubahan absolut 2 dan relatif `0.200000`. Bulan harus berurutan. Baseline nol membiarkan rasio `null` dan memberi status `needs_evidence` pada rasio. Tanpa forecast. |
| `product_rank` | `{"metric":"margin","unit":"IDR","direction":"descending","rows":[{"product_id":"a","value":8},{"product_id":"b","value":10}]}` | `ranking` menempatkan b pada rank 1 dan a pada rank 2. Nilai seri mendapat rank sama, tanpa melompati rank berikutnya. ID mengurutkan entri dalam rank sama. Nilai negatif sah. Tanpa skor gabungan. |
| `distribution_validate` | `{"rows":[{"item_id":"p1","channel":"email","send_at":"2026-12-01T09:00Z"}]}` | `checked:1`, `issues:[]`, `external_action_performed:false`. ID ganda atau slot menit UTC sama per kanal, tanpa membedakan kapitalisasi kanal, menghasilkan `invalid`. Tidak menjadwalkan/mengirim atau memvalidasi persetujuan. |
| `conversion_compare` | `{"baseline":{"label":"nov","visits":100,"conversions":10},"comparison":{"label":"dec","visits":100,"conversions":12}}` | `observations` berisi rasio, `change_percentage_points:"2.000000"`, dan `inference:"descriptive_only"`. Kunjungan harus positif. Tanpa kausalitas atau uji signifikansi. |
| `reconcile_orders` | `{"reported":[{"order_id":"a","amount_idr":100,"status":"settled"}],"ledger":[{"order_id":"a","amount_idr":95,"status":"settled"}]}` | `matched:0`, perbedaan `amount_idr` pada order a. Membandingkan dua daftar nonkosong, mengembalikan sisi yang hilang sebagai `null`, dan abstain untuk ID ambigu/ganda. Status kanonis mengikuti Growth OS. Isolasi sumber dan kesetaraan definisi amount harus dijamin oleh pengguna. |
| `calculate_profit` | `{"revenue_idr":100,"refunds_idr":10,"cogs_idr":30,"fees_idr":5,"ads_idr":5,"fixed_costs_idr":20}` | `net_revenue_idr:90`, `contribution_idr:50`, `operating_profit_idr:30`. Semua komponen harus eksplisit dan nonnegatif. Pendapatan neto = revenue − refund, kontribusi = neto − COGS − fee − ads, laba operasi = kontribusi − biaya tetap. Bukan laba setelah pajak. |
| `evidence_graph` | `{"claim_ids":["c1"],"evidence_ids":["e1"],"links":[{"claim_id":"c1","evidence_id":"e1"}]}` | `claims:[{"claim_id":"c1","evidence_ids":["e1"]}]` dengan `verification:"references_only"`. Klaim tanpa hubungan ditandai, dan ID referensi asing ditolak. Graf tidak mengesahkan sumber atau kebenaran klaim. |

Celah analitik yang tetap terbuka memerlukan kontrak data atau rubrik yang
belum ditetapkan. Pemetaan tidak menyamakan pemeriksaan format dengan bukti
audit, persetujuan, atau pekerjaan yang benar-benar dijalankan. PR ini
tidak mengubah status pilot atau kesiapan produksi.
