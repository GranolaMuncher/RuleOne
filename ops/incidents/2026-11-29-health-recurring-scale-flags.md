---
date: 2026-11-29
mode: health
status: no-action
workflow: weekly.yml
branch: -
---
# Health 2026-11-29: same scale flags, DIT and CHSN checked and are real data, no code fix

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR, DIT, WHLR, all recurring) and `ten_cap_over_20x_price` (CHSN, LX, NXTT, all recurring). `actionlint` is clean, all sampled site pages return 200, the build uses 32% of Cloudflare's file limit (6,435 files, 149 MB), and no workflow is failing now (weekly.yml shows 2 failures in the last 5 but its latest run succeeded).

**Root cause.** No new bug. ATHS, CHR, LX, WHLR and NXTT are the structural or distressed rows in `2026-11-08-health-recurring-scale-flags.md`. The two not yet inspected:
- DIT (AMCON Distributing): market cap $56.2 M against revenue about $3.1 B, a thin-margin grocery wholesaler. Price down 25% over the year, EPS $2.52, positive net income, `NO STICKER`, tier C. The ratio looks real rather than a share-count error (my inference from the figures, not checked against the filing).
- CHSN: price $0.07, down 99.98% over the year, market cap $0.38 M, `QUARANTINED`, tier C. The Ten Cap of $2.38 against a collapsed price is a distress artefact.

None can reach BUY.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Owner action.** none (the earlier optional question about suppressing these flags for tier C rows still stands).
