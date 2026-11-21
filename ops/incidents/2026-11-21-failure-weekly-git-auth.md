---
date: 2026-11-21
mode: failure
status: needs-owner
workflow: Weekly Rule One run
branch: -
---
# Weekly brief: git credentials lost in the commit step (same cause as the Radar failures)

**What happened.** Run 44933365905: the Claude editor step succeeded (15 turns, $0.26) and `ruleone.editor record` committed `48d9894 Weekly brief 2026-11-21` locally. Then `git pull --rebase` failed with `fatal: could not read Password for 'https://x-access-token@github.com'`. Nothing was pushed, so `reports/weekly/2026-11-21_brief.md` is not on the default branch.
**Root cause.** Not a code or data bug. `claude-code-action` logs "Removing existing git authentication headers" and sets a credential helper that later steps cannot use ("Later steps that use the origin remote need their own credentials"). This is the same failure as the Radar runs (see 2026-11-21-failure-radar-git-auth-seventh.md). The weekly workflow (`editor.yml`) already has `GITHUB_TOKEN` in env, but git does not use it.
**Fix.** None committed: I can't push changes to `.github/workflows/*`. Diff for the "Record and commit the brief" step of `.github/workflows/editor.yml`:
```yaml
          git commit -m "Weekly brief $(date -u +%F)"
+         git remote set-url origin "https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
          git pull --rebase origin "${GITHUB_REF_NAME}"
```
(`permissions: contents: write` must be set on the job; check it.) The same line goes into `radar.yml` using the token env var there. No tests apply; actionlint output in task.md was clean.
**Owner action.** Apply the diff to `editor.yml` (and the Radar one from earlier notes), or ask a Claude chat to. Then re-run the failed Weekly job to publish the 2026-11-21 brief.
