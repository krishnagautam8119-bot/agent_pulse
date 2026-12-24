# AgentPulse accounts and workspaces

Use one worker. The public landing page is at `/`. Sign-in, registration and the console are at `/signin`, `/signup` and `/console#overview`. The isolated simulation opens at `/console?demo#network/showcase`. The former shared Basic login is inactive. Keep historical SQLite files and backups private. This upgrade never imports them.

## Configure a test project first

1. In Supabase Dashboard select the intended project. Use an isolated staging project for verification. The supplied project URL is `https://ewcgnifcqwnzkdktcyxr.supabase.co`. Use that URL only with its matching key and database. Under Project Settings → API Keys copy the **publishable** key starting with `sb_publishable_` into the ignored root .env. Never put a secret key, legacy service role key, database URL or AI credential in Vite variables. No Google client secret or Supabase service key is needed.
2. Under Authentication → Sign In / Providers check Email, Confirm email and Google. Leave anonymous sign-ins off. Keep Google's authorized redirect URI pointed at Supabase, e.g. `https://ewcgnifcqwnzkdktcyxr.supabase.co/auth/v1/callback`. Leave the existing Google credentials in Supabase.
3. Under Authentication → URL Configuration keep the live Site URL unchanged. For a new local test project set Site URL to `http://127.0.0.1:8000`. Add only the two exact redirect URLs for each origin in use. For staging substitute its HTTPS origin. Add production URLs only at approved rollout.

| Flow | Local | Production |
|---|---|---|
| Email confirmation and Google | http://127.0.0.1:8000/auth/callback | https://agentpulse-v6.onrender.com/auth/callback |
| Password reset | http://127.0.0.1:8000/auth/reset | https://agentpulse-v6.onrender.com/auth/reset |

