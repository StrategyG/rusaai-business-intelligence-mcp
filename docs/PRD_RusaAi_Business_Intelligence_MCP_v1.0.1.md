# PRODUCT REQUIREMENTS DOCUMENT (PRD)

# RusaAi Business Intelligence & Strategic Management MCP

**Nama produk:** RusaAi Business Intelligence & Strategic Management MCP  
**Nama teknis sementara:** `rusaai-business-intelligence-mcp`  
**Versi dokumen:** 1.0.1  
**Status:** Draft baseline untuk validasi produk dan arsitektur  
**Tanggal:** 25 Desember 2026  
**Pemilik produk:** RusaAi Product & Architecture Team  
**Kategori:** Enterprise Business Intelligence, Decision Intelligence, Strategic Information Systems Planning  
**Target pengguna:** Pemilik usaha, direksi, pengurus koperasi, manajer fungsi, analis bisnis, tim strategi, tim keuangan, tim operasi, tim pemasaran, PMO, dan tim teknologi informasi.

---

## 1. Ringkasan Eksekutif

RusaAi Business Intelligence & Strategic Management MCP (selanjutnya disebut **Business MCP**) adalah MCP server yang menyediakan kemampuan analisis bisnis, kecerdasan bisnis, perencanaan strategis, evaluasi investasi, analisis pasar, pengelolaan kinerja, perbaikan operasi, serta dukungan keputusan eksekutif.

Business MCP dirancang untuk mengubah pertanyaan bisnis menjadi proses analisis yang dapat ditelusuri:

1. Memahami tujuan dan konteks organisasi.
2. Memetakan masalah, peluang, batasan, dan pemangku kepentingan.
3. Mengambil data yang diizinkan dari sumber terhubung.
4. Menguji kualitas, definisi, kelengkapan, dan relevansi data.
5. Melakukan kalkulasi terukur melalui Calculation Engine.
6. Menghasilkan analisis, skenario, risiko, dan alternatif keputusan.
7. Memverifikasi klaim dan bukti melalui integrasi dengan Verity MCP.
8. Menyajikan rekomendasi eksekutif beserta asumsi, konsekuensi, confidence, dan approval gate.
9. Mencatat keputusan, tindakan, pemilik, serta realisasi manfaat untuk evaluasi berikutnya.

Business MCP bukan chatbot bisnis generik, bukan sekadar dashboard, bukan data warehouse, dan bukan pengganti ERP/CRM/core banking. MCP ini merupakan lapisan kemampuan bisnis yang dapat dipanggil oleh RusaAi, agent, dan aplikasi yang memiliki hak akses.

**Keputusan arsitektur utama:** Business MCP menjadi satu MCP server modular dengan domain internal yang terpisah. Mesin analitik, semantic layer, calculation engine, evidence adapter, dan konektor data dijalankan sebagai service internal. Orkestrasi lintas-MCP dikelola oleh RusaAi Host/Orchestrator. Verity tetap menjadi MCP terpisah yang berfokus pada verifikasi bukti, kualitas sumber, konsistensi klaim, dan validasi keluaran.

## 2. Latar Belakang dan Masalah yang Diselesaikan

Organisasi sering memiliki data dan aplikasi yang tersebar pada keuangan, penjualan, pelanggan/anggota, operasi, pemasaran, proyek, dan sistem teknologi. Masing-masing sistem dapat mempunyai definisi, periode, tingkat detail, serta kualitas data yang berbeda. Akibatnya, pimpinan sulit memperoleh gambaran lintas fungsi yang konsisten.

Masalah bisnis yang ditargetkan:

- Keputusan dibuat dari laporan parsial atau angka yang tidak memiliki definisi seragam.
- Pertumbuhan pendapatan tidak selalu disandingkan dengan margin, arus kas, biaya akuisisi, risiko, dan kemampuan operasi.
- Analisis pasar, pelanggan, pesaing, dan proses bisnis sering berhenti sebagai laporan, bukan menjadi pilihan strategi dan inisiatif.
- Investasi TI dinilai berdasarkan fitur atau biaya awal, bukan total cost of ownership, risiko, ketergantungan, manfaat, dan biaya keluar.
- KPI tidak selalu memiliki owner, baseline, target, rumus, sumber, frekuensi, dan tindakan ketika melewati ambang.
- Rekomendasi AI sering tidak membedakan fakta, asumsi, estimasi, interpretasi, dan opini.
- Proyek dapat selesai secara teknis tetapi tidak menghasilkan adopsi atau manfaat bisnis.
- Risiko data, vendor, operasional, keamanan, kontinuitas, dan AI tidak selalu terhubung dengan keputusan investasi.

Business MCP mengatasi masalah tersebut dengan menyatukan kerangka analisis, kontrak data dan metrik, kalkulasi deterministik, penilaian bukti, serta alur keputusan yang dapat diaudit.

## 3. Visi Produk

Menjadi lapisan kecerdasan bisnis yang membantu organisasi memahami kondisi, memilih strategi, mengalokasikan sumber daya, mengendalikan risiko, dan membuktikan realisasi manfaat melalui analisis yang konsisten dan berbasis bukti.

### 3.1 Misi

- Membuat data organisasi dapat digunakan sebagai dasar keputusan lintas fungsi.
- Menghubungkan tujuan bisnis dengan proses, kapabilitas, data, aplikasi, proyek, biaya, risiko, dan KPI.
- Menyediakan analisis yang transparan serta dapat diulang.
- Membantu pimpinan membandingkan opsi dan trade-off, bukan sekadar menerima satu rekomendasi.
- Memastikan keputusan penting tetap berada dalam kewenangan manusia.

### 3.2 Prinsip Produk

1. **Business-led:** setiap analisis harus dimulai dari pertanyaan atau outcome bisnis.
2. **Evidence-first:** klaim material harus memiliki sumber, periode, status bukti, dan batasan.
3. **Metric integrity:** definisi KPI tidak boleh berubah diam-diam.
4. **Deterministic calculations:** hasil keuangan dan metrik inti dihitung oleh kode teruji, bukan diperkirakan oleh LLM.
5. **Explainability:** tunjukkan metode, asumsi, data yang digunakan, serta alasan rekomendasi.
6. **Separation of duties:** analisis, verifikasi, otorisasi, dan eksekusi merupakan tanggung jawab terpisah.
7. **Human control:** tindakan berisiko tinggi memerlukan persetujuan sesuai Policy Engine.
8. **Modular and replaceable:** konektor, model, dan sumber data dapat diganti tanpa merombak domain bisnis.
9. **Tenant isolation:** satu organisasi tidak boleh melihat data organisasi lain.
10. **Outcome over activity:** keberhasilan diukur dari kualitas keputusan dan manfaat, bukan jumlah pemanggilan tool.

## 4. Posisi Produk dalam Ekosistem RusaAi

Business MCP adalah penyedia kemampuan domain bisnis. Ia tidak mengambil alih fungsi inti RusaAi.

| Komponen | Tanggung jawab |
|---|---|
| RusaAi Host / Orchestrator | Memahami permintaan, memilih MCP/agent, mengatur konteks, mengelola alur multi-agent, dan menyatukan hasil. |
| Model Gateway | Memilih model lokal atau API eksternal berdasarkan biaya, latency, kebijakan, dan tugas. |
| Business MCP | Menyediakan analisis strategi, BI, keuangan manajerial, pasar, operasi, proyek, risiko bisnis, dan keputusan. |
| Verity MCP | Memverifikasi evidence, provenance, konsistensi klaim, freshness sumber, dan kepatuhan format bukti. |
| Policy Engine | Menjadi otoritas izin; menentukan siapa boleh membaca, membuat draft, menyetujui, atau mengeksekusi tindakan. |
| Evidence Bus | Membawa evidence bundle, metadata, status validasi, dan provenance antar-komponen sesuai izin. |
| Data Gateway / Connectors | Menghubungkan ERP, CRM, accounting, spreadsheet, data warehouse, database, API, dan sumber eksternal yang sah. |
| Calculation Engine | Menghitung KPI, rasio, NPV, ROI, TCO, forecast baseline, dan metrik lain secara deterministik. |
| Audit & Observability | Mencatat akses, pemanggilan tool, versi rumus, sumber data, persetujuan, dan perubahan. |

### 4.1 Hubungan dengan Verity MCP

Business MCP menghasilkan analisis dan kandidat rekomendasi. Verity memeriksa bukti dan keterlacakan klaim. Business MCP tidak boleh mengklaim bahwa suatu rekomendasi telah terverifikasi hanya karena model menilai jawabannya masuk akal.

Alur integrasi yang direkomendasikan:

`RusaAi Orchestrator → Business MCP → Evidence Bundle → RusaAi Orchestrator → Verity MCP → Validation Result → RusaAi Orchestrator → Executive Output`

Host menjadi pengendali komunikasi antar-MCP. Business MCP dan Verity tidak memperoleh akses bebas terhadap seluruh percakapan atau database satu sama lain.

## 5. Tujuan dan Ukuran Keberhasilan

### 5.1 Product Outcomes

