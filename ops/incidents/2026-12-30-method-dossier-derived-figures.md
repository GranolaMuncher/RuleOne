---
date: 2026-12-30
mode: method
status: fixed-on-branch
workflow: -
branch: engineer/2026-12-30-dossier-derived-figures
---
# Dossier check: derived ratios recomputed from price_at_update

**What happened.** Six proposals were pending. Five (2026-10-31, 11-07, 11-21, 11-28, 12-13) are already implemented on open branches waiting for the owner to merge, so I skipped them. Only the 2026-12-26 proposal (stale derived figures) was left.
**Root cause.** Dossier prices get refreshed but ratios built on an older price ("N% above tranche 1", "% off the high", market cap) are not, and nothing checked them.
**Fix.** `derived_flags` in `ruleone/rulers.py` recomputes "N% above/below tranche 1", "x tranche 1", "N% off/below the high" (high from the screen price and 52-week drawdown) and "market cap $X B" from `price_at_update`. It flags a gap over 1 point (0.02x, or 2% for market cap) and skips dated changelog lines. Flags are added to `tranche_flags` in `research/rulers/index.json`. Test: `test_derived_flags_recompute_from_price`. Run on the current dossiers it flags, for example, DECK's market cap ($11.2B vs $11.9B), KNSL's "13% below the high" (9.1%) and LULU's and NTES's market caps. Some of those may be a different date's figure. Not covered: "N% above the Sticker" and "14% above today's price", because the reference is ambiguous. The Street EPS growth mismatch was already covered by the 2026-11-21 check. The branch is stacked on engineer/2026-12-16-dossier-price-check, so merge that first. Checks: pytest 73 passed, actionlint clean, `site/` untouched.
https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-12-30-dossier-derived-figures?expand=1
**Owner action.** Merge engineer/2026-12-16-dossier-price-check first, then this branch. Open branches for the other five proposals are also waiting.
