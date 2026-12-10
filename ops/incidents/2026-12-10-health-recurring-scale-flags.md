---
date: 2026-12-10
mode: health
status: no-action
workflow: -
branch: -
---
# Health 2026-12-10: same scale flags plus CYH, EHTH, UPLD, SSTK, all tier C, no code fix

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR, CYH, DIT, EHTH, UPLD) and `ten_cap_over_20x_price` (LX, NXTT, SSTK). `actionlint` is clean, all sampled site pages return 200, the build is 6,442 files (32% of Cloudflare's limit, 151 MB), and no workflow is failing now (weekly.yml shows 2 failures in the last 5, but its latest run succeeded). `.git` is 21 MB and `lists/archive` 7.6 MB, so no pruning is needed.

**Root cause.** No new bug. ATHS, CHR, DIT, LX and NXTT were examined in earlier notes (`2026-11-08`, `2026-11-29`). The newly listed rows, from the published universe data (only price, status and tier are exposed there; I did not open the filings):
- CYH (Community Health Systems): price $1.44, `QUARANTINED`, tier C. A heavily indebted hospital operator with a small equity value against large revenue, so the low market-cap-to-sales ratio looks real.
- EHTH ($0.34) and UPLD ($1.18): sub-$2 prices, `NO STICKER`, tier C. Low market cap against sales fits distressed small caps. I inferred this from price and status, not from the filings.
- SSTK: `ABOVE STICKER`, tier C. The flag compares the Ten Cap with a $2.18 price. I did not check whether that price is consistent with the Ten Cap inputs.

None of these can reach BUY.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Owner action.** none (the earlier optional question about suppressing these flags for tier C rows still stands).