- Mengurangi waktu yang diperlukan untuk menyiapkan tinjauan kinerja manajemen.
- Meningkatkan konsistensi definisi KPI lintas unit.
- Meningkatkan keterlacakan dari tujuan bisnis ke inisiatif, anggaran, risiko, dan manfaat.
- Mengurangi rekomendasi yang tidak memiliki sumber atau asumsi eksplisit.
- Mempercepat identifikasi penyimpangan kinerja dan akar masalah.
- Meningkatkan kemampuan organisasi mengevaluasi investasi dan memantau manfaat setelah implementasi.

### 5.2 KPI Produk

Target berikut merupakan **hipotesis penerimaan pilot**, bukan hasil yang sudah terbukti. Baseline harus diukur sebelum pilot. Toleransi rekonsiliasi harus ditetapkan per metrik; metrik ledger/closing keuangan mengikuti aturan sumber otoritatif dan tidak otomatis memakai toleransi 1%.

| KPI | Definisi | Target awal pilot |
|---|---|---:|
| Evidence Coverage | Persentase klaim material yang memiliki sumber dan status bukti | ≥ 90% |
| KPI Reconciliation Variance | Selisih KPI Business MCP terhadap angka sumber yang disetujui | ≤ toleransi yang disetujui pada metric contract; batas awal ≤ 1% hanya untuk agregat pilot non-ledger |
| Calculation Reproducibility | Persentase hasil kalkulasi yang dapat direproduksi dari input dan versi rumus | 100% |
| Decision Traceability | Persentase rekomendasi material yang memiliki tujuan, data, asumsi, risiko, dan owner | ≥ 95% |
| Unauthorized Data Access | Akses lintas tenant atau akses di luar policy | 0 |
| Approval Compliance | Tindakan yang memerlukan approval dan melewati Policy Engine | 100% |
| KPI Definition Coverage | KPI aktif yang mempunyai kontrak metrik lengkap | ≥ 90% |
| Unsupported Material Claim Rate | Klaim angka/fakta material yang tidak memiliki bukti atau label asumsi pada evaluation set tetap | 0 klaim kritis yang tidak terdeteksi/tidak dilabeli pada golden test set; monitoring produksi dan eskalasi tetap wajib |
| Management Review Preparation Time | Waktu untuk menghasilkan paket tinjauan manajemen | Turun ≥ 30% setelah baseline dan pilot tervalidasi |

## 6. Pengguna, Persona, dan Hak Akses

| Persona | Kebutuhan | Hak standar |
|---|---|---|
| Owner / CEO / Ketua Pengurus | Menilai kesehatan bisnis, opsi strategi, investasi, dan keputusan prioritas | Read executive scope; request analysis; approve sesuai mandat |
| CFO / Finance Manager | Memeriksa kinerja keuangan, cash flow, profitabilitas, unit economics, dan investasi | Read finance; create analysis; prepare financial case |
| COO / Operations Manager | Mengidentifikasi bottleneck, biaya proses, kualitas, SLA, dan kapasitas | Read operational data; analyze process; draft improvement |
| CMO / Growth Manager | Menganalisis pasar, segmen, pelanggan, funnel, retensi, dan kanal | Read marketing/customer scope; create market analysis |
| CIO / CTO / Enterprise Architect | Menyelaraskan strategi bisnis dan SI, aplikasi, arsitektur, data, serta roadmap | Read technology portfolio; create architecture/roadmap draft |
| Risk / Compliance Officer | Menilai risiko, kontrol, KRI, vendor, privasi, dan kontinuitas | Read risk scope; assess and propose treatment |
| Project Manager / PMO | Menilai proyek, dependensi, biaya, jadwal, perubahan, dan manfaat | Read project scope; create project artifacts |
| Business Analyst | Menyusun diagnosis, requirement, process map, dan analisis | Read assigned domains; draft analysis |
| Data Steward / Data Owner | Menjaga definisi, kualitas, lineage, akses, dan penggunaan data | Manage assigned data contracts; no automatic business approval |
| Auditor | Memeriksa jejak analisis, data, versi formula, dan keputusan | Read-only audit scope |

### 6.1 Model Otorisasi

Gunakan kombinasi RBAC dan ABAC:

- RBAC menentukan peran dasar.
- ABAC membatasi akses berdasarkan tenant, business unit, domain, klasifikasi data, periode, tujuan penggunaan, dan atribut pengguna.
- Data masking diterapkan untuk data personal atau rahasia yang tidak diperlukan dalam analisis.
- Tool read-only dipisahkan dari tool draft/write.
- Hak menyetujui keputusan tidak otomatis diberikan kepada agent yang membuat rekomendasi.
- Policy Engine menjadi sumber otoritatif untuk keputusan izin dan approval.

## 7. Ruang Lingkup Fungsional

Business MCP memiliki sembilan domain internal. Domain dapat dikembangkan secara terpisah, tetapi pada tahap awal dipublikasikan melalui satu MCP server modular.

### Domain A — Business Context & Diagnosis

- Memahami profil organisasi, unit bisnis, model pendapatan, segmen, proses utama, sasaran, dan batasan.
- Melakukan diagnosis kesehatan bisnis lintas fungsi.
- Menemukan kesenjangan informasi dan meminta data tambahan yang benar-benar diperlukan.
- Memetakan masalah ke gejala, kemungkinan penyebab, bukti, dampak, dan hipotesis.

### Domain B — Strategy & Business Model Intelligence

- Menganalisis misi, visi, tujuan, dan pilihan strategis.
- Menggunakan PESTEL, Five Forces, SWOT/TOWS, scenario planning, value chain, dan capability analysis.
- Menilai business model, value proposition, customer segment, channel, revenue stream, cost structure, key resources, key activities, dan partner.
- Menghubungkan strategic objective dengan capability, information requirement, application/data, inisiatif, dan outcome KPI.

### Domain C — Business Intelligence & Data Analytics

- Mengelola katalog sumber data dan kontrak data.
- Mengakses semantic layer dan metrik yang disetujui.
- Menyediakan analisis deskriptif, diagnostik, prediktif, dan preskriptif sesuai tingkat kesiapan data.
- Mendeteksi anomali, tren, cohort, funnel, segmentasi, dan perubahan kinerja.
- Memeriksa kualitas data, metadata, lineage, freshness, serta definisi metrik.

### Domain D — Financial & Investment Intelligence

- Analisis laporan keuangan manajerial, pendapatan, biaya, margin, likuiditas, dan arus kas.
- Menghitung unit economics, break-even, payback, ROI, NPV, IRR, TCO, dan sensitivitas.
- Membandingkan opsi do nothing, improve, buy, build, partner, atau hybrid.
- Membuat business case dan mengungkap hard benefit, soft benefit, risk avoidance, disbenefit, serta asumsi.

### Domain E — Market, Customer & Growth Intelligence

- Menganalisis pasar, kategori, pesaing, perilaku pelanggan, dan perubahan lingkungan eksternal.
- Menyusun segmentasi, targeting, positioning, value proposition, dan customer journey.
- Mengukur funnel, conversion, retention, churn, CAC, CLV/LTV, contribution margin, dan channel efficiency.
- Memisahkan data aktual, riset primer, sumber eksternal, dan hipotesis pasar.

### Domain F — Operations & Process Intelligence

- Memetakan value stream, proses end-to-end, aktor, input-output, kontrol, dan sistem pendukung.
- Menemukan bottleneck, rework, waiting time, error, cost driver, dan kegagalan SLA.
- Menilai kapasitas, produktivitas, kualitas, utilisasi, dan efisiensi.
- Menghasilkan rekomendasi perbaikan proses dengan guardrail mutu, risiko, dan pengalaman pelanggan.

### Domain G — Strategic Information Systems Planning & Enterprise Architecture

- Menyusun SISP charter dan horizon perencanaan.
- Membuat strategic alignment matrix.
- Membuat capability map, application portfolio, data/application/technology/security architecture view.
- Membandingkan lifecycle aplikasi: invest/enhance, tolerate/maintain, migrate/replace, eliminate/consolidate.
- Membuat Architecture Decision Record (ADR), dependency map, dan roadmap bertahap.

### Domain H — Risk, Governance & Resilience Intelligence

- Mengidentifikasi risiko bisnis, data, teknologi, vendor, keamanan, proyek, adopsi, dan AI.
- Membuat risk register, inherent/residual risk, control mapping, treatment, KRI, owner, dan due date.
- Menilai dampak, likelihood, appetite/tolerance, serta ketergantungan kontrol.
- Menyusun kebutuhan business continuity dan disaster recovery dari sudut pandang bisnis.
- Mengeskalasi risiko di luar toleransi kepada pemilik risiko dan Policy Engine.

### Domain I — Project, Change & Benefits Realization

- Membuat business case, project charter, WBS, milestone, dependency, RACI, dan stage gate.
- Menilai kapasitas, biaya, jadwal, risiko delivery, vendor, kualitas, dan kesiapan perubahan.
- Menghubungkan output proyek dengan outcome dan benefit.
- Memantau baseline, target, pemilik manfaat, realisasi, disbenefit, dan attribution.
- Memberikan rekomendasi continue, replan, pause, atau stop untuk ditinjau manusia.

## 8. Batasan Produk (Out of Scope)

Pada MVP, Business MCP **tidak**:

