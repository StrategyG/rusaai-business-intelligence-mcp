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
   `expires_at` wajib dalam detik Unix. Buat token berentropi tinggi,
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

## Operasi pilot

### Impor dan pemulihan

CLI hanya untuk operator tepercaya yang memiliki izin filesystem. Tidak ada endpoint tulis atau path upload MCP. Jalankan dari root repo sebagai pemilik data dengan umask 077. Gunakan direktori terpisah untuk input, snapshot dan backup. Untuk sumber CSV lihat [contoh](PILOT-SELLER.md). JSON berupa array objek, misalnya `[{"date":"2026-01-01","amount_idr":500,"status":"completed","unit":"shop"}]`.

- UTF-8, CSV satu baris fisik per record dengan header unik. Hanya empat field di contoh dan opsional tenant_id yang harus cocok dengan argumen operator. Kode tenant dan unit 1–64 karakter ASCII alfanumerik, garis bawah atau tanda hubung. Tanggal kalender YYYY-MM-DD, IDR integer 0–10¹². Status completed, refunded, pending atau cancelled.
- Batas 100.000 baris, 16 MiB masing-masing untuk input dan snapshot. CSV memakai nomor baris mulai 2, JSON indeks mulai 1. Rejected hanya memuat nomor dan alasan. Struktur file rusak, header salah, batas terlampaui atau nol baris valid menggagalkan impor. Baris valid lainnya tetap masuk bila ada penolakan individual. Tidak ada deduplikasi otomatis.
- File hasil hanya menyimpan lima kolom tersebut. Gunakan staging terisolasi. Terbitkan ke root aktif setelah laporan bersih dan rekonsiliasi. Impor merupakan snapshot penuh. Penggantian atomik memerlukan `--replace` secara eksplisit. Backup lama dulu. Simpan digest asli secara terpisah di tempat tepercaya. Checksum mendeteksi perubahan, tidak mengautentikasi pembuatnya.

```bash
umask 077
export PYTHONPATH=src
python -m rusaai_bi_mcp.seller_data import shop1 /private/orders.csv --root /private/stage
python -m rusaai_bi_mcp.seller_data backup shop1 /vault/shop1.snapshot --root /private/stage
# Isi DIGEST dari laporan backup yang disimpan terpisah.
python -m rusaai_bi_mcp.seller_data restore shop1 /vault/shop1.snapshot --root /private/recovery --digest "${DIGEST:?}"
```

Ulangi KPI pada recovery dan cocokkan SHA-256 serta nominal sebelum memulihkan ke root aktif. Restore menolak tenant salah, snapshot nonkanonis atau digest berbeda. Untuk volume Compose gunakan direktori transfer privat milik UID container di luar repo, misalnya `docker compose run --rm --no-deps -v /vault:/transfer:ro app python -m rusaai_bi_mcp.seller_data restore shop1 /transfer/shop1.snapshot --digest "${DIGEST:?}"`. Untuk backup gunakan mount transfer khusus yang bisa ditulis. Enkripsi media, batasi retensi. Audit dan governance adalah database lintas tenant, cadangkan terpisah lewat backup_sqlite, bukan sebagai bagian ekspor seller.

### Compose lokal tanpa langganan

Pakai host milik sendiri dengan Docker Compose v2. Tidak memerlukan API berbayar. Listrik, domain, sertifikat, media backup dan hosting eksternal tidak dijamin gratis. Salin .env.example menjadi .env, lalu sesuaikan berikut.

| Variabel | Arti |
|---|---|
| MCP_HOST | Host DNS huruf kecil tanpa port, cocok SAN sertifikat. Mengisi RUSA_BI_ALLOWED_HOSTS. |
| MCP_BIND / MCP_PORT | Default 127.0.0.1 / 8443 di host, hanya TLS proxy. |
| MCP_ORIGINS | Daftar origin browser lengkap dipisah koma untuk RUSA_BI_ALLOWED_ORIGINS. Kosong menolak request ber-Origin. |
| MCP_SECRETS | Direktori absolut di luar repo berisi tokens.json, fullchain.pem dan privkey.pem. |
| RUSA_BI_HOST / RUSA_BI_PORT | Dalam Compose tetap 127.0.0.1 / 8765, namespace jaringan bersama Nginx. |
| RUSA_BI_DATA_DIR / RUSA_BI_AUDIT_DB / RUSA_BI_GOV_DB | Volume state pada /data, masing-masing datasets, audit.db dan governance.db. |
| RUSA_BI_TOKENS_FILE | /run/secrets/tokens.json, mount read-only. |
| RUSA_BI_TLS_CERT / RUSA_BI_TLS_KEY | Hanya untuk serve mandiri dengan TLS langsung, kosong pada Compose. Healthcheck image memakai HTTP loopback. |

Gunakan direktori privat. Beri UID 10001 akses baca file mount melalui ownership atau ACL sesuai pemetaan UID Docker, termasuk deploy/nginx.conf. Jangan buka akses kunci ke semua pengguna. Buat bearer acak minimal 32 byte dengan pengelola rahasia. Format tokens.json adalah objek dengan kunci SHA-256 hex lowercase dari teks bearer, nilai objek berisi tenant_id, actor_id, scopes berupa array nonkosong dari bi.read dan/atau research.read, serta expires_at epoch detik. Restart setelah rotasi. File lama tanpa expiry atau wildcard ditolak. Registry eksperimen lama tanpa identitas tenant tidak diadopsi otomatis. Arsipkan database lama dan rekonsiliasi pemilik serta histori evaluasi sebelum melanjutkan eksperimen.

```bash
bash scripts/container_check.sh
docker compose config -q
# Hanya saat peluncuran lokal disetujui dan mount telah tersedia
docker compose up -d --build
docker compose ps
```

Periksa TLS dengan CA tepercaya di https://localhost:8443/mcp sesuai host. POST tanpa token harus 401. Endpoint /healthz hanya internal. Smoke test script menjalankan image terisolasi dan nginx -t dengan sertifikat sementara. Pengujian tersebut tidak mencakup jaringan Compose live, pembaruan sertifikat atau volume produksi.

### Bukti beban dan audit internal

`python scripts/load_local.py` pada Python 3.12.14, Linux, satu proses HTTP loopback, empat worker klien, satu tenant, 100 transaksi sintetis unik, 120 POST MCP kpi_analyze tanpa pemanasan. Tiap respons dicek Rp5.050 dan rantai audit SQLite diverifikasi. Satu pengukuran menghasilkan **227,690 req/s sukses, p95 25,982 ms (nearest rank), 0/120 error**. Probe terpisah ke-121 mendapat 429. Pembatas sliding window 120 per 60 detik per tenant per proses, setara rata-rata 2 req/s berkelanjutan per tenant. Angka burst tidak mencakup TLS, reverse proxy, jaringan luar atau beban panjang. Ukur ulang sebelum menetapkan SLO.

Review kode menemukan expiry non-finite, scopes ambigu, header ganda, metadata CSV lintas tenant dan namespace eksperimen global. Regresi di test_pilot_ops, test_http_server dan test_vertical_slice. HTTP mencatat status, audit SQLite menyimpan hash payload dan identitas operator, Nginx mematikan access log. Batasi akses ke database dan jangan taruh PII pada kode atau hipotesis. Runtime Python tetap stdlib, image dipatok digest. Belum ada pemindaian CVE image atau audit independen. Tinjau ulang digest saat patch upstream tersedia.
