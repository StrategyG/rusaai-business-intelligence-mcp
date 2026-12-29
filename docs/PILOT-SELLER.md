# Pilot seller • satu toko, satu bulan

**Tujuan.** Pemilik toko dan operator mencocokkan omzet neto dengan rekap toko sebelum memakai hasil untuk keputusan. Gunakan data sintetis dahulu. Sepakati izin, penanggung jawab, tenggat penghapusan termasuk backup, dan definisi refund sebelum menyerahkan data nyata.

1. **Seller** menyiapkan ekspor UTF-8 satu baris per mutasi unik. Hilangkan nama, nomor telepon, alamat, akun pembeli dan ID pesanan. Gunakan kode toko samaran. Hapus duplikat di sumber. Nilai refund harus positif. Tanggal mengikuti pembukuan toko.
2. **Operator** menetapkan tenant dari daftar toko yang disetujui. Gunakan token khusus tenant dengan scope `bi.read` dan kedaluwarsa singkat. Kirim token melalui kanal rahasia. Jangan taruh token di chat, URL atau log. Lihat [runbook](RUNBOOK.md#operasi-pilot).
3. **Operator** impor ke staging. Cocokkan jumlah baris diterima dengan ekspor. Bila ada penolakan, perbaiki baris di sumber dan ulangi validasi sebelum mengganti snapshot aktif. Catat SHA-256. Jangan menyimpulkan omzet dari data parsial.
4. **Seller** minta `kpi_analyze` dengan argumen di bawah melalui klien MCP terautentikasi. Bandingkan dengan `financial_performance_analyze` menggunakan dataset dan periode sama serta `currency` IDR sebagai pengganti `metric_id`.
5. **Bersama** cocokkan jumlah mutasi dan rupiah. Rumusnya completed dikurangi refunded, pending dan cancelled dikecualikan. Contoh ini menghasilkan Rp430. HPP, pajak dan biaya iklan tidak dihitung. Bila berbeda atau `needs_evidence`, hentikan keputusan dan periksa periode, tenant, refund serta penolakan.
6. **Akhiri** dengan mencatat selisih, waktu yang dihemat dan keputusan pemilik. Bila terjadi akses tak sesuai, hentikan akses, cabut token dan restart layanan, lalu hubungi penanggung jawab. Saat pilot selesai hapus ekspor, snapshot dan backup sesuai jadwal yang disepakati.

```csv
date,amount_idr,status,unit
2026-01-01,500,completed,shop
2026-01-02,70,refunded,shop
```

```json
{"metric_id":"revenue_net_monthly","period":"2026-01","dataset_ref":"seller.csv"}
```

[Gerbang sebelum produksi](STATUS-PRODUKSI.md#skor-gerbang)
