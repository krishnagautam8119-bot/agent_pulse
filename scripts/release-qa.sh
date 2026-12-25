#!/bin/bash
# Run from a fresh local checkout without credentials.
set -eu
cd "$(dirname "$0")/.."
test ! -f .env || { echo 'Use a clean clone without .env'; exit 1; }
bash scripts/qa.sh
py=.venv/bin/python
if ! "$py" -c 'import playwright, psycopg_pool, fastapi, yaml, PyQt6.QtWebEngineWidgets' 2>/dev/null; then
  py=.runtime/qa-venv/bin/python
fi
npm install --prefix .runtime/review --no-audit --no-fund --ignore-scripts axe-core@4.11.1
"$py" -m playwright install firefox webkit
exec "$py" -m tests.release_matrix
