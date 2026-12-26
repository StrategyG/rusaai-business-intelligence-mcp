FROM python:3.12-slim
RUN useradd --create-home --uid 10001 rusaai
WORKDIR /app
COPY src/ /app/src/
COPY examples/ /app/examples/
# Katalog riset ikut paket src/rusaai_bi_mcp/research_catalog.json
# (folder data/ dikecualikan builder karena .gitignore).
ENV PYTHONPATH=/app/src \
    RUSA_BI_HOST=0.0.0.0 \
    RUSA_BI_PORT=8765 \
    RUSA_BI_DATA_DIR=/data/datasets \
    RUSA_BI_AUDIT_DB=/data/audit.db \
    RUSA_BI_TOKENS_FILE=/run/secrets/tokens.json
# Host non-loopback mewajibkan TLS: mount cert/key dan set
# RUSA_BI_TLS_CERT=/run/secrets/tls.crt RUSA_BI_TLS_KEY=/run/secrets/tls.key
USER rusaai
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import os,ssl,urllib.request; s=ssl._create_unverified_context(); urllib.request.urlopen('https://127.0.0.1:8765/healthz', context=s, timeout=3)"
CMD ["python", "-m", "rusaai_bi_mcp.serve"]
