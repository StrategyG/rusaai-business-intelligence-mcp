# Growth OS v1 — cloud-only single-stack

Implementasi awal branch feat/growth-os-cloud-v1: modul stdlib
`growth_os.py` (PII Guard upload CSV, scope bi.write, tenant dipaksa dari
token, path per hash tenant, baca dataset anti-IDOR), skema target
PostgreSQL 16 `db/growth_os_pg16.sql` (NUMERIC(18,2) zero-float,
ENABLE + FORCE ROW LEVEL SECURITY), 6 test baru termasuk IDOR 2 akun
(tenant lain membaca dataset_ref sama = 0 baris). Suite: 295 test PASS.

Batas jujur: skema PG16 belum dijalankan ke PostgreSQL live; web console
baru halaman statis + CSP, belum terhubung endpoint HTTP produksi;
belum hosting/pilot. Gerbang tetap 10/13, belum production-ready.
Arsitektur: cloud-only internal-first tenant-ready; hybrid/SaaS target
berikutnya sesudah pilot terbukti.