- Menggantikan ERP, CRM, accounting, core banking, HRIS, data warehouse, atau sistem transaksi.
- Menjadi database master organisasi tanpa governance dan owner yang ditetapkan.
- Menjalankan transaksi keuangan, pembayaran, pencairan pinjaman, perubahan harga, pemutusan pelanggan, atau pengubahan catatan resmi secara otomatis.
- Memberikan keputusan final kredit, rekrutmen, pemutusan kerja, kelayakan individu, atau keputusan berdampak tinggi lainnya.
- Melakukan scraping atau mengambil data eksternal yang melanggar ketentuan sumber.
- Menjalankan SQL bebas yang diberikan LLM terhadap database produksi.
- Menganggap output model prediktif sebagai sebab-akibat.
- Membuat klaim pasar atau benchmark tanpa sumber dan tanggal.
- Menggantikan penilaian profesional, tanggung jawab eksekutif, audit, atau kewajiban kepatuhan organisasi.

## 9. Alur Pengguna Utama

### UC-01 — Diagnosis Kesehatan Bisnis

**Aktor:** Owner/CEO.  
**Pemicu:** Pengguna bertanya mengapa kinerja bisnis menurun atau meminta diagnosis menyeluruh.  
**Alur:**
1. Orchestrator mengirim tujuan, tenant, unit bisnis, periode, dan konteks yang diizinkan.
2. Business MCP memeriksa profil organisasi, KPI, data yang tersedia, serta kualitas data.
3. MCP mengidentifikasi gap data dan menghindari kesimpulan pada dimensi yang belum terukur.
4. MCP menganalisis strategi, keuangan, pasar, operasi, dan risiko yang relevan.
5. Calculation Engine menghitung metrik yang diperlukan.
6. Evidence bundle dibentuk dan dikirim untuk verifikasi Verity.
7. Hasil disajikan sebagai temuan, penyebab yang mungkin, tingkat bukti, prioritas, dan keputusan yang dibutuhkan.

**Keluaran:** Business Health Report, Evidence Matrix, gap data, rekomendasi prioritas, dan approval request bila diperlukan.

### UC-02 — Evaluasi Investasi Digital

**Aktor:** CEO/CFO/CIO.  
**Alur:**
1. Definisikan masalah dan outcome bisnis.
2. Bandingkan opsi do nothing, improve, buy, build, partner, hybrid.
3. Inventarisasi biaya awal, biaya run/change/exit, dependensi, risiko, dan disbenefit.
4. Validasi asumsi volume, adopsi, penghematan, pendapatan, periode, dan discount rate.
5. Hitung NPV, ROI, payback, TCO, dan sensitivitas dengan formula berversi.
6. Buat risk register dan benefit register.
7. Verity memeriksa sumber dan konsistensi klaim material.
8. Hasil dikirim ke pengambil keputusan; tool tidak melakukan pembelian atau pencairan dana.

**Keluaran:** Investment Business Case, opsi, sensitivitas, risiko, benefit owner, keputusan yang diminta.

### UC-03 — Analisis Penurunan Penjualan

**Aktor:** CMO/Growth Manager.  
**Alur:** validasi definisi penjualan → bandingkan periode dan cohort → pecah menurut produk/segmen/kanal/wilayah → analisis funnel dan conversion → periksa perubahan harga, promosi, ketersediaan, pesaing, dan kualitas data → buat hipotesis penyebab → rekomendasikan eksperimen terukur.

**Keluaran:** Growth Diagnosis, root-cause hypotheses, evidence coverage, experiment backlog, dan metrik sukses.

### UC-04 — Perencanaan Strategis SI

**Aktor:** CIO/CTO dan sponsor bisnis.  
**Alur:** strategi organisasi → kebutuhan kapabilitas → kebutuhan informasi → peta aplikasi/data → analisis gap → opsi arsitektur → business case → risiko/dependensi → roadmap → approval gates.

**Keluaran:** SISP pack, strategic alignment matrix, application portfolio, target architecture views, ADR draft, roadmap, dan scorecard.

### UC-05 — Review Kinerja Bulanan

**Aktor:** Direksi/pengurus dan pemilik fungsi.  
**Alur:** ambil KPI resmi → periksa freshness dan kelengkapan → bandingkan aktual terhadap baseline/target → deteksi deviasi → minta penjelasan unit terkait → analisis akar masalah → buat decision brief dan action register.

**Keluaran:** Management Review Pack dengan KPI status, outlier, risiko, keputusan tertunda, action owner, dan due date.

## 10. Katalog MCP Tools

Tool names berikut adalah rancangan kontrak produk. Nama, schema, dan deskripsi harus distabilkan sebelum implementasi agar agent dapat menggunakannya secara konsisten.

### 10.1 MVP Tools — Prioritas P0

| Tool | Fungsi | Input inti | Output utama | Kelas |
|---|---|---|---|---|
| `business_context_get` | Mengambil profil organisasi dan konteks bisnis yang diizinkan | `tenant_id`, `scope`, `business_unit_id` | Profil, sasaran, struktur, data availability | Read |
| `business_diagnose` | Diagnosis kondisi bisnis lintas domain | `question`, `period`, `scope`, `objective_ids` | Temuan, gap, hipotesis, risiko, prioritas | Analysis |
| `business_model_analyze` | Analisis model bisnis dan value proposition | `business_model`, `segments`, `channels`, `revenue_cost_data` | Canvas analysis, strengths, gaps, assumptions | Analysis |
| `strategic_environment_analyze` | PESTEL, Five Forces, SWOT/TOWS dan skenario | `industry`, `market`, `organization_context`, `sources` | External/internal factors, scenarios, implications | Analysis |
| `kpi_analyze` | Analisis KPI dan deviasi kinerja | `metric_ids`, `period`, `comparison_period`, `filters` | Actual, target, variance, trends, caveats | Analysis |
| `financial_performance_analyze` | Analisis kinerja keuangan manajerial | `financial_dataset_id`, `period`, `dimensions` | Margin, liquidity, cash flow, ratios, warnings | Analysis |
| `investment_npv_calculate` | Kalkulasi NPV dan sensitivitas | `cash_flows`, `discount_rate`, `scenarios`, `currency` | NPV, sensitivity, formula trace | Calculation |
| `market_research_synthesize` | Sintesis riset pasar dengan provenance | `research_question`, `market_scope`, `source_refs` | Findings, evidence, unknowns, market assumptions | Analysis |
| `operational_efficiency_analyze` | Analisis efisiensi proses dan operasi | `process_id`, `period`, `performance_data` | Bottlenecks, cycle time, rework, cost drivers | Analysis |
| `risk_assess` | Penilaian risiko bisnis/teknologi/proyek | `objective`, `risk_context`, `controls`, `impact_scale` | Risk scenarios, inherent/residual risk, treatment | Analysis |
| `investment_business_case_create` | Menyusun draft business case | `investment_options`, `costs`, `benefits`, `risks`, `assumptions` | Business case draft, trade-offs, decision request | Draft |
| `executive_decision_brief` | Menyusun paket keputusan eksekutif | `decision_question`, `analysis_refs`, `constraints` | Options, recommendation, rationale, approvals | Draft |

### 10.2 Tools — Prioritas P1

| Tool | Fungsi |
|---|---|
| `strategy_objective_create` | Membuat draft strategic objective, owner, horizon, dan outcome KPI. |
| `strategy_alignment_map` | Menghubungkan objective → capability → information requirement → system/data → initiative → KPI. |
| `kpi_contract_validate` | Memvalidasi kontrak metrik dan mendeteksi definisi yang bentrok. |
| `customer_segment_analyze` | Menganalisis segmen dan kebutuhan pelanggan/anggota. |
| `customer_journey_analyze` | Memetakan journey, pain points, channel, dan moment of truth. |
| `unit_economics_calculate` | Menghitung CAC, contribution margin, CLV/LTV, payback, dan retention economics. |
| `sales_funnel_analyze` | Mengukur funnel, conversion, drop-off, dan cohort. |
| `business_process_map_create` | Membuat draft peta proses dan aktor. |
| `process_bottleneck_analyze` | Menelusuri waiting time, queue, rework, dan constraint. |
| `forecast_generate` | Menghasilkan forecast beserta metode, backtest, interval, dan batasan. |
| `scenario_compare` | Membandingkan base/upside/downside dan sensitivitas variabel. |
| `data_quality_assess` | Mengukur completeness, accuracy proxy, validity, consistency, uniqueness, freshness. |
| `data_lineage_get` | Mengambil lineage dari sumber ke dataset, metric, dan output. |
| `application_portfolio_assess` | Menilai aplikasi berdasarkan business fit, lifecycle, cost, integration, risk, dan technical debt. |
| `sisp_roadmap_create` | Membuat roadmap strategis SI dengan dependensi dan approval gates. |
| `project_charter_create` | Membuat draft project charter dan governance. |
| `benefits_realization_track` | Memantau baseline, target, owner, benefit date, actual, disbenefit, dan status evidence. |
| `risk_register_update_draft` | Membuat atau mengubah draft risk register untuk persetujuan owner. |

### 10.3 Tools — Prioritas P2

- `competitor_landscape_analyze`
- `pricing_scenario_analyze`
- `portfolio_prioritize`
- `capacity_plan_analyze`
- `vendor_value_risk_assess`
- `change_readiness_assess`
- `project_dependency_analyze`
- `earned_value_analyze`
- `architecture_decision_record_create`
- `business_continuity_impact_analyze`
- `management_review_pack_create`
- `decision_outcome_review`

