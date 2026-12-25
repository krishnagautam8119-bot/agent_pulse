# Local release checks

Run `bash scripts/release-qa.sh` in a fresh clone without .env or any hosted credentials. Use macOS or Linux, Python 3.12+, Node 24, Git and Chrome. Use an unprivileged account. On Linux install the Playwright system libraries as shown in .github/workflows/qa.yml. The command provisions missing dependencies and Playwright engines, runs scripts/qa.sh against disposable PostgreSQL, then launches a temporary local API with synthetic demo data. No staging flag is included.

- Inspect .runtime/verification for per-stage logs and .runtime/qa for authenticated fixture images.
- Inspect .runtime/review for desktop axe findings, layout results and browser captures. To enforce byte-level visual comparisons copy the eight reviewed home/login PNGs from a trusted baseline run into .runtime/review/approved under their existing names. Use matching Chrome, fonts and OS. With no references, the suite captures new images and checks geometry. Review any change before replacing a baseline.
- Chrome, WebKit and Firefox check keyboard access, selective reruns, layout, trace inspection and server-error recovery. Chrome checks 17 views in both themes and 12 widths. The PostgreSQL workspace sweep uses 12 routes at the same widths.
- The backend benchmark measures a 5,000-span dataset locally. Browser performance, additional assistive technology checks and live release sign-off are separate. PR automation has read-only repository permissions and never requests hosted credentials.
- Review the deployment checklist before hosted workflows. Confirm independent auth and database projects, the deployed SHA and authorized synthetic accounts first. Keep production out of this run.
