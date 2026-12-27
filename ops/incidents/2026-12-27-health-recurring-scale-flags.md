---
date: 2026-12-27
mode: health
status: no-action
workflow: -
branch: -
---
# Health 2026-12-27: same recurring scale flags, no new bug

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR, CYH, DIT, EHTH, EJH) and `ten_cap_over_20x_price` (ENLV, NXTT). All but EJH were examined in the 2026-11-29 to 2026-12-20 notes; EJH is a new recurrence of the same pattern (thin-float name with market cap far below sales). `actionlint` is clean, sampled site pages return 200, and the build is 6,471 files (32% of Cloudflare's limit, 158 MB). Every workflow's latest run succeeded. `.git` is 23 MB and `lists/archive` 9.8 MB, so no pruning is needed.

**Root cause.** No new bug. These look like real data, and earlier engineer branches already cover the share-scale and Ten Cap handling.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Owner action.** none (the earlier optional question about suppressing these flags for tier C rows still stands).
