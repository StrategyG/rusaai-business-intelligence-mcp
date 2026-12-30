# RusaAI Growth OS

Status: rancangan aplikasi web terpadu, draft di Google AI Studio (QC kritis tampilan 100%: 10/10 modul, 58/58 nama tool resmi, pencarian/filter, 3/3 kalkulator DEMO). Belum publish/deploy, client-side tanpa backend/database/login.

## Fakta terkunci
- MCP aktif terbukti: 58 tool (38 BI/marketing/seller + 20 S17 Sales & CRM), 289 test PASS, CI Python 3.11/3.12/3.13.
- Katalog rancangan gabungan S01-S17: 68 tool; 58 aktif bukan 68.
- Gerbang 10/13 (76,9%) layak pilot terawasi, BUKAN production-ready. Belum hosting permanen, pilot seller berbayar, lisensi katalog 0/37.
- Separation of duties: RusaAi Host routing/policy, Business MCP kalkulasi deterministik, Verity verifikasi bukti/klaim terpisah. Analis bukan auditor.
- Abstain needs_evidence; forecast BASELINE_ONLY; follow-up execute=false.

## 10 kelompok menu
01 Executive Command Center; 02 Market & Product Intelligence (evidence register, claim ledger); 03 Marketing Management (kalender distribusi manual, bukan auto-publishing); 04 Affiliate Operations (rekonsiliasi order/cancel/return/approved/settled; indikator utama komisi bersih settled per cohort matang); 05 Sales & CRM (assignment, SLA, quotation approval, order reconciliation); 06 Finance & Profit Control (gross/net revenue, net contribution, HPP, margin SKU); 07 Experiment & Learning (baseline, MDE, evaluasi); 08 Business Analytics (katalog 58 tool); 09 AI & Automation Center (evidence-based decision, policy check, abstain); 10 Governance & Administration (audit trail, scope, consent, approval, RBAC, tenant).

## Sumber spesifikasi (Notion)
Kecerdasan Bisnis dan Perencanaan Strategis SI; Affiliate Intelligence OS V2.0 (S01-S16); Evidence & Implementation Library; Bagian II; Bagian IV; Seller Profit Control System. S17 Sales & CRM terimplementasi teruji, belum pilot.

## Target arsitektur (belum berjalan)
SaaS + internal, hybrid local-first + cloud, multi-tenant RBAC. Jual hanya sesudah gerbang pilot lulus.
