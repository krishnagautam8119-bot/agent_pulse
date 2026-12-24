#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
if [ -f .env ]; then set -a; . ./.env; set +a; fi
for key in GEMINI_API_KEY ANTHROPIC_API_KEY PERPLEXITY_API_KEY XAI_API_KEY CODEX_API_KEY; do
  if [[ -z ${!key:-} ]]; then
    read -r -s -p "$key (Enter to skip): " "$key"
    printf '\n'
  fi
  export "$key"
done
if [[ -n "$CODEX_API_KEY" ]]; then export AGENTPULSE_CODEX=1; fi
exec .venv/bin/python -m uvicorn backend.agentpulse.main:app --no-access-log --host 127.0.0.1 --port 8000
