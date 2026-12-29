# Runbook MCP Business Intelligence dan Marketing

## Pra-deploy dan startup

1. Catat commit, jalankan `bash scripts/ci-local.sh`, dan periksa CI PR
   untuk commit yang sama. Simpan artefak versi sebelumnya dan backup
   SQLite audit yang konsisten menggunakan prosedur yang diuji di
   `tests/test_backup.py`. Verifikasi restore di staging.
2. Siapkan runtime Python 3.11+, direktori dataset yang hanya dapat
   dibaca proses, dan direktori audit SQLite yang dapat ditulis proses.
   Set `RUSA_BI_DATA_DIR`, `RUSA_BI_AUDIT_DB`, dan
   `RUSA_BI_TOKENS_FILE`. File token berisi map digest SHA-256 ke
   identitas dengan `tenant_id`, `actor_id`, `scopes` dan
   `expires_at` opsional dalam detik Unix. Buat token berentropi tinggi,
   simpan token mentah di penyimpanan rahasia, dan batasi izin file hash.
3. Jalankan `PYTHONPATH=src python3 -m rusaai_bi_mcp.serve` dari checkout.
   Default loopback 127.0.0.1:8765. Untuk bind non-loopback, pasang
   `RUSA_BI_TLS_CERT` dan `RUSA_BI_TLS_KEY` serta set allowlist
   `RUSA_BI_ALLOWED_HOSTS` dan `RUSA_BI_ALLOWED_ORIGINS` sesuai staging.
   Gunakan sertifikat tepercaya dan verifikasi hostname saat smoke test.
4. Cek `GET /healthz` 200, lalu `POST /mcp` tanpa token dan dengan
   token salah 401. Dengan kredensial staging, ulangi discover, list,
   dan panggilan seperti di `tests/test_http_server.py`. Endpoint health
   hanya membuktikan proses merespons. Verifikasi kemampuan membaca
   dataset dan menulis audit dengan alur staging secara terpisah.
5. Pantau status HTTP dan galat generik. Log HTTP hanya berisi status
   atau pesan galat tetap. SQLite audit adalah penyimpanan terpisah
   dengan kontrol akses dan retensi sendiri. Rate limit aplikasi
   berlaku per proses dan tenant. Konfigurasikan batas koneksi, timeout,
   dan batas laju global di ingress sebelum hosting publik.

## Rollback

Hentikan rollout atau alihkan lalu lintas ke artefak sebelumnya yang
sudah lolos kebijakan hak katalog. Versi yang masih mengindeks PDF
tanpa pemeriksaan izin tidak layak dikembalikan ke lalu lintas.
Pertahankan database dan backup. Jika versi baru menulis state yang
tidak kompatibel, isolasi trafik, simpan salinan database terbaru,
lalu verifikasi restore di staging sebelum pemulihan. Ulangi health,
auth, isolasi tenant dan smoke call setelah pergantian.

## NOT VERIFIED

Hosting produksi nyata, pilot seller berbayar, lisensi katalog
komersial, rollback pada infrastruktur produksi, dan kompatibilitas
lintas klien MCP pihak ketiga belum terbukti dalam pekerjaan ini.
`search_evidence` selalu abstain sampai kebijakan izin dan sumber
full-text bisa diverifikasi. `RUSA_BI_RAG_DIR` tidak mengaktifkan
indeks di server. Fixture lokal tidak menggunakan data seller nyata.