Keep the confirmation template on Supabase ConfirmationURL. Default recovery links use PKCE and require the browser profile that requested them. Switching between localhost and 127.0.0.1, opening an email in an embedded browser or clearing storage can lose the verifier. Expired or consumed codes require a fresh email. Check [Supabase redirect settings](https://supabase.com/docs/guides/auth/redirect-urls).

**For cross-browser recovery** first test in a separate project. Under Authentication → Email Templates → Reset Password, save the previous template and replace the reset anchor with the following. Apply to production only after compatible code is live and the exact /auth/reset redirect is allowed. This template assumes reset requests originate from this app with RedirectTo set to its /auth/reset URL.

```html
<a href="{{ .RedirectTo }}#token_hash={{ .TokenHash }}&amp;type=recovery">Reset password</a>
```

The SDK verifies the single-use recovery token via verifyOtp. The fragment keeps it out of HTTP request logs. Disable link tracking that rewrites the fragment. Request a new email after changing templates, open it in another browser profile and verify the new password works. Confirm replay fails. Restore the previous template before rolling back code. See [Supabase email template variables](https://supabase.com/docs/guides/auth/auth-email-templates).

4. Back up the target database. In SQL Editor review and run [202612230001_workspaces.sql](supabase/migrations/202612230001_workspaces.sql) once as the project administrator. It creates a new private schema and a restricted login with no password. If the name or role already exists, investigate before continuing. Leave the schema out of Data API exposed schemas. Existing accounts receive a profile on first verified use.
5. In Connect → Session pooler copy the host and port 5432. From a trusted psql terminal connect with the administrative account using a password prompt. Set a new random database password for the restricted login via the second command inside psql. Store it in a password manager. Do not paste the password into SQL history.

```sh
psql "host=POOLER_HOST port=5432 dbname=postgres user=postgres.ewcgnifcqwnzkdktcyxr sslmode=require" -W
```

```text
\password agentpulse_api
\q
```

6. In the root .env use the [session pooler](https://supabase.com/docs/guides/database/connecting-to-postgres) connection string. Replace POOLER_HOST and URL-encode the role password. For a separate staging project substitute its reference throughout. The runtime rejects administrative database roles.

```dotenv
SUPABASE_URL=https://ewcgnifcqwnzkdktcyxr.supabase.co
SUPABASE_PUBLISHABLE_KEY=
AGENTPULSE_DATABASE_URL='postgresql://agentpulse_api.ewcgnifcqwnzkdktcyxr:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require'
AGENTPULSE_ALLOWED_USERS=
AGENTPULSE_PROVIDERS=ollama,codex,gemini,claude,perplexity,grok
AGENTPULSE_DAILY_LIMIT=20
AGENTPULSE_STANDALONE=0
```

Only the first three settings are required for cloud authentication and storage. Enter the publishable key locally. For Render omit the outer quotes. Use a trusted root certificate and sslmode=verify-full where your database endpoint supports it.

## Local startup

From the feature/authentication checkout, use Python 3.12+ and Node 22. Use a trusted, shell-compatible .env. Keep any existing file.

```sh
git status -sb
test -f .env || cp .env.example .env
chmod 600 .env
# Fill in .env locally, then run
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-test.txt
npm --prefix frontend ci
sh scripts/start.sh
```

Open http://127.0.0.1:8000/. The start script runs the production TypeScript and Vite build. For frontend development keep the API running and use `npm --prefix frontend run dev`. Add redirects for that exact Vite origin if testing OAuth there. The default cloud mode denies private access without configuration. The guest demo needs no credentials.

For the original trusted single-user SQLite experience only, clear SUPABASE_URL, set AGENTPULSE_STANDALONE=1 and keep the server on loopback. Use the existing AGENTPULSE_DB path after backing it up. This explicit local mode has no login or usage restrictions. Never expose it publicly. Render disables it.

## Authorization and persistence

- The SDK persists and refreshes sessions. FastAPI checks the bearer token against [Supabase Auth](https://supabase.com/docs/reference/javascript/auth-getuser), requires confirmed email and checks the verified subject, role and expiry. The first WebSocket text frame carries the authorization value. Connections reauthenticate on reconnect at most five minutes later or at token expiry. Sign-out revokes the local refresh session. A copied access JWT may remain valid until expiry. Use a short project JWT lifetime and review [session semantics](https://supabase.com/docs/guides/auth/sessions).
- The backend binds the verified UUID to each PostgreSQL transaction. RLS and owner-scoped keys isolate related rows. The role password is a sensitive backend credential because the server sets the identity. Workflows, telemetry, incidents, local inputs and outputs, successful cloud answers, profile and provider preference persist. Recovery, analytics, JSON exports and Markdown reports are reconstructed from owned records. Downloads are local files. Avoid entering sensitive content. Standalone cloud-provider responses remain transient.
- Simulation uses temporary SQLite per random browser capability. Idle workspaces are evicted on subsequent access after 30 minutes. The single worker caps simultaneous cached simulations at 32 and signed-in workspaces at 256. Guest storage disappears on restart. Background tasks already accepted can finish after disconnect. Database operations in async workflow steps are synchronous. Load-test before increasing traffic or worker count. Put request-size and abuse throttling at the network edge before broad public use.
- Only the owner can grant real execution. In Authentication → Users copy approved user UUIDs into AGENTPULSE_ALLOWED_USERS separated by commas. Keep empty for deny-all. Restrict AGENTPULSE_PROVIDERS to enabled slugs. Restart after changes. The same limits cover local AI, retries, cloud launches and model-assisted Copilot. Four attempts per minute per user plus a PostgreSQL daily limit of 20 by default. Attempts may count even if rejected downstream. One Ollama workflow can make six model calls. Configure vendor spending caps separately.
- Optional backend variables are GEMINI_API_KEY, ANTHROPIC_API_KEY, PERPLEXITY_API_KEY, XAI_API_KEY and CODEX_API_KEY. Local Codex also needs AGENTPULSE_CODEX=1 and its CLI. Keep keys server-side. Provider selection is a preference, never a grant. Ollama requires a server-local installation. See [provider options](PROVIDERS.md).
- The Python SDK accepts a short-lived user JWT via Client(token=...) or AGENTPULSE_ACCESS_TOKEN in the sending process only. Use HTTPS remotely. Refresh it at the source. Never place a persistent user token in Render settings. REST clients use Authorization with the Bearer scheme.

## Verification

```sh
.venv/bin/python -m unittest discover -s tests -v
npm --prefix frontend run build
(cd frontend && node check.mjs)
.venv/bin/python -m tests.showcase
.venv/bin/python -m pip install playwright
PYTHONPATH=. .venv/bin/python tests/auth_browser.py
PYTHONPATH=. .venv/bin/python tests/exports_browser.py
PYTHONPATH=. .venv/bin/python tests/render_smoke.py
# Only with AP_TEST_SOCKET set to the disposable PostgreSQL fixture below
PYTHONPATH=. .venv/bin/python tests/workspace_browser.py
```

The Playwright tests require Chrome. auth_browser mocks Auth and profile responses. workspace_browser mocks identity and Ollama, uses real local FastAPI and PostgreSQL and saves screenshots to .runtime/qa. Only use a disposable fixture. Synthetic users and rows remain in it after testing. The offline export test uses generated local API fixtures. The PostgreSQL tests skip unless AP_TEST_SOCKET points to a disposable local Unix socket on port 54985 with a postgres database, local test access for postgres and agentpulse_api, mock auth.users(id uuid primary key), anon and authenticated roles and the migration applied. Never point tests at production.

Before rollout, test a **real staging** signup, inbox confirmation, Google consent, recovery link, password change, refresh, logout and deep link. Open two independent browser profiles and compare empty dashboards. Send synthetic telemetry as one account, then check the second cannot read the trace, download its export, retry it or see its live events. Verify unapproved launches are denied. Test approved execution only with permission and a spending cap.

## Current release verification

Run `bash scripts/qa.sh --staging` from the repository root. Without the flag it runs locally. See [QA_REPORT.md](QA_REPORT.md) for requirements. The shared QA runner creates its own temporary PostgreSQL cluster. Do not provide production credentials. The individual AP_TEST_SOCKET commands above are for fixture maintainers.

The staging callback paths are `https://agentpulse-staging.onrender.com/auth/callback` and `https://agentpulse-staging.onrender.com/auth/reset`. Use an independent staging project. Do not copy the example production project reference into a staging database connection. Register both URLs in that project's redirect allowlist and verify the delivered emails use the staging host.
