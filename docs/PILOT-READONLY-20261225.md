# Pilot Read-Only Terbatas — 25 Desember 2026

**Status: PASS (dataset sintetis). Bukan validasi data organisasi nyata.**

## Cakupan
- Dataset sintetis berlabel: `examples/pilot/transaksi-pilot-sintetis.csv`
  (84 baris, tenant pilot-01 + pilot-02, Okt–Des 2026, seed deterministik).
- Server HTTPS lokal (TLS self-signed), Bearer token tenant pilot-01.
- KPI `revenue_net_monthly` per bulan dibandingkan rekonsiliasi independen
  (`reconciliation.py`, jalur kode terpisah csv+Decimal).
- Adversarial: lintas tenant, token kedaluwarsa, path traversal.

## Hasil (scripts/pilot_readonly.py)
| Periode | Server | Rekonsiliasi | Cocok |
|---|---|---|---|
| 2026-10 | Rp9.753.000 | Rp9.753.000 | ya |
| 2026-11 | Rp14.425.000 | Rp14.425.000 | ya |
| 2026-12 | Rp13.543.000 | Rp13.543.000 | ya |

Total net pilot-01 Rp37.721.000; 42 baris tenant lain dikecualikan;
duplikat transaction_id: tidak ada.
Lintas tenant: `cross_tenant_access_denied`. Token kedaluwarsa: HTTP 401.
Traversal: `dataset_outside_data_dir`. **PILOT PASS.** 135/135 test PASS.

## Batas
Data sintetis membuktikan jalur hitung + isolasi pada skenario ini, bukan
akurasi terhadap data bisnis nyata, semantik refund organisasi, kelengkapan
sumber, atau beban produksi. Pilot data nyata butuh persetujuan pemilik
data, kontrak semantik, dan OAuth sebelum eksposur eksternal.
