# PRD: RusaAi Customer Discovery — MCP + Skill + Agent AI

Versi dokumen: 1.0 · 25 Desember 2026 · Status: DRAFT untuk persetujuan user
Pemilik keputusan: user (Tuan Muda). Dokumen ini bukan izin eksekusi outreach,
publish, atau pengeluaran apa pun.

## 1. Ringkasan

Paket tiga lapis untuk mencari pelanggan **berdasarkan kebutuhan terverifikasi**,
bukan tebakan profil:

1. **MCP** (`rusaai-business-intelligence-mcp`, sudah ada, 16 tool, protokol
   2026-07-28): lapisan data dan hitungan deterministik. Menjawab hanya dari
   evidence; tanpa evidence menjawab `needs_evidence`.
2. **Skill** (`customer_discovery_tergerbang`, baru, dari template skill custom):
   metode pakai-ulang wawancara masalah, kualifikasi, dan eksperimen batch kecil.
3. **Agent AI** (RusaAi host + worker): orkestrasi — menyusun daftar prospek,
   draf pertanyaan, mencatat balasan, menyaring, menyiapkan penawaran —
   **berhenti di gerbang persetujuan user sebelum kontak eksternal apa pun**.

Pelajaran pemicu PRD ini (25 Des 2026): batch DM Instagram penawaran audit
dikirim ke akun bisnis publik tanpa bukti kebutuhan per prospek, lalu ditarik
atas perintah user. Urutan itu dibalik oleh PRD ini.

## 2. Masalah

- Seller marketplace tidak yakin laba bersih sebenarnya sesudah refund, iklan,
  dan biaya platform (hipotesis masalah, belum terverifikasi pasar).
- Outreach berbasis profil = tebakan: tidak membuktikan masalah, pengambil
  keputusan, atau kemauan membayar.
- Klaim AI tanpa bukti angka tidak dipercaya pelanggan; angka harus dapat
  ditelusuri baris per baris.

## 3. Tujuan dan ukuran keberhasilan

| Ukuran | Target pilot | Bukti |
|---|---|---|
| Prospek batch pertama | 10 | daftar + alasan saring tercatat |
| Balasan pertanyaan masalah | dicatat, tanpa target paksa | log balasan |
| Mengaku masalah | ≥3 dari 10 untuk lanjut | kutipan balasan |
| Mau audit berbayar | ≥1 | persetujuan tertulis prospek |
| Transfer lunas | ambang rapat 25 Des: ≥3 dari 30 untuk skala | bukti transfer + FIN-01 |
| Kontak tanpa persetujuan user | 0 | log gerbang |

North Star tetap uang Diterima terekonsiliasi FIN-01 + payout-bank.
Minat, pujian, dan klik bukan pendapatan.

## 4. Non-tujuan

- Bukan prospecting massal/spam; bukan DM penawaran dingin.
- Bukan funnel WA/CS closing otomatis.
- Bukan klaim halu 0%, production-ready, atau jaminan hasil.
- Bukan pengganti gerbang QC, Master Strategy, atau persetujuan user.
- Jasa audit kreator tetap di luar strategi (keputusan 16 Des 2026).

## 5. Arsitektur

```
User (persetujuan per batch)
   │
RusaAi Agent (host/orchestrator)
   ├── Skill customer_discovery_tergerbang  (metode)
   ├── MCP BI (16 tool)                     (data + hitungan)
   ├── MCP Verity (7 tool)                  (verifikasi file/bukti)
   └── Worker (Gemini Neon / sub-agen)      (riset, draf)
ChatGPT Berpikir = pendapat kedua QC marketing (ringkasan anonim)
```

Prinsip: agent menyiapkan sampai titik keputusan; user memutuskan kontak,
harga final, dan pengiriman. Produsen tidak meloloskan hasil sendiri.

## 6. Lapisan MCP (sudah terverifikasi 25 Des 2026)

- 16 tool BI + katalog riset, resources, prompts; 188/188 test PASS.
- `kpi_analyze`/`financial_performance_analyze`: laba/pendapatan bersih dari
  CSV terkontrol, isolasi tenant, rekonsiliasi independen cocok.
- `business_diagnose`/`executive_decision_brief`: `needs_evidence` tanpa bukti.
- Audit persisten, scope per tool, OAuth resource server (POC, belum audit).
- Batas: data contoh/sintetis; semantik keuangan data nyata belum disetujui
  pemiliknya; hak komersial katalog 0/18.

