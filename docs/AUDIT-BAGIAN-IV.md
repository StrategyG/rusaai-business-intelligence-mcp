# Audit Bagian IV • StrategyG/rusaai-business-intelligence-mcp

Basis main `6b6fc10`, 38 tool pada `src/rusaai_bi_mcp/registry.py` (len ALL_NAMES). BAGIAN-IV.md (133685 byte menurut pemberi tugas) gagal dilampirkan dan **tidak saya baca**. Acuan tunggal ialah ringkasan Bab 15–20 dan Lampiran A–H dalam permintaan. Nama gate, bidang minimum, SLA dan kriteria di bawah adalah usulan lokal. Tidak ada pemetaan huruf lampiran atau sertifikasi terhadap teks buku.

## Matriks setelah perubahan

Skor ketat **20/31 = 64,52%**. Ada 10 PARTIAL dan 1 MISSING. Ini mencakup prosedur usulan dan skema lokal, bukan ukuran kesiapan produksi.

PASS berarti kemampuan minimum yang disebut di baris tersedia dan diuji atau prosedurnya tertulis untuk persyaratan dokumentasi. PARTIAL berarti baru sebagian, MISSING berarti belum ditemukan implementasi yang sesuai. BLOCKED adalah kendala verifikasi tambahan. Setiap baris berbobot satu, hanya PASS mendapat nilai. Penyebut 31 memisahkan RACI dari SLA, dua QC dan dua passport, menggabungkan power dengan MDE serta tiga titik waktu sebagai satu rangkaian.

Nama modul relatif ke `src/rusaai_bi_mcp/`, nama tes relatif ke `tests/` dalam format file.py::metode. A = `affiliate.py::check_gate` dengan kontrak `STAGES`, T = `test_affiliate.py`. §SOP dan §Pilot ada di dokumen ini.

|Bab|Persyaratan|Status|Bukti dan batas|
|---|---|---|---|
|15|SOP|PASS|§SOP dan docs/PILOT-SELLER.md langkah 1–6|
|15|G0–G5|PASS|A, T::test_stages dan T::test_schema memeriksa paket kumulatif, tanpa riwayat transisi|
|15|RACI|PASS|§SOP tabel per gate|
|15|SLA|PASS|§SOP tenggat dan eskalasi usulan|
|16|Arsitektur data|PASS|data_gateway.py → calculation.py, test_vertical_slice.py::test_kpi_end_to_end_hand_computed|
|16|Lineage|PARTIAL|test_data_gateway.py::test_tenant_isolation_and_lineage, T::test_trail. Belum ada ikatan otomatis snapshot ke klaim|
|16|Dashboard affiliate|MISSING|seller_tools.py dan test_seller_tools.py::test_funnel memberi analitik, belum ada panel gate dan KPI affiliate|
|17|Eksperimen kausal|PARTIAL|experiment_tools.py::calculate_incremental_lift, test_experiment_tools.py::test_calculate_incremental_lift_valid. BLOCKED randomisasi lapangan|
|17|Power/MDE|PASS|experiment_tools.py::design_ab_test, test_experiment_tools.py::test_design_ab_test_custom_alpha_power|
|17|Decision rule|PASS|governance_tools.py::check_evaluation_allowed, test_governance_tools.py::test_check_rejected_when_peeking_insufficient_sample dan test_experiment_tools.py::test_evaluate_ab_test_not_significant untuk keputusan statistik|
|18|Evidence Bus|PARTIAL|A dan T::test_abstain menautkan ID lokal. Belum ada distribusi bukti lintas agent|
|18|Deterministic core|PASS|calculation.py, test_vertical_slice.py::test_reproducible_same_result|
|18|Human-in-the-loop|PARTIAL|context_policy_audit.py::verify_approval_token, test_qc_fixes.py::test_token_consumed_once_only. G4 belum mengautentikasi reviewer|
|18|Modularitas MCP|PASS|registry.py dan dispatcher.py, test_registry_dispatcher.py::test_handler_outside_catalog_rejected|
|18|Batas otomasi eksternal|PASS|A selalu execute=false, T::test_stages dan room/tests/test_mcp_room.py::test_api_jalankan_butuh_persetujuan_dan_cap untuk jalur room|
|19|QC fail-closed|PASS|dispatcher.py, test_audit_wiring.py::test_audit_gagal_fail_closed dan T::test_audit_failure|
|19|QC konten|PARTIAL|A, T::test_abstain memeriksa disclosure dan status, belum menilai makna klaim|
|19|QC data|PASS|data_quality.py, test_data_quality.py::test_missing_column_fails dan test_pilot_ops.py::test_preserve_good_snapshot untuk impor seller|
|19|Audit trail|PARTIAL|persistent_store.py, test_audit_wiring.py::test_audit_tercatat_dan_tahan_restart untuk MCP. T::test_trail hanya rantai memori untuk A|
|19|Evaluasi agent|PARTIAL|room/tests/test_api_room.py::test_diskusi_penuh_independen_kritik_sintesis dan evaluations/ranking_benchmark.py menguji alur dan retrieval. BLOCKED label kualitas keputusan nyata|
|20|Blueprint pilot|PASS|§Pilot dan docs/PILOT-SELLER.md|
|20|Stop/revise/scale|PASS|§Pilot dan A, T::test_abstain menahan stop dan revise|
|20|Validasi 30/60/90|PARTIAL|§Pilot memberi protokol. BLOCKED hasil tiga periode|
|20|Definition of Done|PASS|§Pilot daftar syarat penutupan|
|Lamp.|Product Passport|PASS|A G0, T::test_stages, ID, pemilik, kategori|
|Lamp.|Content Passport|PASS|A G3, T::test_abstain, kanal, disclosure, referensi produk dan klaim|
|Lamp.|Evidence Card|PASS|A G1, T::test_abstain, sumber, tanggal, metrik, hasil dan QC|
|Lamp.|Decision Memo|PASS|A G5, T::test_stages, pemilik, konten, alasan dan keputusan|
|Lamp.|Claim Ledger|PARTIAL|A G2, T::test_abstain, satu klaim per paket tanpa indeks versi lintas paket|
|Lamp.|Experiment Pre-registration|PASS|governance_tools.py::register_experiment_plan, test_governance_tools.py::test_register_plan_locks_and_matches_canonical_sha256|
|Lamp.|Policy Register|PARTIAL|A G0, T::test_abstain, satu aturan dengan masa berlaku. BLOCKED izin dan lisensi aktual|

