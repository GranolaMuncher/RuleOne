---
date: 2026-11-11
mode: method
status: fixed-on-branch
workflow: -
branch: engineer/2026-11-11-street-rule-windage
---
# Screen windage now takes the lower of history and Street EPS growth

**What happened.** Two proposals were pending. The 2026-10-31 float proposal is already implemented on `engineer/2026-11-04-float-financials`, so I skipped it. The 2026-11-07 proposal said the screen still grew ACGL, NMIH, DECK, NTES and AX at 14-15% while Street growth was far lower.
**Root cause.** `street_capped_growth` only capped windage when Street growth was negative.
**Fix.** New `street_rule_growth` in `ruleone/valuation.py`. It caps windage at the lower of Street EPS growth this year and next when 5 or more analysts cover the name. It never raises growth, and negative Street growth stays with the existing rebase flag. `analyze` in `ruleone/screener.py` applies it and adds a flag. A new `sticker_history` column shows the Sticker on history growth beside the capped one. I did not touch `site/`. Tests added in `tests/test_screening.py`. `pytest` passes (69) and `actionlint` is clean. I did not run the screen against live data. This branch and the float-financials branch both edit the `analyze` growth lines in `screener.py`, so expect a small merge conflict whichever merges second.
https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-11-11-street-rule-windage?expand=1
**Owner action.** Merge the branch (after or alongside the float-financials one) and check ACGL, NMIH, DECK, NTES and AX in the next screen.
