set -eu
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run build
npm install --prefix .runtime --include=optional --no-audit --no-fund @openai/codex@0.179.0
.runtime/node_modules/.bin/codex --version
