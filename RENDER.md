# AgentPulse on Render

Use a fresh branch or private repo with render.yaml at its root. Connect that branch through New → Blueprint in Render and review the free web service. Keep the generated AGENTPULSE_PASSWORD private. Sign in at /console#overview as admin with that value from Environment. The public /api/health endpoint returns service status only.

For a manual web service choose Python, free instance, build command `bash scripts/render-build.sh`, start command `bash scripts/render-start.sh`, health check /api/health. Set a strong random AGENTPULSE_PASSWORD of at least 16 characters in Render, and set the Python and Node versions from render.yaml.

Simulation works without model keys. Add only desired credentials in the service Environment. Use GEMINI_API_KEY, ANTHROPIC_API_KEY, PERPLEXITY_API_KEY, XAI_API_KEY or CODEX_API_KEY. Never commit secrets or copy personal CLI login files. Codex on this server uses API billing. Ollama on your laptop is unavailable here. Keep this single-user dashboard private. Anyone with the password can run paid requests and read traces.

Verify the health endpoint, the username and password screen, the dashboard connection, then a simulated run and its trace. The database is temporary and does not include laptop history. Export important results before a restart or redeploy. The password protects the console, not separate customer accounts.

The shared admin login grants full dashboard access, including paid provider runs and trace history. The browser caches HTTP Basic credentials. Use a private window and close all private windows after use. Rotate AGENTPULSE_PASSWORD in Render and redeploy to revoke existing logins. Use one worker.
