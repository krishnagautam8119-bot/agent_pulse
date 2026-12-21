# AgentPulse on Render

Use a fresh branch or private repo with render.yaml at its root. Connect that branch through New → Blueprint in Render and review the free web service. Keep the generated AGENTPULSE_PASSWORD private. Sign in at /owner as admin with that value from Environment. The public /api/health endpoint returns service status only.

For a manual web service choose Python, free instance, build command `bash scripts/render-build.sh`, start command `bash scripts/render-start.sh`, health check /api/health. Set a strong random AGENTPULSE_PASSWORD of at least 16 characters in Render, and set the Python and Node versions from render.yaml.

Simulation works without model keys. Add only desired credentials in the service Environment. Use GEMINI_API_KEY, ANTHROPIC_API_KEY, PERPLEXITY_API_KEY, XAI_API_KEY or CODEX_API_KEY. Never commit secrets or copy personal CLI login files. Codex on this server uses API billing. Ollama on your laptop is unavailable here. Keep this single-user dashboard private. Anyone with the password can run paid requests and read traces.

Verify the health endpoint, the visitor request screen and owner login, the dashboard connection, then a simulated run and its trace. The database is temporary and does not include laptop history. Export important results before a restart or redeploy. The password protects the console, not separate customer accounts.

## Request-only viewer access

The landing screen is public. The dashboard, streams and data require approval. Visitors submit a name and send the displayed request code to the owner via an existing trusted channel. Names are unverified. The code identifies the browser request and is not a login password.

Open /owner, sign in as admin, and refresh to see new requests. Compare the code with the known contact before approving. Use Deny to remove a pending request or Revoke to stop access. No email notifications are sent. The visitor clicks Check access in the same browser. An approved viewer can see all shared dashboard data and traces, including any sensitive information already present, but cannot launch workflows or change data. Never share the owner password. Use separate browser profiles for owner and viewer testing.

Approval lasts up to 24 hours. A restart, sleep that stops the process, or redeploy clears all requests and approvals. Run exactly one worker and one instance. Already delivered data cannot be recalled on revocation. This gate only runs in hosted mode. Keep local development on loopback.