Tool P2 hanya dirilis setelah kontrak data, hak akses, dan kebutuhan pengguna terbukti pada pilot.

## 11. MCP Resources

Resources digunakan untuk menyajikan konteks yang dapat dibaca. Resource URI adalah usulan namespace internal dan harus dipetakan ke skema izin.

| Resource URI | Isi |
|---|---|
| `business://profile` | Profil organisasi, sektor, model usaha, struktur unit, dan periode pelaporan |
| `business://strategy/current` | Strategi aktif, objective, strategic theme, dan horizon |
| `business://strategy/alignment` | Matriks keterkaitan objective sampai KPI |
| `business://kpi/catalog` | Katalog KPI dan status definisi |
| `business://kpi/{metric_id}` | Kontrak metrik, rumus, owner, target, baseline, dan data source |
| `business://data/catalog` | Katalog dataset, owner, klasifikasi, freshness, dan akses |
| `business://data/quality/{dataset_id}` | Profil kualitas dan hasil validasi data |
| `business://finance/summary/{period}` | Ringkasan keuangan yang sudah diotorisasi |
| `business://market/insights/{market_id}` | Insight pasar dan referensi sumber |
| `business://operations/process/{process_id}` | Peta proses, KPI, SLA, owner, dan kontrol |
| `business://risk/register` | Risk register sesuai hak akses |
| `business://portfolio/applications` | Inventaris aplikasi dan penilaian lifecycle |
| `business://portfolio/projects` | Portofolio inisiatif/proyek dan status manfaat |
| `business://decisions/{decision_id}` | Decision record dan tindak lanjut |

Resource tidak boleh membuka data mentah yang tidak diperlukan. Gunakan ringkasan, agregasi, dan field-level authorization.

## 12. MCP Prompts

Prompt adalah workflow template yang dapat dipanggil pengguna/agent, bukan pengganti logic deterministik.

1. `business_health_review` — diagnosis kesehatan bisnis lintas domain.
2. `monthly_management_review` — review KPI, deviasi, risiko, dan action register.
3. `growth_strategy_workshop` — strategi pertumbuhan berbasis pasar, pelanggan, operasi, dan ekonomi unit.
4. `market_entry_assessment` — kelayakan memasuki pasar atau segmen baru.
5. `investment_appraisal` — perbandingan opsi investasi, TCO, NPV, sensitivitas, dan risiko.
6. `digital_transformation_plan` — SISP, capability gap, arsitektur, roadmap, dan manfaat.
7. `process_improvement_review` — analisis bottleneck dan desain eksperimen perbaikan.
8. `enterprise_risk_review` — risiko material, residual risk, KRI, kontrol, dan eskalasi.
9. `executive_board_pack` — paket keputusan untuk CEO/direksi/pengurus.
10. `benefits_realization_review` — evaluasi apakah proyek menghasilkan outcome dan manfaat.

## 13. Kontrak Input dan Output

### 13.1 Common Request Envelope

Setiap pemanggilan tool harus memuat atau memperoleh konteks otoritatif berikut dari host:

```json
{
  "request_id": "req_01J...",
  "tenant_id": "tenant_123",
  "actor": {
    "principal_id": "user_456",
    "role_ids": ["business_analyst"],
    "purpose": "monthly_business_review"
  },
  "scope": {
    "business_unit_ids": ["BU_01"],
    "period_start": "2026-10-01",
    "period_end": "2026-12-31",
    "currency": "IDR"
  },
  "policy_context": {
    "policy_version": "2026.12",
    "data_classification_ceiling": "confidential"
  }
}
```

`tenant_id`, principal, dan izin tidak boleh dipercaya jika hanya berasal dari teks bebas model. Nilai otoritatif harus ditetapkan oleh host/auth layer.

### 13.2 Common Analysis Output

```json
{
  "status": "completed",
  "analysis_id": "analysis_789",
  "summary": "Ringkasan temuan utama.",
  "scope": {
    "tenant_id": "tenant_123",
    "period": "2026-Q4",
    "business_units": ["BU_01"]
  },
  "findings": [],
  "metrics": [],
  "evidence_bundle_ref": "evidence_456",
  "assumptions": [],
  "limitations": [],
  "risks": [],
  "recommendations": [],
  "decision_required": [],
  "approval_requirements": [],
  "trace": {
    "data_snapshot_ids": [],
    "metric_definition_versions": [],
    "formula_versions": [],
    "tool_version": "1.0.0"
  }
}
```

### 13.3 Evidence Object

Setiap evidence item minimal memiliki:

- `evidence_id`
- `claim_id`
- `source_id` dan `source_type`
- `source_uri` atau locator yang dapat ditelusuri
- `publisher_or_owner`
- `published_at`, `observed_at`, `retrieved_at`
- `period_covered`
- `method` (direct system data, document, interview, survey, external source, calculation)
- `data_lineage_ref`
- `quality_status` (verified, partially_verified, unverified, stale, contradicted)
- `confidence_basis` dan `limitations`
- `access_classification`

Jangan menampilkan status `verified` sebelum proses verifikasi benar-benar dilakukan.

### 13.4 Assumption Object

Setiap asumsi material perlu mencatat `assumption_id`, deskripsi, alasan, sumber/basis, rentang, skenario, owner, tanggal review, dampak bila salah, serta status validasi.

## 14. Model Data Domain

Entitas inti yang perlu disediakan melalui domain service dan repository:

| Entitas | Atribut kunci |
|---|---|
| Organization | organization_id, tenant_id, name, sector, reporting_currency, fiscal_calendar |
| BusinessUnit | business_unit_id, organization_id, parent_id, owner_id, scope |
| StrategicObjective | objective_id, title, rationale, owner, horizon, status, outcome_metrics |
| Capability | capability_id, name, maturity_level, evidence_refs, target_level |
| BusinessProcess | process_id, owner, inputs, outputs, actors, systems, controls, SLA |
| DataSource | source_id, connector_type, owner, classification, refresh_schedule, status |
| DataAsset | dataset_id, schema_version, owner, lineage, quality_profile, retention_policy |
| MetricDefinition | metric_id, name, formula, unit, grain, filters, owner, version, target, baseline |
| MetricObservation | metric_id, period, dimension_values, actual_value, data_snapshot_id |
| EvidenceItem | evidence_id, claim_id, source, locator, timestamps, quality_status, lineage |
| Assumption | assumption_id, description, range, owner, impact_if_wrong, review_date |
| Risk | risk_id, cause, event, impact, likelihood, inherent_score, controls, residual_score, owner |
| Initiative | initiative_id, objective_id, sponsor, cost, dependency, status, expected_outcomes |
| InvestmentCase | case_id, options, cash_flows, TCO, NPV, assumptions, risks, benefits, decision_status |
| Project | project_id, charter, milestones, dependencies, budget, owner, stage_gate |
| BenefitRecord | benefit_id, baseline, target, actual, valuation_method, owner, evidence_status |
| DecisionRecord | decision_id, question, options, rationale, approver, timestamp, outcome_review_date |
| CustomerSegment | segment_id, definition, needs, value_proposition, size_basis, evidence_refs |

Seluruh entitas memiliki metadata tenancy, created/updated timestamps, actor, version, classification, dan audit reference. Untuk entitas yang berubah, gunakan versioning dan effective date; jangan menimpa histori secara tidak terlacak.

## 15. KPI Dictionary dan Metric Contract

Setiap KPI yang dapat dipakai untuk keputusan wajib memiliki kontrak metrik.

Field minimum:

- `metric_id`, nama, definisi bisnis, tujuan penggunaan.
- Rumus/numerator/denominator atau agregasi yang sah.
- Unit analisis dan grain (transaksi, pelanggan, produk, cabang, hari, bulan, dan sebagainya).
- Populasi/cakupan, filter, pengecualian, dan dimensi.
- Sumber data dan lineage.
- Owner bisnis, data steward, dan technical owner.
- Frekuensi pembaruan, freshness threshold, dan periode pelaporan.
- Baseline, target, threshold, arah perbaikan, dan balancing metric.
- Perlakuan nilai hilang, duplikasi, pembatalan, retur, revisi, dan restatement.
- Versi rumus, tanggal berlaku, alasan perubahan, dan kompatibilitas historis.
- Tindakan dan jalur eskalasi ketika threshold terlampaui.

KPI tidak boleh dibandingkan jika definisi, periode, cakupan, dan metode agregasinya tidak sebanding. Perbedaan harus ditampilkan sebagai caveat.

## 16. Calculation Engine

Perhitungan material harus berada dalam Calculation Engine yang deterministik, berversi, dan diuji.

### 16.1 Kategori Kalkulasi

- Pertumbuhan: `(current - prior) / prior` dengan aturan khusus bila prior bernilai nol.
- Margin kotor: `(revenue - cost_of_goods_sold) / revenue`.
- Operating margin: `operating_profit / revenue`.
- Conversion rate: `conversions / eligible_population` dengan definisi funnel eksplisit.
- CAC: biaya akuisisi yang dapat dialokasikan / pelanggan baru pada kohort dan periode yang ditetapkan.
- CLV/LTV: metode harus dinyatakan (historis atau prediktif), horizon, margin, retention, discounting, dan churn assumptions.
- Break-even: fixed cost / contribution margin per unit.
- Payback period: berdasarkan cash flow kumulatif, bukan sekadar pembagian biaya awal dengan benefit yang tidak tervalidasi.
- NPV: jumlah discounted net cash flow dengan discount rate dan timing eksplisit.
- ROI: definisi numerator/denominator dan periode harus dikunci per use case.
- TCO: build + buy + run + change + integrate + train + operate + exit cost sesuai horizon.
- Forecast: metode, horizon, backtest, error metrics, interval, dan feature availability harus disimpan.