## SOP

Gunakan satu tenant, produk dan klaim per paket. Ikuti impor pada docs/PILOT-SELLER.md. Salin contoh sintetis dari `tests/test_affiliate.py::AffiliateTest.setUp`. Dengan PYTHONPATH=src, impor check_gate dari rusaai_bi_mcp.affiliate dan AuditChain dari rusaai_bi_mcp.context_policy_audit. Panggil `check_gate(gate, records, audit)` dengan objek AuditChain terpisah per tenant, hanya bidang tahap berjalan dan sebelumnya. Simpan export_jsonl() bersama versi paket dalam penyimpanan terbatas. Tahan proses bila penyimpanan gagal. Tanggal mengikuti hari lokal server. Digest tidak menggantikan tanda tangan.

|Gate dan keluaran|R pelaksana|A penanggung jawab|C dikonsultasi|I diberi kabar|SLA hari kerja|
|---|---|---|---|---|---|
|G0 produk dan izin|Operator|Seller|Legal|Editor|2|
|G1 bukti direkonsiliasi|Analis|Seller|Operator|Editor|1|
|G2 klaim didukung|Editor|Legal|Analis|Seller|2|
|G3 konten dan disclosure|Editor|Seller|Legal|Operator|1|
|G4 tinjauan dan ID praregistrasi|Analis|Reviewer|Legal|Seller|2|
|G5 memo hasil|Analis|Seller|Reviewer|Operator|2|

Hitung sejak paket masuk. Saat lewat SLA, R menghentikan proses dan mengeskalasi ke A hari itu. Periksa sumber asli, izin, identitas reviewer dan kecocokan rencana terkunci secara manual sebelum lanjut. Ulangi dari tahap terdampak setelah koreksi. needs_evidence atau galat menahan keputusan. ready_for_review hanya berarti struktur siap ditinjau. Tidak ada publikasi otomatis.

## Pilot

Satu toko dan satu kanal. Hari 30 cocokkan mutasi dan rupiah sampai selisih nol, catat waktu kerja dan uji isolasi. Hari 60 kunci metrik konversi, unit randomisasi, MDE, power, sampel dan aturan analisis sebelum alokasi kontrol/perlakuan. Hari 90 periksa sampel, kontaminasi, lift, signifikansi dan insiden. Catat snapshot, penanggung jawab dan memo di tiap titik.

- Stop segera bila hak kedaluwarsa, akses salah atau klaim terbantahkan. Cabut akses dan laporkan ke pemilik.
- Revise bila bukti kurang, QC gagal atau target tidak tercapai. Jangan mengubah hipotesis setelah melihat hasil untuk rencana yang sama.
- Scale hanya untuk usulan manual bila semua gate lolos, sampel cukup, lift positif minimal MDE dan signifikan menurut rencana, tanpa insiden terbuka dan dengan persetujuan pemilik.
- Definition of Done mensyaratkan tiga catatan periode, rekonsiliasi, bukti QC, keputusan bertanda tangan, verifikasi log dan bukti penghapusan sesuai retensi. Dokumentasikan penutupan dini terpisah bila stop.

BLOCKED untuk pilot aktual, lisensi sumber, hosting terotorisasi dan uji retensi produksi. Tidak ada data nyata, API berbayar, rahasia baru, publikasi atau deployment dalam audit.

## Reproduksi

Pada basis dan branch, `python -m unittest discover -s tests -v` lulus 257 → 262, dan `(cd room && python -m unittest discover -s tests -v)` lulus 14 → 14. Jalankan `python -m compileall -q src tests` dan pemindaian pola dari .github/workflows/ci.yml. CI utama tidak mencakup room.
