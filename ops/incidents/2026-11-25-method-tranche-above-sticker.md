---
date: 2026-11-25
mode: method
status: fixed-on-branch
workflow: -
branch: engineer/2026-11-25-tranche-above-sticker
---
# Method: dossier check for tranche 1 above the rule Sticker

**What happened.** Three proposals were pending. The 2026-10-31 float proposal (engineer/2026-11-04-float-financials) and the 2026-11-07 windage proposal (engineer/2026-11-11-street-rule-windage) are already implemented on open branches, so I skipped them. That left the 2026-11-21 dossier check (PGR $110 vs $95, NMIH $24 vs $19.8).
**Root cause.** Nothing compared a dossier's tranche 1 with the screen's rule Sticker, or compared the Street EPS growth figures quoted in different sections of one dossier.
**Fix.** `tranche_flags` in `ruleone/rulers.py` flags a tranche 1 above the screen Sticker when fewer than two cash methods (Payback and Ten Cap, SBC-adjusted where available) sit at or above it. It also flags a dossier whose "EPS growth" percentages differ by more than 0.5 points. `record()` writes the result as `tranche_flags` in `research/rulers/index.json`, and the Editor lists each one as a "dossier tranche check" conflict. Tests are in `tests/test_tranche_check.py`. The branch builds on the street-rule-windage branch, because the rule Sticker only exists there, so merge that branch first. METHOD.md is marked in a separate commit.
Checks: `python3 -m pytest -q tests` gave 71 passed, and actionlint was clean. `site/` is untouched. Running `record()` on today's dossiers flagged the Street-growth mismatch on KNSL and OPFI. PGR and NMIH are not flagged yet, because today's screen CSV predates the lower-of-two Sticker. They will be flagged once the screen is rerun on the merged branches.
https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-11-25-tranche-above-sticker?expand=1
**Owner action.** Merge engineer/2026-11-11-street-rule-windage first, then this branch.