### 16.2 Aturan Kalkulasi

- Jangan menyimpulkan rasio jika denominator nol atau definisinya tidak tersedia.
- Jangan menyamakan cost avoidance dengan cashable savings.
- Jangan mengakui capacity release sebagai penghematan kas tanpa rencana realisasi.
- Pisahkan realized benefit, expected benefit, risk avoidance, strategic option value, dan disbenefit.
- Tampilkan currency, skala, rounding, periode, serta sumber angka.
- Simpan input snapshot dan formula version untuk reproduksi.

## 17. Analytics & Forecast Governance

Urutan kematangan analitik:

1. **Descriptive:** apa yang terjadi.
2. **Diagnostic:** faktor apa yang mungkin menjelaskan perubahan.
3. **Predictive:** apa yang mungkin terjadi pada horizon tertentu.
4. **Prescriptive:** opsi tindakan apa yang dapat dipertimbangkan.

Model prediktif tidak boleh digunakan sebelum target, unit observasi, horizon, fitur yang tersedia pada waktu prediksi, data leakage, baseline model, dan konsekuensi kesalahan dipahami.

Wajib tersedia:

- Backtesting dan holdout/time-based validation.
- Model card: tujuan, data, fitur, batasan, target population, dan intended use.
- Error metrics yang relevan dengan masalah bisnis.
- Drift monitoring dan trigger review.
- Calibration checks bila probabilitas/confidence disajikan.
- Human review untuk keputusan berdampak tinggi.
- Fallback ke baseline/rule sederhana ketika model tidak layak.

## 18. Business Intelligence Data Architecture

Arsitektur logis yang direkomendasikan:

`Operational Sources → Connector/Acquisition → Raw/Landing → Validation & Transform → Curated/Integrated Data → Semantic Layer → Analytics Services → Business MCP Tools → Executive/Agent Consumers`

### 18.1 Source Layer

Sumber dapat meliputi ERP, CRM, accounting, POS, core operations, spreadsheet, document repositories, survey, API eksternal yang sah, dan data warehouse organisasi.

### 18.2 Acquisition Layer

Mendukung batch, API polling, event/CDC, dan file ingestion sesuai kemampuan sumber. Setiap konektor memiliki owner, credential scope, rate limit, refresh policy, error handling, dan contract version.

### 18.3 Data Processing Layer

Mencatat transformasi, validasi skema, deduplication, referential integrity, late-arriving data, reconciliation, dan quarantine untuk data bermasalah.

### 18.4 Semantic Layer

Agent hanya mengakses metrik dan dimensi yang telah diotorisasi melalui semantic layer, bukan menebak tabel atau menulis SQL bebas ke production database.

### 18.5 Data Quality Dimensions

- Accuracy (bila dapat diverifikasi terhadap sumber otoritatif).
- Completeness.
- Validity.
- Consistency.
- Uniqueness.
- Timeliness/freshness.
- Referential integrity.
- Reconciliation status.

## 19. Arsitektur Teknis MCP

### 19.1 Logical Architecture

```text
RusaAi Host / Orchestrator
        |
        +---- Model Gateway
        |
        +---- Policy Engine / Identity / Consent
        |
        +---- Business MCP Client ------------------------------+
        |                                                       |
        |       Business MCP Server                             |
        |       - Tool Registry                                 |
        |       - Domain Services                                |
        |       - Business Context Manager                       |
        |       - Semantic Query Service                         |
        |       - Calculation Engine                             |
        |       - Analytics / Forecast Service                   |
        |       - Evidence Adapter                               |
        |       - Validation & Output Contract                   |
        |       - Audit / Telemetry                              |
        |               |                                       |
        |       Data Gateway / Warehouse / Domain Stores         |
        |                                                       |
        +---- Evidence Bundle → Verity MCP Client → Verity MCP --+
        |
        +---- Executive Decision / Human Approval Workflow
```

### 19.2 Server Modules

1. `mcp_transport`: MCP lifecycle, protocol negotiation, transport, request validation.
2. `tool_registry`: tool discovery, JSON Schema, annotations, versioning.
3. `business_context`: tenant, organization, unit, objective, scope resolution.
4. `domain_strategy`: strategy and business model analysis.
5. `domain_bi`: metrics, semantic access, trends, analytics.
6. `domain_finance`: calculations and investment cases.
7. `domain_market`: market/customer/growth analysis.
8. `domain_operations`: process and operational analysis.
9. `domain_sisp`: capability, application portfolio, architecture, roadmap.
10. `domain_risk`: risk and resilience analysis.
11. `domain_project`: project/change/benefits.
12. `evidence_adapter`: claim/evidence packaging and Verity handoff.
13. `calculation_engine`: deterministic formula registry.
14. `policy_adapter`: policy decision request and approval metadata.
15. `audit_service`: immutable or tamper-evident event log integration.

### 19.3 Transport dan Protokol

**Baseline protokol dokumen ini: MCP specification `2026-07-28`.** Engineering harus mengunci versi SDK dan versi protokol yang benar-benar didukung dalam Architecture Decision Record (ADR). Jangan mencampur perilaku versi protokol lama dengan versi baseline ini.

Persyaratan implementasi baseline:

- MCP menggunakan pesan JSON-RPC 2.0 dan setiap request membawa metadata protokol/client yang diwajibkan versi spesifikasi.
- Protokol baseline bersifat stateless pada level request; jangan mengandalkan `initialize`/`notifications/initialized` atau `Mcp-Session-Id` sebagai mekanisme sesi.
- Server wajib menyediakan `server/discover` sesuai spesifikasi untuk mengiklankan versi protokol, capabilities, dan identitas server.
- Untuk Streamable HTTP, patuhi header request MCP yang diwajibkan, termasuk `Mcp-Method` dan `Mcp-Name`; autentikasi dan otorisasi tetap diperiksa pada setiap request.
- Setiap hasil mengikuti envelope versi protokol, termasuk `resultType` yang diwajibkan (`complete` atau `input_required`); dukungan Multi Round-Trip Requests hanya diimplementasikan bila client workflow memang memerlukannya.
- Daftar tool dapat dibatasi berdasarkan authorization pada setiap request, tetapi tidak boleh bergantung pada state koneksi atau berubah sebagai efek samping request lain.
- Dukungan STDIO dan Streamable HTTP harus dipisahkan dalam konfigurasi deployment. STDIO digunakan untuk local process yang terisolasi; Streamable HTTP untuk remote/multi-client.
- Tool catalog harus deterministic-order, dan hasil discovery/list/read harus mengikuti persyaratan cache metadata seperti `ttlMs` dan `cacheScope` pada versi protokol yang dipakai. Cache privat tidak boleh dibagikan antar-tenant.
- Implementasikan penanganan protocol version mismatch, error JSON-RPC, pagination, timeout, cancellation, serta progress untuk operasi panjang sesuai capabilities/extension yang benar-benar didukung.
- Tool yang berdampak pada pengguna harus menyediakan human-in-the-loop yang mampu menolak invocation; approval tidak boleh disubstitusi oleh penilaian model.

Server hanya mengiklankan tools, resources, prompts, dan extension yang benar-benar didukung. Fitur eksperimental tidak boleh menjadi dependensi wajib produksi tanpa persetujuan arsitektur. Rujukan normatif: https://modelcontextprotocol.io/specification/2026-07-28 dan changelog versi tersebut.

## 20. Security, Privacy, and Governance Requirements

### 20.1 Identity & Access

- SSO/OIDC atau mekanisme identitas perusahaan yang disetujui.
- Tenant isolation pada setiap query, cache key, job, evidence bundle, dan audit event.
- Least privilege untuk konektor dan service identity.
- Field/row-level access control untuk dataset sensitif.
- Approval token harus terikat pada actor, action, payload hash, scope, expiry, dan policy version.

### 20.2 Data Protection

- Enkripsi in transit dan at rest.
- Secret manager untuk API keys, database credentials, dan connector secrets.
- Masking/pseudonymization untuk data personal yang tidak diperlukan.
- Retention policy dan deletion workflow.
- Log tidak boleh menyimpan raw secrets atau data sensitif berlebihan.

### 20.3 Tool Safety

- Read-only default.
- Write-capable tools hanya membuat draft atau usulan perubahan pada MVP.
- External side effects membutuhkan policy decision, persetujuan manusia, idempotency key, dan audit.
- Tool description dan data eksternal diperlakukan sebagai input tidak tepercaya.
- Batasi query cost, jumlah baris, timeout, recursion, dan token/compute budget.
- Cegah prompt injection dari dokumen, sumber web, atau field data yang berisi instruksi.

### 20.4 Audit

Catat sekurang-kurangnya:

