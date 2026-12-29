FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
WORKDIR /app
RUN mkdir -p /data/datasets && chown -R 10001:10001 /data
COPY --chmod=0444 src/rusaai_bi_mcp/*.py /app/src/rusaai_bi_mcp/
COPY --chmod=0444 data/research_catalog.json /app/data/
RUN chmod 0555 /app/src /app/src/rusaai_bi_mcp /app/data
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 \
    RUSA_BI_HOST=127.0.0.1 RUSA_BI_PORT=8765 \
    RUSA_BI_DATA_DIR=/data/datasets RUSA_BI_AUDIT_DB=/data/audit.db \
    RUSA_BI_GOV_DB=/data/governance.db RUSA_BI_TOKENS_FILE=/run/secrets/tokens.json
USER 10001:10001
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['RUSA_BI_PORT']+'/healthz',timeout=3).close()"
CMD ["python", "-m", "rusaai_bi_mcp.serve"]
