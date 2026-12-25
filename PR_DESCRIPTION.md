# PR #1 · Private Tracevilo workspaces and release verification

> Historical record for the authentication branch before the visual redesign.

Base main · head feature/authentication · local draft for review

## Scope

Introduce Supabase authentication, private PostgreSQL workspaces, per-user event streams and separate guest simulation. Keep provider execution owner-controlled. Preserve historical local data in explicit standalone mode.

The latest follow-up improves first-run instructions, trace accuracy and SDK credential handling. It reduces dashboard memory, defers public-page authentication assets, and adds repeatable local QA and public staging smoke checks.

## Evidence and compatibility

See [QA_REPORT.md](QA_REPORT.md) for measured results and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) for pending live checks. The dashboard summary no longer includes execution input/output fields. Trace details and downloads retain them. Sending authenticated SDK events to non-loopback HTTP or a redirect now fails closed. Initial installations need the existing migration. No follow-up migration is required.

## Review and rollout

Review auth/session boundaries, the restricted role, provider funding controls and telemetry retention. Keep auto-deploy disabled. After approval publish the reviewed revision to staging only. Complete the hosted identity, recovery, two-account and restore gates in [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md). Keep the prior deployment and email template available for rollback. No approval to merge or deploy is implied.
