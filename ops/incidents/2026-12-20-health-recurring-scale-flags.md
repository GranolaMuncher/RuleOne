---
date: 2026-12-20
mode: health
status: no-action
workflow: -
branch: -
---
# Health 2026-12-20: same recurring scale flags, no new bug

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR, CYH, DIT, EHTH, LGCL) and `ten_cap_over_20x_price` (ENLV, NXTT). Nearly all were examined in the `2026-11-29`, `2026-12-10` and `2026-12-14` notes. LGCL and ENLV were one-offs last time and have now recurred, with no new shape of data. `actionlint` is clean, sampled site pages return 200, and the build is 6,460 files (32% of Cloudflare's limit, 156 MB). The latest weekly.yml run succeeded. `.git` is 23 MB and `lists/archive` 9.1 MB, so no pruning is needed.

**Root cause.** No new bug. These look like real data (thin-float or tier C names whose share counts and Ten Cap sit far from price). The earlier engineer branches already cover the share-scale and Ten Cap handling.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Owner action.** none (the earlier optional question about suppressing these flags for tier C rows still stands).
