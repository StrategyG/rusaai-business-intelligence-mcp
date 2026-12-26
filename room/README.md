# RusaAi Room MCP
Server MCP stdio `rusaai-room` (12 tool): ruang diskusi multi-AI terstruktur
(Meja Audit Keputusan). Jalur tanpa API: manual tempel-salin, Antigravity
CLI, model lokal. Jalur API opsional BYOA dengan gerbang persetujuan biaya,
cap 5 panggilan, batas harian, idempotency, blokir data PRIVAT dan peserta
non-komersial. Jalankan: `python3 -m rusaai_moderator.mcp_room`
(dari folder room/). Uji: `python3 -m unittest discover -s tests`.
Status: prototipe teruji logika; kualitas diskusi AI sungguhan pilot awal
(uji empiris 27 Des 2026 n=1), belum layak jual umum.
