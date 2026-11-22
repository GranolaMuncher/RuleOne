---
date: 2026-11-22
mode: health
status: no-action
workflow: weekly.yml
branch: -
---
# Health 2026-11-22: same ATHS/CHR/DIT/WHLR/LX/NXTT flags, no code fix

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR, DIT, WHLR recurring; CYH, UPLD new) and `ten_cap_over_20x_price` (LX, NXTT recurring; CHSN new). `actionlint` is clean, all sampled site pages return 200, the build uses 32% of Cloudflare's file limit (6,424 files, 147 MB), and no workflow failures are listed.

**Root cause.** No new bug. The recurring tickers are the structural or distressed rows analysed in `2026-11-08-health-recurring-scale-flags.md` and `2026-11-15-health-recurring-scale-flags.md`. DIT is now recurring but I did not inspect it separately; the new tickers (CYH, UPLD, CHSN) are not recurring yet.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Owner action.** none (the earlier optional question about suppressing these flags for tier C rows still stands).
