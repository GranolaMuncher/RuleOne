---
date: 2026-12-23
mode: method
status: fixed-on-branch
workflow: -
branch: engineer/2026-12-23-insurer-earnings-methods
---
# Method: earnings-based Ten Cap and Payback for insurers and banks (proposal 2026-11-28)

**What happened.** Four of the five pending proposals (10-31, 11-07, 11-21, 12-13) are already implemented on open branches, so I skipped them. Only 2026-11-28 was left. It asks for an earnings-based Ten Cap and Payback for insurers, to sit beside the n/a cash-flow ones.
**Root cause.** The float-financials branch makes insurers and banks' cash-flow Payback and Ten Cap n/a, so `methods_agree` for them counts only the MOS price. Analysts rebuild the net-income methods by hand each week.
**Fix.** The branch is stacked on `engineer/2026-11-04-float-financials`, because it needs that branch's float flag. Merge that one first. It adds `earnings_methods()` in `ruleone/valuation.py`, which returns `ten_cap_earnings` (10 × net income less debt, per share), `payback_earnings_flat` (8 years at 0% growth) and `payback_earnings_rule` (8 years at the rule rate, already capped at the Street). `methods_agree` now counts the earnings Ten Cap and the rule-rate Payback; the flat Payback is shown but not counted. The three new columns are in the screen CSV. Debt is total debt, since XBRL has no holding-company split. The test is `test_insurer_earnings_methods_and_agreement`. Checks: pytest 69 passed; actionlint clean; no `site/` change. I did not mark the item in METHOD.md, because that branch's copy predates the 11-28 line and the edit would conflict. The owner or Professor can mark it after merging.
https://github.com/GranolaMuncher/RuleOne/compare/claude/dazzling-knuth-dmucvz...engineer/2026-12-23-insurer-earnings-methods?expand=1
**Owner action.** Merge `engineer/2026-11-04-float-financials` first, then this branch. Then mark the 2026-11-28 item "(implemented on branch engineer/2026-12-23-insurer-earnings-methods)" in METHOD.md.