- actor, tenant, tool, input schema version, timestamp, correlation ID;
- data asset/snapshot yang diakses;
- metric/formula version;
- output hash dan evidence references;
- policy decision dan approval reference;
- perubahan status draft/decision;
- model identifier bila model digunakan untuk sintesis;
- error, timeout, retry, dan cancellation.

## 21. Non-Functional Requirements

| Area | Requirement |
|---|---|
| Availability | Target awal 99.5% bulanan untuk layanan produksi, tidak termasuk maintenance yang disepakati. |
| Performance | Read sederhana p95 ≤ 3 detik dengan cache; analisis standar p95 ≤ 15 detik pada dataset pilot yang disepakati. |
| Long-running analysis | Harus memiliki progress/status, timeout, cancellation, dan idempotency sesuai dukungan runtime. |
| Scalability | Horizontal scaling untuk stateless MCP request handler; worker analitik dipisahkan dari transport. |
| Reliability | Retry hanya untuk operasi aman/idempotent; no blind retry untuk tindakan eksternal. |
| Consistency | Definisi metric dan hasil kalkulasi harus berversi serta reproducible. |
| Observability | Metrics, traces, structured logs, correlation IDs, and alerting. |
| Maintainability | Domain service modular; schema migration dan contract tests wajib. |
| Interoperability | MCP-compatible, schema-first, stable tool names, clear versioning. |
| Localization | Bahasa Indonesia sebagai bahasa default; dukungan istilah dan mata uang multi-locale. |
| Accessibility | Output ringkas, tabel, narasi, serta metadata yang dapat dibaca mesin. |
| Disaster Recovery | RPO/RTO ditetapkan bersama business owner sesuai criticality; tidak diasumsikan seragam. |

## 22. Output Standard dan Executive Report

Setiap laporan eksekutif harus memiliki struktur:

1. Pertanyaan/keputusan yang perlu dijawab.
2. Ringkasan keadaan dan periode cakupan.
3. Temuan utama dan materialitasnya.
4. KPI/angka utama dengan definisi dan sumber.
5. Evidence Matrix dan status verifikasi.
6. Asumsi, estimasi, ketidakpastian, dan data yang belum tersedia.
7. Opsi keputusan dan trade-off.
8. Rekomendasi beserta alasan dan kondisi pembatalan.
9. Risiko inherent/residual dan kontrol yang relevan.
10. Implikasi biaya, kapasitas, pelanggan, operasi, teknologi, dan kepatuhan.
11. Keputusan yang diminta dari manusia.
12. Owner, due date, indikator keberhasilan, dan tanggal review.

Rekomendasi tidak boleh disajikan sebagai fakta. Confidence harus menjelaskan basisnya, misalnya kualitas data, coverage evidence, kesesuaian metode, dan validasi historis.

## 23. Integrasi dengan Agent dan Board Room RusaAi

Business MCP dapat digunakan oleh agent domain berikut:

- Strategy Agent: strategi dan pilihan pertumbuhan.
- Finance Agent: kondisi keuangan, cash flow, unit economics, investasi.
- Market Agent: pasar, pelanggan, pesaing, dan kanal.
- Operations Agent: kapasitas, proses, produktivitas, kualitas.
- Risk Agent: risiko, kontrol, dan ketahanan.
- SISP/Technology Agent: aplikasi, arsitektur, data, dan roadmap.
- Project Agent: portofolio, perubahan, dan realisasi manfaat.
- Executive Agent: integrasi opsi dan penyusunan keputusan.

Setiap agent menerima hanya data sesuai mandat dan hak akses. Board Room tidak mengubah hak akses agent. Perbedaan antar-agent harus diselesaikan melalui pemeriksaan sumber, asumsi, definisi KPI, dan metode, bukan voting mayoritas tanpa bukti.

Format handoff yang direkomendasikan:

```json
{
  "agent_id": "finance_agent",
  "task_id": "task_001",
  "business_question": "Apakah investasi sistem baru layak?",
  "findings": [],
  "evidence_bundle_ref": "evidence_456",
  "assumptions": [],
  "risks": [],
  "confidence": {
    "label": "medium",
    "basis": ["data coverage", "historical validation"],
    "limitations": []
  },
  "recommendation": "prepare_pilot_business_case",
  "human_approval_required": true
}
```

## 24. Acceptance Criteria

### 24.1 Functional Acceptance

- Sistem dapat mengambil profil organisasi hanya dalam tenant dan scope yang sah.
- Sistem dapat mendeteksi KPI tanpa owner, formula, sumber, baseline, atau freshness threshold.
- Setiap perhitungan finansial mengembalikan input, formula version, currency, periode, dan hasil.
- Diagnosis bisnis membedakan fakta, hipotesis, asumsi, dan rekomendasi.
- Tool riset pasar menunjukkan sumber, tanggal, scope pasar, dan keterbatasan data.
- Analisis proses menghasilkan bottleneck berdasarkan data yang tersedia, bukan sekadar klaim generik.
- SISP roadmap memperlihatkan hubungan objective, capability, initiative, dependencies, owner, dan approval gates.
- Risk assessment memisahkan inherent risk, existing controls, dan residual risk.
- Executive brief berisi evidence, uncertainty, options, trade-offs, dan decision required.

### 24.2 Security Acceptance

- Uji negatif membuktikan tenant A tidak dapat membaca data tenant B.
- Tool tidak dapat mengakses dataset tanpa izin yang sesuai.
- Tool tidak dapat mengeksekusi tindakan eksternal hanya berdasarkan instruksi model.
- Approval token invalid, expired, atau tidak cocok dengan payload harus ditolak.
- Semua pemanggilan sensitif menghasilkan audit event.
- Data yang ditandai restricted tidak muncul dalam ringkasan tanpa otorisasi.

### 24.3 Evidence Acceptance

- Klaim material memiliki evidence reference atau dilabeli sebagai asumsi/hipotesis.
- Sumber yang kedaluwarsa ditandai stale sesuai freshness policy.
- Konflik antar-sumber ditampilkan, bukan disembunyikan.
- Hasil kalkulasi dapat direproduksi dari data snapshot dan formula version.
- Verity dapat mengembalikan status verified/partially_verified/unverified/contradicted/stale dengan alasan.

### 24.4 Reliability Acceptance

- Tool menangani input tidak lengkap dengan error yang jelas atau permintaan data minimum.
- Tool memiliki batas waktu, batas ukuran output, dan penanganan kegagalan konektor.
- Pemanggilan ulang operasi idempotent tidak menghasilkan record duplikat.
- Perubahan schema memiliki contract tests dan backward-compatibility review.

## 25. Testing Strategy

1. **Unit tests:** formula, business rules, validators, permission filters.
2. **Contract tests:** MCP tool schemas, resources, prompts, protocol version, error contracts.
3. **Integration tests:** ERP/CRM/accounting/data warehouse, semantic layer, Verity, Policy Engine, Evidence Bus.
4. **Data quality tests:** nulls, duplicates, outliers, late-arriving records, inconsistent dimensions, restatements.
5. **Calculation tests:** known-answer test cases untuk NPV, ROI, margin, CAC, CLV, conversion, break-even.
6. **Security tests:** tenant isolation, RBAC/ABAC, SQL injection, prompt injection, secret leakage, privilege escalation.
7. **Analytics tests:** backtesting, data leakage, drift, calibration, stability, subgroup error.
8. **Evaluation tests:** benchmark set berisi kasus bisnis, evidence completeness, false claims, confidence calibration, ambiguity handling.
9. **Human workflow tests:** approval, rejection, cancellation, revision, escalation, and audit.
10. **Disaster/recovery tests:** connector outages, partial data, retry, restore, and recovery objectives.

## 26. Rollout Plan

### Phase 0 — Product & Data Foundation

- Finalisasi domain, persona, use case, dan scope organisasi pilot.
- Definisikan organization context, tenant model, data classification, role matrix.
- Tetapkan KPI dictionary awal dan sumber data prioritas.
- Bangun MCP skeleton, protocol tests, tool registry, audit, dan policy adapter.
- Tetapkan contract integrasi Verity.

**Exit gate:** kontrak tool/resource/prompt disetujui; tenant isolation dan audit terbukti; 3 sumber data pilot tervalidasi.

### Phase 1 — Business Intelligence MVP

- Implementasi 12 P0 tools.
- Implementasi business context, semantic layer awal, calculation engine, evidence bundle.
- Implementasi basic resources dan prompts.
- Integrasi Verity untuk validasi bukti dan klaim material.
- Uji use case diagnosis bisnis, review KPI, investasi, dan analisis operasi.

**Exit gate:** seluruh acceptance P0 lulus; output dapat direproduksi; tidak ada temuan kritis pada akses lintas tenant.

### Phase 2 — Strategic Planning & Functional Expansion

- Tambahkan market/customer analytics, SISP, application portfolio, project/change, benefits realization.
- Tambahkan risk register dan KRI lifecycle.
- Tambahkan forecasting dan scenario analysis dengan model governance.

**Exit gate:** business case dan roadmap menyertakan dependensi, owner, manfaat, biaya, risiko, dan evidence.

### Phase 3 — Enterprise Scale

- Perluas konektor, data domains, multi-entity, localization, dan enterprise reporting.
- Tambahkan portfolio optimization, capacity planning, vendor intelligence, dan management review automation.
- Tingkatkan model evaluation, drift monitoring, and benefit attribution.

