# Tracevilo release QA · 24 December 2026

> Historical record for the authentication branch before the visual redesign.

**Controlled staging candidate. Production release withheld.** This report accompanies the local changes on feature/authentication following b3f0868. PR #1 was open against main at that earlier revision when checked. No publication, merge, production request, cloud configuration change or funded inference was performed.

## Reproduction and counting

Use `bash scripts/qa.sh --staging` from the project root. Omit the flag for local checks. Requires macOS or Linux, Python 3.12+, Node 22, Chrome, a non-root user and local browser/Unix socket permissions. Missing QA packages are installed into .runtime/qa-venv. The script uses a complete local PostgreSQL installation or a platform-specific embedded binary. QA_PG_BIN can point to a directory with initdb, postgres and pg_ctl. No supplied production database is used. The tested host ran Python 3.14 and Node 24. The Render versions have only been checked in configuration.

The runner builds the frontend, provisions a new private socket-only PostgreSQL cluster, creates synthetic auth.users and test roles, applies the migration there, and stops the cluster afterward. Logs are under .runtime/verification by timestamp. Screenshots are under .runtime/qa. Use a clean checkout with no live provider settings. An initial client-only installation of initdb lacked the postgres server. The runner now detects that case and uses the isolated binary.

**65 automated checks passed.** Count 51 distinct unittest cases and 14 independent checks below. The last full run discovered 48 cases. A final review ran all seven release cases including three additional regressions for profile validation, task charging and partial usage. Four duplicates are counted once. No individual DOM assertion or rerun inflates this total. Three live acceptance exercises are blocked separately.

| Check | Evidence |
|---|---|
| 51 backend cases | Real local SQLite and PostgreSQL, three concurrent synthetic identities, mock auth and inference, permission and error paths |
| Render manifest and shell syntax | YAML runtime, health path, command paths, secret placeholders and shell parsing |
| Production build | TypeScript no-emit plus Vite |
| Git and frontend assets | Git ignore rules, whitespace and credential signatures |
| Render smoke | Local hosted-mode TestClient rejected invalid hosts and standalone override. Import through first health response took 175 ms |
| Benchmark | 5,000 synthetic spans, 1,000 workflows and deterministic token and cost totals |
| Chrome workspace | Real FastAPI, SDK, WebSocket and PostgreSQL. Synthetic identity, model and five cloud card responses |
| Frontend checks | Rendering, grouping, evidence, timing and recovery comparisons |
| Showcase | Running, injected failure, retry and successful terminal snapshots |
| Chrome authentication | Official SDK with intercepted Auth endpoints, verification, duplicate registration, Google redirect/return, password changes, recovery, rate limiting, refresh, logout, guest actions |
| Chrome downloads | Actual saved Markdown, JSON and CSV content checked against one trace |
| Qt 1440 × 1000 | Offline DOM and three downloads |
| Qt 1280 × 720 | Offline DOM and three downloads |
| Qt 390 × 844 | Offline DOM and three downloads |
| Public staging | Read-only requests and page rendering in a fresh Chrome context |

## What was verified

- Staging at https://agentpulse-staging.onrender.com responded 200 to health and public configuration. Standalone was false. Private profile and dashboard returned 401. Landing, registration and the signed-out console rendered. No form submission or personal data was used. These results describe the existing deployment, not the local candidate.
- Each of three users had independent preferences, records, workflow history, analytics and socket delivery. All six cross-user trace directions were denied. Two-account tests covered private outputs, recovery, incidents, daily limits and restart persistence. The restricted role had neither superuser nor bypass privileges. No identity returned no profiles. Cross-owner writes and direct auth-table reads were rejected.
- Full and partial failures, streamed handoffs, cancellation, timeouts, retry lineage, reuse, trace inspection, incidents, analytics, replay, Copilot, filters, notifications, zoom, theme and exports were exercised. An SDK event reached the real isolated server and duplicate delivery was ignored. Guest reset preserved private records.
- Chrome checked 12 console routes at widths 375, 390, 768, 1024, 1440 and 1920. No horizontal document overflow, right-edge header overflow or unexpected errors in the workspace run. Auth and guest flows used separate storage contexts. Coverage is representative, not every possible combination of user actions.
- Provider tests used a fake Codex CLI, mocked Gemini, Claude, Perplexity and Grok HTTP responses, and synthetic Ollama streaming. Checked approval, configuration, routing, usage, throttling, provider timeouts and failures. No availability or billing claim follows from these tests.
- The SDK was exercised with a forced 401, session renewal, revoked refresh, expiry, missing verifier, expired callback and a mocked single-use token in a second browser context. A long-running natural refresh and real email delivery were not exercised. Qt can emit a headless GPU initialization warning. FastAPI's test client warns about future HTTP client compatibility.

## Eight fixes and how to reproduce them

| Trigger | Resolved behavior |
|---|---|
| Slowest span falls outside the five costliest | Latency signal points to the independently measured slowest trace |
| Only one token counter is available in the prior window | Prior totals retain the reported counter |
| Finished event declares running or start declares failure | API returns 422 before ingestion |
| Local launch contains only spaces | Validation precedes paid usage reservation |
| Whitespace-only profile name | Browser and API reject it |
| SDK receives a non-loopback HTTP destination or redirect | Authenticated transport requires HTTPS outside loopback and refuses redirects |
| Copy SDK example on a hosted console | Command targets the current origin and explains user authentication and synthetic data |
| Follow superseded production redirect instructions | AUTH.md now names the current staging and production origins |

The last two fixes were checked by reviewing generated instructions and route configuration. Provider preferences, interactive demo and client-side report generation are retained. The SDK sample creates a synthetic record and is never run against staging by QA.

## Measurements

The same in-memory SQLite fixture used 4 KiB combined input and output per span. Median of seven warm aggregations including JSON serialization, plus a separate tracemalloc pass. Results reflect the development machine and can vary.

| Metric | b3f0868 | Candidate |
|---|---:|---:|
| Dashboard median | 22.43 ms | 19.39 ms |
| Peak traced Python allocations | 26,686,559 B | 5,796,566 B |
| Dashboard JSON | 390,699 B | 320,632 B |
| Session-free landing JavaScript, uncompressed | 504,961 B | about 272,660 B |
| All JS chunks, uncompressed | 504,961 B | about 506,600 B |

The public route defers the Auth chunk when no session is stored. The total build grew slightly. This is a byte comparison, not a network latency guarantee. Dashboard aggregation no longer fetches every span payload. Full input and output remain in trace details. Role binding uses one setup query instead of three. Workflow history starts with 50 rows and supports additional batches. Connected idle polling moved from 15 to 30 seconds with visibility-aware refresh and socket backoff. External telemetry skips irrelevant managed recovery calls. No sustained hosted load test was performed.

## Pending gates

1. Real staging identity, Google consent and email verification with authorized test accounts.
2. A fresh recovery email, intended cross-browser behavior, changed password and single-use rejection.
3. Two authenticated hosted users, denied cross-account access and persistence through a controlled restart of the reviewed candidate.

See [client readiness](CLIENT_READINESS.md), [operational limitations](KNOWN_LIMITATIONS.md) and [deployment and rollback](DEPLOYMENT_CHECKLIST.md). The previous owner's manual local checks are separate evidence.
