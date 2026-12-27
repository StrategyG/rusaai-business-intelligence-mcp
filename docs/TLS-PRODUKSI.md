# Kesiapan TLS produksi

Status: kode siap, sertifikat produksi BLOCKED (butuh domain + CA/ACME).

- Server: TLS langsung min 1.2, HTTP polos non-loopback ditolak,
  `validate_tls_certfile()` menolak sertifikat kedaluwarsa/tidak terbaca
  saat startup (fail-closed), teruji `tests/test_tls.py`.
- Di balik proxy tepercaya: `RUSA_BI_TLS_TERMINATED_BY_PROXY=1` hanya
  bila proxy benar-benar mengakhiri TLS dan jaringan internal aman.
- Langkah produksi (user): domain nyata -> ACME (mis. Let's Encrypt)
  -> pasang `RUSA_BI_TLS_CERT`/`RUSA_BI_TLS_KEY` -> rotasi sebelum
  kedaluwarsa (pantau `days_left`, alarm <14 hari) -> uji klien resmi.
- Self-signed hanya untuk uji lokal; bukan bukti TLS produksi.