Kebutuhan baru MCP untuk discovery (P1, belum dibangun):
`prospect_log` (catat status prospek + bukti balasan, tenant-isolated),
`discovery_metrics` (funnel batch: kirim→balas→mengaku→audit→transfer).
Tool tulis hanya dengan approval server-side terikat hash argumen.

## 7. Lapisan Skill: `customer_discovery_tergerbang`

Dibuat dari `~/workspace/custom-skills/template_skill_custom/` sesuai konvensi
23 Des 2026. Isi metode:

1. **Intake**: satu masalah, satu segmen, kriteria saring tertulis, cap batch.
2. **Pertanyaan masalah dulu**: satu pertanyaan, tanpa penawaran, tanpa harga.
3. **Saring dari balasan**: hanya yang mengaku masalah yang lanjut; sisanya coret.
4. **Penawaran sesudah pengakuan**: hasil kecil berbayar, harga hipotesis
   Rp299.000 (keputusan final user), bukti hitungan dapat diperiksa.
5. **Batch kecil terukur**: mulai 10; decision rule tertulis sebelum jalan
   (lanjut/pivot satu unsur/stop); 0 mengaku masalah = ganti masalah.
6. **Gerbang**: persetujuan user per batch + isi pesan dilihat user sebelum
   kirim; QC marketing pendapat kedua ChatGPT anonim; status
   PASS/FAIL/BLOCKED/NOT VERIFIED.

Skill menyimpan metode, bukan data prospek/pribadi/rahasia.

## 8. Lapisan Agent AI

| Peran | Tugas | Dilarang |
|---|---|---|
| RusaAi host | pecah tugas, gabung hasil, jaga gerbang | kontak eksternal tanpa persetujuan |
| Worker riset | daftar prospek + alasan saring dari sumber publik | mengarang kebutuhan/kontak |
| Worker draf | pertanyaan masalah + penawaran | klaim tanpa bukti, urgensi palsu |
| MCP BI | hitung angka audit | angka tanpa data |
| Verity | verifikasi file/bukti hasil | — |
| ChatGPT | kritik QC marketing anonim | keputusan final |

Alur: intake → daftar 10 + draf → **persetujuan user** → kirim pertanyaan →
catat balasan → saring → draf penawaran → **persetujuan user** → audit →
ukur → evaluasi → ulangi/pivot/stop.

## 9. Keamanan dan kepatuhan

- Kontak eksternal hanya sesudah persetujuan eksplisit user per batch
  (cakupan + jumlah + isi pesan).
- Data prospek minimal, sumber publik, tanpa data pribadi sensitif;
  berhenti menghubungi yang menolak; hormati aturan platform.
- Data keuangan pelanggan: read-only, subset minimal, isolasi tenant,
  tidak dikirim ke AI eksternal; ringkasan anonim saja untuk QC.
- Pembiayaan Rp0; pengeluaran apa pun persetujuan eksplisit terpisah.

## 10. Acceptance criteria

- [ ] Skill terdaftar terbaca pencarian skill + uji satu tugas kecil PASS.
- [ ] Daftar 10 prospek dengan alasan saring + draf pertanyaan disetujui user
      sebelum pengiriman pertama.
- [ ] Log funnel batch lengkap (penyebut jelas) sesudah batch pertama.
- [ ] 0 kontak tanpa persetujuan; 0 klaim tanpa bukti.
- [ ] Keputusan lanjut/pivot/stop dari decision rule, bukan perasaan.

## 11. Risiko

| Risiko | Mitigasi |
|---|---|
| Masalah hipotesis salah | batch 10, stop rule, ganti masalah |
| Platform membatasi DM | batch kecil, pertanyaan bukan spam, kanal resmi |
| Data pelanggan sensitif | subset minimal, read-only, tenant isolation |
| Agent mengarang kebutuhan | bukti balasan wajib, Verity, QC independen |
| Harga tidak diterima | hipotesis diuji transfer nyata, pivot satu unsur |

## 12. Tahapan

1. **Fase 0 (dokumen ini)**: persetujuan user atas PRD.
2. **Fase 1**: buat skill dari template + uji tugas kecil.
3. **Fase 2**: daftar 10 prospek + draf pertanyaan → persetujuan user.
4. **Fase 3**: batch pertama, catat funnel, evaluasi decision rule.
5. **Fase 4**: tool MCP `prospect_log`/`discovery_metrics` bila batch terbukti
   layak diulang; sebelum itu catatan terstruktur cukup.

## 13. Keputusan yang menunggu user

1. Setujui PRD ini sebagai dasar Fase 1?
2. Masalah pertama tetap laba bersih seller, atau ganti?
3. Harga hipotesis audit Rp299.000 dipertahankan?
