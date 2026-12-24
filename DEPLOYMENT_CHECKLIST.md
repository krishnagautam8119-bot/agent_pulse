# AgentPulse release checklist

No push, merge, service change or deployment is authorized by this document.

## Staging

- Confirm PR #1 targets main from feature/authentication. Review the diff from b3f0868 and [QA evidence](QA_REPORT.md). Confirm auto-deploy is off or explicitly approved before publishing a commit. Record current staging and production deployment IDs separately.
- After authorization publish only the reviewed branch using `git push origin feature/authentication`. In the existing Render staging service select the reviewed commit via Manual Deploy. Use Python 3.12.10, Node 22.16.0, build `bash scripts/render-build.sh`, start `bash scripts/render-start.sh`, health `/api/health` and a single worker. Do not create a second production service from the Blueprint.
- Before deployment, confirm the staging database and Auth project are isolated. Check the existing workspace migration version and restricted login. This patch requires no additional migration. Never rerun the existing migration on an initialized database.
- Configure the variables below through the service environment. Use staging-only values. Verify Email confirmations, Google consent, exact callback URLs and Reset Password template in [AUTH.md](AUTH.md). The Google provider callback belongs to Supabase. Confirm the sender domain, SMTP credentials, delivery limits, bounce monitoring and spam-folder delivery. Disable link rewriting for authentication emails.
- Run `bash scripts/qa.sh --staging` and verify the Render deployment SHA separately. Use authorized test identities for live consent, fresh verification, recovery in the intended browser, replay rejection, sign-out, persistence and a denied second-account trace read. Confirm paid execution stays disabled.

## Configuration

| Owner | Names |
|---|---|
| Render runtime settings | PYTHON_VERSION, NODE_VERSION |
| Required app settings | SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, AGENTPULSE_DATABASE_URL |
| Controls | AGENTPULSE_STANDALONE=0, AGENTPULSE_DAILY_LIMIT=20, AGENTPULSE_ALLOWED_USERS empty by default, AGENTPULSE_PROVIDERS set to approved comma-separated slugs only |
| Optional credentials | CODEX_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY, PERPLEXITY_API_KEY, XAI_API_KEY |
| Optional overrides | GEMINI_MODEL, CLAUDE_MODEL, PERPLEXITY_EFFORT, XAI_MODEL, AGENTPULSE_MODEL, AGENTPULSE_TIMEOUT, AGENTPULSE_MAX_TOKENS |
| Render supplies | PORT, RENDER, RENDER_EXTERNAL_HOSTNAME |
| Start script sets | AGENTPULSE_HOSTED, AGENTPULSE_CODEX, AGENTPULSE_DB |

The SDK sender uses AGENTPULSE_ACCESS_TOKEN in its own process only. Keep Google credentials in Supabase. Store no service-role key or provider secret in frontend settings. Ollama needs server loopback access. An approved UUID can access every globally enabled provider. Four attempts per minute and the daily counter limit launches, not dollars. Configure vendor spending caps separately.

## Production, monitoring and restore

1. Require staging sign-off, explicit merge and release authorization, and a tested rollback. Record the last known good SHA, Render environment and email templates in secure storage. Verify database backups include the private schema, roles and matching Auth identities. Confirm recovery objectives and retention with the owner.
2. Restore a backup into a separate restricted recovery project. Validate owner IDs, RLS, role grants, row counts, sample report consistency and two-user separation. Never restore into the live service as a test. Securely retain the evidence. Historical SQLite stays isolated.
3. Only after approval, merge the reviewed PR and manually deploy its approved main revision to the existing agentpulse-v6 service using the same commands. Confirm production credentials, HTTPS and exact production redirects. Check health, landing, static assets and unauthenticated denials. Keep staging tests off production.
4. Monitor availability, private API error rates, session failures, DB pool waits, memory, socket reconnects, stale runs, daily usage and vendor spend. Health is process liveness only. Use separate restricted dependency checks. Keep request bodies, tokens, callback query strings and raw provider responses out of logs. Assign an alert owner before accepting customers.
5. If authentication, isolation or persistence regresses, stop new launches, restrict ingress and restore the previous Render deployment and matching configuration. Restore the previous email template before reverting code. Confirm the old access model and health before reopening. Preserve all cloud rows and SQLite files. Investigate data issues in the isolated restore first. This patch has no database rollback step.