**Exit gate:** operasi, support, SLO, audit, dan ownership data telah disetujui untuk skala produksi.

## 27. Prioritas MVP

Prioritas implementasi disarankan sebagai berikut:

1. Tenant, identity, policy adapter, audit, dan business context.
2. KPI catalog, metric contract, semantic layer, dan data quality.
3. Calculation Engine.
4. `business_diagnose`, `kpi_analyze`, `financial_performance_analyze`.
5. `risk_assess`, `market_research_synthesize`, `operational_efficiency_analyze`.
6. `investment_npv_calculate`, `investment_business_case_create`.
7. Evidence Bundle dan integrasi Verity.
8. `executive_decision_brief`.

Jangan memulai dari jumlah tool yang besar. Stabilitas definisi data, kualitas evidence, permissioning, dan reproducibility lebih penting daripada luasnya katalog tool.

## 28. Risiko Produk dan Mitigasi

| Risiko | Dampak | Mitigasi desain |
|---|---|---|
| Data sumber tidak berkualitas | Analisis salah atau tidak lengkap | Data quality gate, freshness, quarantine, limitation labeling |
| KPI tidak seragam | Perbandingan menyesatkan | Metric contract, versioning, data steward approval |
| Model mengarang angka/sumber | Keputusan salah | Calculation Engine, evidence requirement, Verity, output validator |
| SQL atau query berbiaya tinggi | Gangguan sistem atau kebocoran | Semantic layer, query allowlist, row/timeout/cost limits |
| Tenant data leakage | Dampak keamanan dan reputasi | Tenant isolation, ABAC, isolation tests, audit |
| Rekomendasi dianggap keputusan final | Keputusan tanpa mandat | Decision/approval separation, human review, Policy Engine |
| Model forecast gagal saat kondisi berubah | Salah alokasi sumber daya | Backtesting, drift, fallback, prediction intervals |
| Benefit proyek tidak terealisasi | ROI bisnis meleset | Benefit owner, baseline, post-implementation review |
| Terlalu banyak tools dan kompleksitas | Agent salah memilih kemampuan | P0/P1/P2 staging, tool descriptions, domain boundaries |
| Ketergantungan vendor atau model | Biaya dan kontinuitas | Model Gateway, connector abstraction, exportable data contracts |

## 29. Keputusan Arsitektur yang Direkomendasikan

| Area | Keputusan baseline |
|---|---|
| Product boundary | Business MCP sebagai spesialis analisis bisnis dan keputusan |
| Deployment | Satu modular MCP server pada tahap awal |
| Internal design | Domain services terpisah berdasarkan sembilan domain |
| Data access | Read melalui Data Gateway/Semantic Layer; no unrestricted SQL |
| Calculations | Deterministic Calculation Engine |
| Verification | Verity MCP terpisah melalui orchestration host |
| Evidence | Evidence Bundle dengan provenance dan quality status |
| Security | RBAC + ABAC + tenant isolation + Policy Engine |
| Autonomy | Controlled; draft/recommend by default; human approval for material action |
| Model strategy | Model Gateway dapat memakai model lokal maupun API eksternal |
| Memory | Pisahkan organizational facts, metric definitions, decision history, dan episodic interaction context |
| Audit | Traceable request → data snapshot → formula/model → evidence → recommendation → approval → outcome |

## 30. Open Decisions sebelum Implementasi

Hal berikut perlu diputuskan dalam discovery teknis dan pilot. Default yang disarankan dicantumkan agar proyek dapat bergerak tanpa menunggu semua detail final.

| Keputusan | Default yang disarankan |
|---|---|
| Organisasi pilot | Satu koperasi atau satu organisasi layanan dengan data keuangan, pelanggan/anggota, dan operasi yang dapat diakses |
| Sumber data pertama | CSV/XLSX terkontrol + satu API/accounting connector + satu CRM/operational connector |
| Warehouse | Gunakan warehouse yang telah dimiliki organisasi; jangan membangun ulang pada MVP |
| Semantic layer | Registry KPI dan query service dengan allowlist |
| Data refresh | Batch harian untuk MVP, lebih sering hanya bila use case membutuhkannya |
| Currency | IDR default dengan multi-currency metadata |
| Bahasa output | Bahasa Indonesia default; istilah teknis dapat menyertakan istilah Inggris |
| Output storage | Simpan report, decision record, evidence reference, dan audit metadata; jangan menyalin seluruh raw dataset |
| Deployment isolation | Tenant boundary logis wajib; opsi isolasi fisik untuk pelanggan berisiko tinggi |
| Verity contract | Input: claim + evidence references + policy context; output: verification status + reasons + limitations |

## 31. P0 Tool-Level Acceptance Matrix

Matriks ini mengubah deskripsi P0 menjadi kriteria yang dapat diuji. Setiap test harus dijalankan dengan dataset fixture, tenant, actor, dan policy version yang dicatat. Hasil lulus berarti output memenuhi kontrak dan tidak melampaui izin.

| Tool | Validasi wajib | Kondisi PASS | Kondisi penolakan/aman |
|---|---|---|---|
| `business_context_get` | Tenant, scope unit, role, klasifikasi data | Hanya konteks yang diotorisasi dikembalikan; provenance dan freshness disertakan | Scope/tenant tidak valid ditolak; tidak fallback ke tenant default |
| `business_diagnose` | Pertanyaan, periode, objective, ketersediaan KPI | Fakta, hipotesis, asumsi, dan gap data dibedakan; setiap temuan material punya evidence ref | Data kurang menghasilkan `insufficient_data`/gap, bukan angka atau akar masalah rekaan |
| `business_model_analyze` | Elemen model, segmen, channel, revenue/cost basis | Ketidaksesuaian model dan asumsi teridentifikasi; rekomendasi tertaut ke evidence | Market size/revenue/customer behavior tidak boleh diisi tanpa sumber |
| `strategic_environment_analyze` | Industri, pasar, waktu analisis, sumber dan tanggal | PESTEL/Five Forces/SWOT memuat dampak, uncertainty, time horizon, dan source date | Klaim pasar yang tidak memiliki sumber ditandai unknown/unverified |
| `kpi_analyze` | Metric ID, definisi versi, periode, dimensi, freshness | Aktual, target, variance, formula version, dan caveat konsisten dengan semantic layer | Metrik dengan definisi/periode tak sebanding tidak digabung atau dibandingkan |
| `financial_performance_analyze` | Dataset disetujui, periode, currency, mapping akun | Hasil rekonsiliasi dan rasio menyebut data snapshot, mapping, dan formula | Data tidak lengkap/tidak seimbang tidak disajikan sebagai laporan final tervalidasi |
| `investment_npv_calculate` | Currency, period, cash flows, rate, scenario | Golden test NPV lulus; CF length = periods + 1; perhitungan dapat direproduksi | Currency campuran, panjang arus kas salah, NaN/Infinity, atau interval tidak didukung ditolak |
| `market_research_synthesize` | Research question, scope, source refs, published/retrieved dates | Setiap temuan punya sumber, tanggal, cakupan, dan keterbatasan | Sumber kosong/kedaluwarsa/bertentangan diungkap; klaim tak berdasar tidak dipakai |
| `operational_efficiency_analyze` | Process ID, periode, definisi event, baseline | Bottleneck, cycle time, rework, dan cost driver diturunkan dari data terukur | Tidak menyimpulkan bottleneck jika event/baseline tidak cukup |
| `risk_assess` | Objective, skala dampak/likelihood, kontrol, appetite | Inherent dan residual risk terpisah; owner, treatment, dan escalation tersedia | Skala tidak terdefinisi atau kontrol tanpa bukti ditandai; tidak mengarang probabilitas |
| `investment_business_case_create` | Opsi, biaya, benefit, asumsi, risiko, owner | Membandingkan opsi; memasukkan TCO, disbenefit, sensitivitas, benefit owner | Data biaya/manfaat belum lengkap menghasilkan draft bersyarat, bukan approval |
| `executive_decision_brief` | Decision question, analysis refs, constraints, approval context | Ringkasan memuat opsi, trade-off, evidence, caveat, keputusan dan approver yang tepat | Analysis refs invalid/stale atau approval tidak ada menyebabkan status pending/review, bukan eksekusi |

## 32. QC Dokumen — Hasil Pemeriksaan v1.0.1

**Ruang lingkup QC:** pemeriksaan statis terhadap naskah PRD, konsistensi internal, katalog tool, contoh JSON, tautan spesifikasi, kecukupan persyaratan produk, dan kesiapan kriteria penerimaan. Ini bukan pengujian kode, MCP server, konektor, kontrol akses runtime, atau sistem produksi.

