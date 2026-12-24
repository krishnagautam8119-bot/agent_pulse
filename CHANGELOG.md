# Changelog

## Unreleased · feature/authentication · 24 December 2026

- Added a single-command QA runner with a disposable PostgreSQL cluster, restricted role probes, browser tests, local performance fixture and optional public staging checks.
- Improved first-session guidance, workspace approval messages, cost labeling and SDK setup. Marked the example telemetry as synthetic.
- Reduced dashboard allocation by reading summary columns and avoiding duplicate trace-range reads. Combined role and context setup into one database round trip. Batched workflow rendering and indexed workflow totals in the browser.
- Avoided loading the Auth SDK for session-free public landing and demo visits. Removed external recovery requests, reduced idle polling, paused hidden-tab periodic refresh and backed off reconnects.
- Corrected slow-span links, whitespace-only name validation, inconsistent telemetry statuses, invalid local task charging and outbound SDK credential handling.
- Updated the documented production origin to agentpulse-v6.onrender.com. No schema migration or live configuration change.

## b3f0868 · 23 December 2026

Added account and isolation tests, database error handling, host validation, provider preference updates and export regression checks.

## 3a6fcc4 · 23 December 2026

Added Supabase sign-in, authentication callbacks, per-user PostgreSQL workspaces, restricted execution and isolated simulation.
