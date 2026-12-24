#!/bin/bash
# Run in an isolated checkout. Never source .env or connect to an existing DB.
set -eu
cd "$(dirname "$0")/.."
mkdir -p .runtime
py=.venv/bin/python
if ! "$py" -c 'import playwright, psycopg_pool, fastapi, yaml, PyQt6.QtWebEngineWidgets' 2>/dev/null; then
  py=.runtime/qa-venv/bin/python
  if [ ! -x "$py" ]; then python3 -m venv .runtime/qa-venv; fi
  "$py" -m pip install -q -r backend/requirements-test.txt playwright PyQt6-WebEngine PyYAML
fi
if [ ! -x frontend/node_modules/.bin/vite ] || [ ! -d frontend/node_modules/@supabase/supabase-js ]; then
  npm --prefix frontend ci --no-audit --no-fund
fi
if [ -z "${QA_PG_BIN:-}" ]; then
  if command -v initdb >/dev/null && [ -x "$(dirname "$(command -v initdb)")/postgres" ]; then
    QA_PG_BIN=$(dirname "$(command -v initdb)")
  else
    target=$(node -p 'process.platform+"-"+process.arch')
    QA_PG_BIN="$PWD/.runtime/node_modules/@embedded-postgres/$target/native/bin"
    if [ ! -x "$QA_PG_BIN/initdb" ]; then
      npm install --prefix .runtime --no-audit --no-fund --ignore-scripts "@embedded-postgres/$target@19.0.0-beta.20"
    fi
  fi
fi
export QA_PG_BIN
exec "$py" -m scripts.qa "$@"
