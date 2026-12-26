# Deploy SnapDeploy — RusaAi BI/Marketing MCP

Container: `rusaai-bi-dd7c4` (SnapDeploy Free), repo
`StrategyG/rusaai-business-intelligence-mcp`, branch `feat/deploy-online`,
Auto Deploy aktif, port 8765.

## Redeploy

Dashboard SnapDeploy tidak menyediakan tombol Redeploy/Retry yang
mempertahankan environment variables container. Wizard "Deploy Your
Application" berisiko menimpa env tersimpan, jadi jangan dipakai untuk
redeploy. Jalur yang benar: push commit baru ke branch
`feat/deploy-online`; Auto Deploy membangun image dari commit terbaru
dengan env container yang sama.

## Environment (nama saja, nilai rahasia tidak pernah masuk repo)

- `PORT`, `PYTHONUNBUFFERED`
- `RUSA_BI_TOKENS_JSON` — JSON hash SHA-256 token -> identitas
  (token mentah tidak pernah disimpan di repo/chat)
- `RUSA_BI_TOKENS_FILE`, `RUSA_BI_DATA_DIR`, `RUSA_BI_AUDIT_DB`
- `RUSA_BI_TLS_TERMINATED_BY_PROXY=1` — TLS diterminasi proxy SnapDeploy

Image wajib menyalin folder `data/` (katalog riset); tanpa itu POST
`/mcp` gagal 502 walau `/healthz` ok.

## Verifikasi sesudah deploy

1. `GET /healthz` -> `{"status": "ok"}`.
2. `POST /mcp` terautentikasi Bearer, method `tools/list`, envelope
   `_meta` protokol `2026-07-28`, header `MCP-Protocol-Version` dan
   `Mcp-Method: tools/list` -> 28 tool.
3. Tanpa token -> 401.
