---
date: 2026-12-06
mode: monthly
status: needs-owner
workflow: engineer
branch: engineer/2026-12-03-monthly-deps
---
# Monthly deps: same astro/marked bump is already waiting on an open branch

**What happened.** `npm outdated` still lists astro 7.3.5 to 7.4.14 and marked 18.0.14 to 18.4.0. Both bumps are already done on `engineer/2026-12-03-monthly-deps` (see the 2026-12-03 incident), which has not been merged yet. `requirements.txt` uses open lower bounds, so nothing to change. No major bumps are pending.
**Root cause.** The earlier branch is unmerged, so the default branch still shows the drift. A second branch would duplicate it and conflict on the lockfile.
**Fix.** None made; no new branch. Actions pins were not checked for newer SHAs (workflow files can't be pushed by the app token). Size: 6,440 site files (32% of the 20,000 limit), 151 MB site output, `.git` 20 MB, `lists/archive` 8 MB, all far under the 200 MB pruning threshold. The recurring anomalies (`share_scale_suspect`: ATHS, CHR, DIT, WHLR; `ten_cap_over_20x_price`: LX, NXTT) are left for the health run. Branch: https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-12-03-monthly-deps?expand=1
**Owner action.** Merge `engineer/2026-12-03-monthly-deps` (open the link above) to clear the astro and marked drift.
