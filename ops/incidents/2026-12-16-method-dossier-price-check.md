---
date: 2026-12-16
mode: method
status: needs-owner
workflow: -
branch: engineer/2026-12-16-dossier-price-check
---
# Method: dossier price check implemented; insurer earnings-based methods need a decision

**What happened.** Five proposals were pending. Three (2026-10-31, 2026-11-07, 2026-11-21) already sit on open branches and were skipped. I implemented 2026-12-13 and left 2026-11-28.
**Root cause.** 2026-12-13: dossiers quoted a stale price in prose with nothing to catch it (PGR quotes $210, $230 and $231 against `price_at_update` $227.77).
**Fix.** `price_flags` in `ruleone/rulers.py` flags a `$` figure within 15% of `price_at_update` but not equal to it (0.5% tolerance), in the Radar, Street, Event and Reduce sections only. It skips scaled figures (M, B, K, %, x), figures after "target" and the Changelog. It also flags more than one dated Update block in Radar. Flags go into the existing `tranche_flags` list, so the Editor surfaces them. The branch is stacked on `engineer/2026-11-25-tranche-above-sticker`, so merge that one first. Test: `tests/test_price_flags.py`. Checks: pytest 72 passed, actionlint clean, no `site/` change. On real data PGR gives 4 flags, and some are probably legitimate dated figures (the 2026-10-02 model price), so expect some noise.
https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-12-16-dossier-price-check?expand=1
**Not marked.** The 2026-12-13 line is not in METHOD.md on the branch's base (it was added to the default branch later), so I could not mark it "(implemented on branch ...)" without a conflicting edit. Add that note to the line at 144 after merging.
**Owner action.** Merge the branch, after `engineer/2026-11-25-tranche-above-sticker`. For the 2026-11-28 proposal (insurer Ten Cap and Payback on net income) I did not guess: it needs holding-company debt per share, which the screen doesn't extract, and a choice of the "lower-of-two" rate. Say whether to proceed using net income less total debt as the approximation.
