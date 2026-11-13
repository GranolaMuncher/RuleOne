---
date: 2026-11-13
mode: failure
status: needs-owner
workflow: Radar (daily news and filings)
branch: -
---
# Radar: `git pull --rebase` lost its GitHub credentials in the record step

**What happened.** Run 43354013408 recorded 15 radar items and committed locally (`242a8e6`), then `git pull --rebase origin` failed with `fatal: could not read Password for 'https://x-access-token@github.com': No such device or address`. Nothing was pushed, so `research/radar/2026-11-13.md` is missing from the default branch.
**Root cause.** Not a code or data bug. The checkout's git credential was no longer available when the final step ran (the Claude action step runs in between and manages git auth; recent runs such as 2026-11-12 pushed fine, so this looks intermittent). I couldn't reproduce it from the log alone. No code change is warranted.
**Fix.** None committed. I can't change workflow files. If it recurs, a hardening option is to re-apply credentials before the pull: add `env: GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` to the record step and run `git remote set-url origin "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"` before `git pull --rebase`. Not applied, because the cause isn't confirmed.
**Owner action.** Re-run the failed Radar job (or wait for tomorrow's run, which will pick the items up again). If it fails the same way again, apply the hardening above to `.github/workflows/radar.yml`.
