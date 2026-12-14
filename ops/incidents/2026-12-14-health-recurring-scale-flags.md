---
date: 2026-12-14
mode: health
status: no-action
workflow: -
branch: -
---
# Health 2026-12-14: same recurring scale flags, no new bug

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR, CYH, DIT, EHTH, UPLD) and `ten_cap_over_20x_price` (NXTT, SSTK). The first set is the same as on 2026-12-10. LX has dropped off the Ten Cap list. `actionlint` is clean, sampled site pages return 200, and the build is 6,455 files (32% of Cloudflare's limit, 153 MB). weekly.yml shows 2 failures in the last 5, but its latest run succeeded. `.git` is 22 MB and `lists/archive` 8.3 MB, so no pruning is needed.

**Root cause.** No new bug. These tickers were examined in `2026-11-08`, `2026-11-29` and `2026-12-10`. The new one-off flags (LGCL, ENLV, LIVE) are not recurring.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Owner action.** none (the earlier optional question about suppressing these flags for tier C rows still stands).