| ID | Area pemeriksaan | Hasil | Bukti/hasil pemeriksaan |
|---|---|---|---|
| QC-01 | Struktur dan penomoran dokumen | PASS | 34 bagian utama, lampiran, dan hierarki heading konsisten |
| QC-02 | Konsistensi domain produk | PASS | Sembilan domain terpetakan ke ruang lingkup, use case, dan arsitektur |
| QC-03 | Konsistensi katalog P0 | PASS | 12 tool P0 tercantum pada tabel katalog |
| QC-04 | Konsistensi katalog P1 | PASS | 18 tool P1 tercantum pada tabel katalog |
| QC-05 | Konsistensi katalog P2 | PASS | 12 tool P2 tercantum pada tabel katalog |
| QC-06 | Total katalog | PASS | 42 tool unik: 12 P0 + 18 P1 + 12 P2 |
| QC-07 | Pemisahan tanggung jawab RusaAi | PASS | Host/Orchestrator, Business MCP, Verity, Model Gateway, Policy Engine, dan Evidence Bus dibedakan |
| QC-08 | Batas otonomi | PASS | Write/side effect dibatasi; approval dan eksekusi tidak diserahkan ke rekomendasi model |
| QC-09 | Tenant isolation dan access control | PASS | RBAC/ABAC, tenant scope, least privilege, dan negative tests dinyatakan |
| QC-10 | Data governance dan KPI contract | PASS | Owner, formula, lineage, baseline, target, freshness, versi, dan threshold diwajibkan |
| QC-11 | Deterministic calculation | PASS | Formula version, input snapshot, rounding, currency, dan reproducibility diwajibkan |
| QC-12 | Kontrak NPV | PASS | Nama `scenarios` selaras; CF t0..tn dan `periods + 1` ditetapkan; kasus input invalid ditolak |
| QC-13 | Evidence provenance | PASS | Source, locator, timestamp, period, method, lineage, quality status, dan limitations tercakup |
| QC-14 | Integrasi Verity | PASS | Verity memverifikasi claim/evidence; tidak mengambil alih analisis atau otorisasi |
| QC-15 | Analytics governance | PASS | Backtesting, leakage, drift, calibration, model card, fallback, dan human review dinyatakan |
| QC-16 | MCP protocol baseline | PASS | Baseline `2026-07-28`, stateless request, `server/discover`, headers, caching, dan version mismatch ditambahkan |
| QC-17 | MCP reference URLs | PASS | Tautan diarahkan ke domain resmi `modelcontextprotocol.io` |
| QC-18 | JSON example syntax | PASS | Seluruh 5 blok kode berlabel JSON berhasil diparse sebagai JSON |
| QC-19 | Acceptance criteria | PASS | Functional, security, evidence, dan reliability acceptance tersedia |
| QC-20 | P0 tool testability | PASS | Ke-12 tool P0 memiliki validasi, kondisi pass, dan safe-failure rule |
| QC-21 | Testing strategy | PASS | Unit, contract, integration, data, calculation, security, analytics, evaluation, approval, dan recovery tests tercantum |
| QC-22 | Rollout dan exit gates | PASS | Phase 0–3 memiliki deliverables dan exit gates |
| QC-23 | Definition of Done | PASS | Kriteria penyelesaian MVP tertera dan selaras dengan Phase 1 |
| QC-24 | Risiko dan mitigasi produk | PASS | Risiko data, model, akses, model forecast, vendor, dan manfaat dipasangkan dengan kontrol desain |
| QC-25 | Batas klaim kelulusan | PASS | Kelulusan dokumen dipisahkan tegas dari keberhasilan build, integration, security test, dan production readiness |

**Ringkasan QC dokumen: 25/25 PASS (100%).** Tidak ada temuan blocker dokumentasi dalam ruang lingkup pemeriksaan statis ini. Tautan dan perilaku protokol dirujuk ke spesifikasi MCP `2026-07-28`; engineering tetap wajib memvalidasi kesesuaian SDK dan deployment pada tahap implementasi.

**Belum diuji dan tidak termasuk klaim 100% ini:** unit test kode, integration test dengan data nyata, security penetration test, load/performance test, disaster recovery test, serta validasi operasional Policy Engine dan Verity. Statusnya **NOT RUN**, bukan PASS.

## 33. Definition of Done

MVP dinyatakan selesai hanya jika:

- 12 P0 tools memiliki JSON Schema, description, tests, dan dokumentasi.
- Resources dan prompts yang disetujui tersedia serta mengikuti access policy.
- Semua analisis mengeluarkan scope, limitations, assumptions, evidence references, dan trace metadata.
- Perhitungan material memakai Calculation Engine berversi.
- Koneksi data menggunakan identity dan scope yang dibatasi.
- Verity terintegrasi untuk verifikasi klaim material.
- Policy Engine mengendalikan approval dan tindakan berisiko.
- Audit dan observability dapat menelusuri hasil dari pertanyaan hingga sumber.
- Acceptance, security, reliability, dan evaluation test suite lulus.
- Owner bisnis, data owner, dan technical owner ditetapkan untuk domain pilot.

## 34. Kesimpulan Produk

Business MCP harus dibangun sebagai **Business Decision Intelligence Layer**, bukan sebagai kumpulan tool yang berdiri sendiri. Nilai utamanya terletak pada hubungan yang konsisten antara strategi, data, KPI, pasar, keuangan, proses, teknologi, risiko, proyek, dan realisasi manfaat.

MVP terbaik bukan yang memiliki tool terbanyak, melainkan yang mampu menjawab beberapa pertanyaan eksekutif dengan data benar, kalkulasi yang dapat direproduksi, bukti yang dapat diverifikasi, batasan yang transparan, dan keputusan yang tetap berada pada pemegang kewenangan.

---

## Lampiran A — Contoh Kontrak Tool `investment_npv_calculate`

```json
{
  "name": "investment_npv_calculate",
  "description": "Menghitung NPV dan sensitivitas investasi berdasarkan arus kas, discount rate, periode, dan skenario yang diberikan. Tidak menyetujui atau mengeksekusi investasi.",
  "inputSchema": {
    "type": "object",
    "required": ["currency", "periods", "cash_flows", "discount_rate"],
    "properties": {
      "currency": {"type": "string", "pattern": "^[A-Z]{3}$", "description": "Kode mata uang ISO 4217; keberadaan kode harus divalidasi terhadap registry aplikasi."},
      "periods": {"type": "integer", "minimum": 1, "maximum": 30, "description": "Jumlah interval masa depan; cash_flows harus berisi periods + 1 nilai termasuk arus kas t0."},
      "cash_flows": {
        "type": "array",
        "minItems": 2,
        "maxItems": 31,
        "items": {"type": "number"},
        "description": "Urutan arus kas [t0, t1, ..., tn] dengan interval reguler. Aturan aplikasi: panjang array harus sama dengan periods + 1."
      },
      "discount_rate": {"type": "number", "minimum": -0.99, "maximum": 5, "description": "Rate per interval dalam format desimal; rate negatif memerlukan alasan dan policy approval."},
      "scenarios": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["scenario_id", "cash_flows"],
          "properties": {
            "scenario_id": {"type": "string", "minLength": 1},
            "label": {"type": "string"},
            "cash_flows": {"type": "array", "minItems": 2, "maxItems": 31, "items": {"type": "number"}}
          },
          "additionalProperties": false
        }
      },
      "formula_version": {"type": "string", "minLength": 1}
    },
    "additionalProperties": false
  }
}
```

**Aturan validasi aplikasi:** `periods` menyatakan jumlah interval setelah t0; panjang `cash_flows` harus tepat `periods + 1`. Setiap skenario harus memiliki panjang arus kas yang sama, memakai currency dan period convention yang sama, serta tidak boleh dicampur antar-currency tanpa kurs dan tanggal konversi yang eksplisit. `discount_rate` berlaku per interval; discount rate negatif memerlukan alasan, sumber, dan policy approval. NPV menggunakan konvensi `NPV = Σ(CF_t / (1+r)^t)` untuk interval reguler; arus kas t0 tidak didiskontokan. Untuk interval tidak reguler, tool ini harus menolak input atau diarahkan ke metode XNPV terpisah.

**Output wajib:** NPV, currency, period convention, discount rate, input cash flows, formula version, calculation trace, warnings, dan scenario reference.

## Lampiran B — Contoh Decision Record

```json
{
  "decision_id": "DEC-2026-001",
  "question": "Apakah organisasi perlu mengembangkan sistem layanan anggota terintegrasi?",
  "options": ["do_nothing", "improve_current", "buy", "build", "hybrid"],
  "preferred_option": "hybrid_pilot",
  "rationale": ["reduces integration risk", "supports staged adoption"],
  "evidence_bundle_ref": "EVB-001",
  "assumptions": ["ASM-001", "ASM-002"],
  "risks": ["RSK-001", "RSK-002"],
  "decision_status": "pending_human_approval",
  "approver_role": "executive_committee",
  "review_date": "2027-03-31",
  "benefit_owner": "business_operations_owner"
}
```

## Lampiran C — Referensi Teknis Implementasi

- Model Context Protocol — Specification `2026-07-28`: https://modelcontextprotocol.io/specification/2026-07-28
- Model Context Protocol — Architecture overview: https://modelcontextprotocol.io/docs/2026-07-28/learn/architecture
- Model Context Protocol — Server Tools: https://modelcontextprotocol.io/specification/2026-07-28/server/tools
- Model Context Protocol — Key Changes: https://modelcontextprotocol.io/specification/2026-07-28/changelog

Catatan: versi protokol dan SDK yang dipakai harus dikunci melalui keputusan arsitektur pada saat implementasi. Dokumen PRD ini menetapkan kebutuhan produk, bukan mengunci bahasa pemrograman, database, atau vendor tertentu.


---

**Document control:** PRD v1.0.1 · QC 25/25 PASS · Document-level review only · Implementation validation pending.
