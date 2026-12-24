# Run Codex in AgentPulse V6

See [account configuration](AUTH.md) for cloud use. Real execution requires both server configuration and owner approval. Cloud workspaces persist successful provider answers. The legacy local examples below require explicit AGENTPULSE_STANDALONE=1 with SUPABASE_URL unset on a trusted loopback-only machine.

## Quick start on Linux or Windows with WSL

1. Install Python 3.11+ with venv and Node.js 20+. In the extracted project directory run the following in Bash. Ollama is optional for Codex.

```bash
npm install -g @openai/codex
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

2. Start the backend in that same directory. Paste a project API key at the hidden prompt. Keep it out of source code and browser settings.

```bash
read -rsp 'OpenAI API key: ' key
echo
AGENTPULSE_CODEX=1 CODEX_API_KEY="$key" .venv/bin/python -m uvicorn backend.agentpulse.main:app --host 127.0.0.1 --port 8000
unset key
```

3. Open http://127.0.0.1:8000/#integrations and choose Check configuration. This checks the opt-in flag, CLI and key presence only. Run a small paid test such as “Suggest two tests for a Python function that reverses a string.” Keep the panel open for the answer. Switch to External telemetry and open Traces to see the run.

## Scope

Each request uses a fresh temporary directory and ephemeral Codex CLI session with a read-only sandbox, shell tool disabled and web search disabled. Paste relevant code into the task. No repository is mounted for editing. The CLI chooses its default model. A run has a 180 second deadline and the app accepts one at a time per server process. Use a single worker. API charges may apply. Zero dashboard cost means unpriced here. Usage is recorded for completed turns only.

AgentPulse stores start, finish, workflow status, elapsed time, token counts and sanitized failures. It does not save the prompt or answer in SQLite. Submitted text is sent to OpenAI. Avoid secrets. If the CLI fails, check that your installed version supports the flags in backend/agentpulse/codex.py and that the API project has access and quota.

Run the mock integration test with `.venv/bin/python -m unittest discover -s tests -p test_codex.py`. It uses a temporary fake executable on POSIX and makes no paid calls.
