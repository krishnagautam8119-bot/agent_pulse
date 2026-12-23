set -eu
export PATH="$PWD/.runtime/node_modules/.bin:$PATH"
export AGENTPULSE_HOSTED=1
export AGENTPULSE_DB=/tmp/agentpulse.db
export AGENTPULSE_CODEX=0
if [ -n "${CODEX_API_KEY:-}" ]; then export AGENTPULSE_CODEX=1; fi
exec python -m uvicorn backend.agentpulse.main:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1 --no-access-log
