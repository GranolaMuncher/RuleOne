---
date: 2026-11-14
mode: failure
status: needs-owner
workflow: Radar (daily news and filings)
branch: -
---
# Radar: git credentials lost again in the record step (2nd night running)

**What happened.** Run 43546706941 recorded 11 radar items and committed locally (`53c642b`), then `git pull --rebase origin` failed with `fatal: could not read Password for 'https://x-access-token@github.com': No such device or address`. Nothing was pushed, so `research/radar/2026-11-14.md` is missing from the default branch. Same failure as 2026-11-13 (run 43354013408).
**Root cause.** Not a code or data bug. The checkout's stored git credential is gone by the time the final step runs (the Claude action step in between manages git auth and may remove it). Two nights in a row means the "intermittent" explanation no longer holds.
**Fix.** None committed: I can't push changes to `.github/workflows/*`. Proposed diff for the "Record and commit" step of `.github/workflows/radar.yml`:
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
Merge the `env` key into any existing `env:` block on that step. The job needs `permissions: contents: write`.
**Owner action.** Apply the diff to `.github/workflows/radar.yml` (or ask a Claude chat to). Re-run the failed Radar job to recover the 2026-11-14 items.
