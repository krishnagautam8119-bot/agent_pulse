# Run cloud providers in Tracevilo

See [account configuration](AUTH.md) for cloud use. Real execution requires both server configuration and owner approval. Cloud workspaces persist successful provider answers. The legacy local examples below require explicit AGENTPULSE_STANDALONE=1 with SUPABASE_URL unset on a trusted loopback-only machine.

## First run on Linux or Windows with WSL

Use Python 3.11+ with venv and Node.js 20+. From the extracted Tracevilo folder run the following in Bash.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
bash scripts/providers.sh
```

Enter a key at each hidden prompt or press Enter to skip that provider. The script keeps your keys in memory for this session. Stop with Ctrl+C. Next time just run the last command. Ollama is optional. For Codex, install the CLI as described in [CODEX.md](CODEX.md).

| Provider | Server variable | Default | Optional override |
|---|---|---|---|
| Google Gemini | GEMINI_API_KEY | gemini-helium | GEMINI_MODEL |
| Anthropic Claude | ANTHROPIC_API_KEY | claude-sonnet-4-6 | CLAUDE_MODEL |
| Perplexity Agent API | PERPLEXITY_API_KEY | fast | PERPLEXITY_EFFORT |
| Grok | XAI_API_KEY | grok-4.7 | GROK_MODEL |
| OpenAI Codex | CODEX_API_KEY | CLI default | enable with AGENTPULSE_CODEX=1 |

The script also accepts exported variables. For example, to override the default, run `CLAUDE_MODEL=your-model-id bash scripts/providers.sh`. Use a model supported by the corresponding endpoint and your account.

## Verify a provider

1. Open http://127.0.0.1:8000/#integrations and select Check configuration on the provider card. This checks key presence only. It does not verify quota or model access.
2. Run a short task like “Reply with the word ready.” Each click sends your prompt to one selected provider and may incur charges. Perplexity can use web search. Avoid sensitive data.
3. Keep the card open for the answer. For the saved record, switch to External telemetry and open Traces. Look for the matching trace ID. The dashboard stores timings, status, reported token counts and sanitized errors. Missing usage is represented by zero in storage and a dash on the card. Cost is unpriced. Prompts and answers are not saved to SQLite by these routes.

Each integration card runs an independent task. Managed workflows can optionally select the operator-approved Gemini, Claude or Grok model for any of the six stages (see below). A single backend worker permits one concurrent request per provider. The UI waits for the final answer. A timeout does not guarantee the provider stopped billing.

The mock tests need no credentials. Run `.venv/bin/python -m unittest discover -s tests`.

## Managed workflows: choose a model for each agent

The signed-in console exposes **Managed AI → New workflow** (the standalone
console retains the Local AI label). Add your task, select the same model for all
six roles or choose an individual provider/model per role, acknowledge cloud
charges if applicable, then launch. Only approved, configured models appear.
No new database migration is required: an immutable canonical model plan is
stored in the existing private workflow record, and each span identifies the
provider and requested model. Selective retry reuses upstream outputs and keeps
the original model assignments. A revoked provider or model blocks a new
attempt instead of silently substituting a model.

**Cloud managed execution is disabled by default.** If the workspace owner
accepts up to six billable sequential model calls per launched workflow, set
`AGENTPULSE_MANAGED_CLOUD=1` on the backend. Existing
`AGENTPULSE_ALLOWED_USERS`, `AGENTPULSE_PROVIDERS`, and daily launch limits
still apply. Configure provider-side spending caps. Explicitly enabled provider
credentials remain server-side in existing secret variables; the UI does not
accept or disclose API keys. Gemini, Claude and Grok use their configured
default model IDs; optional `GEMINI_WORKFLOW_MODELS`,
`CLAUDE_WORKFLOW_MODELS`, and `GROK_WORKFLOW_MODELS` accept comma-separated
additional operator-approved model IDs. Ollama uses the configured, installed
local model. Codex CLI and Perplexity retain their independently launched
integrations; they are not managed model choices.

The launch quota counts attempts, not individual provider calls or dollars.
Cloud pricing is unpriced in telemetry, not zero; missing token reports remain
unknown. External billing may continue after cancellation or timeout. Cloud
responses are task data and may be sent to subsequent selected providers as
bounded handoffs; avoid secrets and personal data. No provider is invoked by
the guest simulation. Run the offline mock regression suite before deploying:

```sh
.venv/bin/python -m unittest tests.test_workflow_models -v
npm --prefix frontend run build
```
