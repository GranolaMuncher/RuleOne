---
date: 2026-11-17
mode: failure
status: needs-owner
workflow: Radar (daily news and filings)
branch: -
---
# Radar: git credentials lost in the record step (3rd failure since 2026-11-13)

**What happened.** Run 44018546509 recorded 12 radar items and committed locally (`dbcaa9e`), then `git pull --rebase origin` failed with `fatal: could not read Password for 'https://x-access-token@github.com': No such device or address`. Nothing was pushed, so `research/radar/2026-11-17.md` is missing from the default branch. Same failure as runs 43354013408 (11-13) and 43546706941 (11-14). `radar.yml` has not changed since the analyst-consensus commit, so this is not a regression from a workflow edit.
**Root cause.** Not a code or data bug. The checkout's stored credential is gone by the time the final step runs (the Claude action step in between manages git auth and likely clears it). It is recurring, not intermittent.
**Fix.** None committed: I can't push changes to `.github/workflows/*`. The diff is still the one proposed on 2026-11-14, for the "Record and commit" step of `.github/workflows/radar.yml`:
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
Merge the `env` key into the step's existing `env:` block. `permissions: contents: write` is already set at the top of the workflow. actionlint was clean (empty output in task.md); no tests apply.
**Owner action.** Apply the diff to `.github/workflows/radar.yml` (or ask a Claude chat to). Then re-run the failed Radar job to recover the 2026-11-17 items; the 11-13 and 11-14 items may also be missing.
