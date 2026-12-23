# Run cloud providers in AgentPulse

See [account configuration](AUTH.md) for cloud use. Real execution requires both server configuration and owner approval. Cloud workspaces persist successful provider answers. The legacy local examples below require explicit AGENTPULSE_STANDALONE=1 with SUPABASE_URL unset on a trusted loopback-only machine.

## First run on Linux or Windows with WSL

Use Python 3.11+ with venv and Node.js 20+. From the extracted AgentPulse folder run the following in Bash.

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

Each card runs an independent task. These providers do not replace the six Ollama stages. A single backend worker permits one concurrent request per provider. The UI waits for the final answer. A timeout does not guarantee the provider stopped billing.

The mock tests need no credentials. Run `.venv/bin/python -m unittest discover -s tests`.
