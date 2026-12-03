---
date: 2026-12-03
mode: monthly
status: fixed-on-branch
workflow: engineer
branch: engineer/2026-12-03-monthly-deps
---
# Monthly dependency update: astro 7.4.14, marked 18.4.0

**What happened.** `npm outdated` listed two minor/patch updates in `site/`: astro 7.3.5 to 7.4.14 and marked 18.0.14 to 18.4.0. `requirements.txt` uses open lower bounds (`requests>=2.31`, `pytest>=7`), so nothing to change. No major bumps are pending.
**Root cause.** Routine drift.
**Fix.** Bumped both in `site/package.json` and the lockfile. Checks: `python3 -m pytest -q tests` gave 75 passed; actionlint clean; `npm run build` built 6365 pages with 0 vulnerabilities. Branch: https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-12-03-monthly-deps?expand=1
**Actions pins.** I did not look up newer SHAs for the pinned actions (checkout, setup-python, setup-node, cache, upload/download-artifact, claude-code-action, wrangler-action). Workflow files can't be pushed by the app token anyway. Owner can check the upstream releases if wanted.
**Size.** Site output is 6437 files in `site/dist` (Cloudflare limit 20,000). `.git` is 19 MB and `lists/archive` is 7 MB, well under the 200 MB pruning threshold.
**Health.** The recurring anomalies (`share_scale_suspect`: ATHS, CHR, DIT, WHLR; `ten_cap_over_20x_price`: CHSN, LX, NXTT) were not investigated in this monthly run. They are left for the health run.
**Owner action.** Merge the branch if wanted.
