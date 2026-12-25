#!/usr/bin/env bash
# CI lokal yang sama dengan .github/workflows/ci.yml (tanpa matriks versi).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m compileall -q src tests
python3 -m unittest discover -s tests -v
if grep -RInE '(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY)' src tests examples docs; then
  echo "Pola rahasia ditemukan" >&2
  exit 1
fi
echo "CI lokal PASS"
