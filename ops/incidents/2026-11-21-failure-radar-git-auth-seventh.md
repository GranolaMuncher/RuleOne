---
date: 2026-11-21
mode: failure
status: needs-owner
workflow: Radar (daily news and filings)
branch: -
---
# Radar: git credentials lost in the record step (7th failure since 2026-11-13)

**What happened.** Run 44860352281 recorded 8 radar items and committed locally (`b75c1e0`), then `git pull --rebase origin` failed with `fatal: could not read Password for 'https://x-access-token@github.com'`. Nothing was pushed, so `research/radar/2026-11-21.md` is missing from the default branch. Same failure as 11-13, 11-14, 11-17, 11-18, 11-19 and 11-20. `radar.yml` is unchanged.
**Root cause.** Not a code or data bug. The checkout's stored credential is gone by the time the final step runs. Recurring, not intermittent.
**Fix.** None committed: I can't push changes to `.github/workflows/*`. Diff is unchanged from 2026-11-20 (see `2026-11-20-failure-radar-git-auth-sixth.md`), for the "Record and commit" step of `.github/workflows/radar.yml`:
```yaml
+       env:
+         GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          python -m ruleone.radar record
          ...
          git commit -m "Radar $(date -u +%F)"
+         git remote set-url origin "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
          git pull --rebase origin "${GITHUB_REF_NAME}"
```
actionlint output in task.md was clean; no tests apply.
**Owner action.** Apply the diff to `.github/workflows/radar.yml` (or ask a Claude chat to), then re-run Radar. Items from 11-13, 11-14, 11-17 to 11-21 are missing from the default branch.
