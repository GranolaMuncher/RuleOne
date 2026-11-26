"""Active alerting for Engineer runs: deduplicated GitHub Issues labeled `needs-owner`.

    python -m ruleone.alerts --incidents-file .work/engineer/changed_incidents.txt \
        --mode failure --workflow "Radar (daily news and filings)" --run-url https://...

Whenever the Engineer logs an incident with `status: needs-owner` (for example a workflow
fix blocked by token permissions, or an ambiguous method proposal) — or when a watched
workflow fails and the Engineer could not write an incident note at all — this module opens
or updates a single deduplicated GitHub Issue labeled `needs-owner` so the owner gets
notified immediately instead of discovering a silent multi-day outage.

Controlled by `ALERTS_ENABLED` (default "true"; set repo variable ALERTS_ENABLED=false to
mute). Uses only the job's GITHUB_TOKEN with `issues: write` — zero extra secrets.
"""
from __future__ import annotations

import argparse
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
LABEL = "needs-owner"
LABEL_COLOR = "d93f0b"
LABEL_DESC = "Automated Engineer alert requiring owner intervention"
KEY_RE = re.compile(r"<!--\s*ruleone-alert:\s*key=([a-z0-9:_-]+)\s*-->")


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "general"


def parse_incident(path: Path) -> dict:
    """Parse an ops/incidents/*.md file into metadata + title + markdown body."""
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    body = raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            for line in parts[1].splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip().lower()] = v.strip().strip('"').strip("'")
            body = parts[2].lstrip("\n")
    title = path.stem
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# "):
            title = line[2:].strip()
            body = "\n".join(lines[i + 1:]).lstrip("\n")
            break
    try:
        rel = str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        rel = str(path)
    return {
        "path": rel,
        "date": meta.get("date", ""),
        "mode": meta.get("mode", ""),
        "status": meta.get("status", ""),
        "workflow": meta.get("workflow", ""),
        "branch": meta.get("branch", ""),
        "title": title,
        "body": body.strip(),
    }


def _extract_section(body: str, heading: str) -> str:
    m = re.search(rf"\*\*{re.escape(heading)}\.?\*\*\s*(.+?)(?=\n\*\*[A-Z]|\Z)", body, re.S)
    return m.group(1).strip() if m else ""


def dedup_key(incident: dict) -> str:
    """Stable key grouping recurrences of the same workflow failure or owner-blocked topic."""
    mode = _slug(incident.get("mode") or "incident")
    wf = incident.get("workflow") or ""
    if mode == "failure" and wf and wf != "-":
        return f"failure:{_slug(wf)}"
    if wf and wf != "-":
        return f"{mode}:{_slug(wf)}"
    # Strip trailing date/ordinal noise from the title so recurring notes land on one issue
    return f"{mode}:{_slug(incident.get('title') or incident.get('path') or 'alert')[:48]}"


def marker_for(key: str) -> str:
    return f"<!-- ruleone-alert: key={key} -->"


def occurrence_marker(incident: dict, run_url: str = "") -> str:
    ref = incident.get("path") or run_url or f"{incident.get('date')}:{incident.get('title')}"
    return f"<!-- ruleone-incident: {ref} -->"


def format_issue(incident: dict, repo: str, default_branch: str, run_url: str = "") -> tuple[str, str]:
    key = dedup_key(incident)
    wf = incident.get("workflow") or ""
    scope = wf if wf and wf != "-" else (incident.get("mode") or "engineer")
    raw_title = f"[{LABEL}] {scope}: {incident.get('title') or 'action required'}"
    title = raw_title if len(raw_title) <= 120 else raw_title[:117] + "..."
    lines = [
        marker_for(key),
        occurrence_marker(incident, run_url),
        "",
        f"**Mode:** `{incident.get('mode') or 'unknown'}` · **Date:** `{incident.get('date') or 'unknown'}`",
    ]
    if wf and wf != "-":
        lines.append(f"**Workflow:** `{wf}`")
    if incident.get("path"):
        lines.append(f"**Incident note:** [{incident['path']}](https://github.com/{repo}/blob/{default_branch}/{incident['path']})")
    if run_url:
        lines.append(f"**Failed run:** {run_url}")
    lines += ["", "---", "", incident.get("body") or "_No details recorded._"]
    return title, "\n".join(lines) + "\n"


def format_recurrence_comment(incident: dict, repo: str, default_branch: str, run_url: str = "") -> str:
    lines = [
        occurrence_marker(incident, run_url),
        f"### Recurrence — {incident.get('date') or datetime.now(timezone.utc).date().isoformat()}",
        "",
    ]
    if incident.get("path"):
        lines.append(f"- **Incident note:** [{incident['path']}](https://github.com/{repo}/blob/{default_branch}/{incident['path']})")
    if run_url:
        lines.append(f"- **Failed run:** {run_url}")
    what = _extract_section(incident.get("body") or "", "What happened")
    action = _extract_section(incident.get("body") or "", "Owner action")
    if what:
        lines.append(f"- **What happened:** {what}")
    if action:
        lines.append(f"- **Owner action:** {action}")
    if not what and not action and incident.get("body"):
        lines += ["", incident["body"][:1200]]
    return "\n".join(lines) + "\n"


def fallback_failure_incident(workflow: str, run_url: str, today: str, claude_outcome: str = "") -> dict:
    """Synthetic needs-owner incident when a watched workflow fails and no incident note was written."""
    wf = workflow or "unknown workflow"
    why = f"Engineer Claude step outcome was `{claude_outcome}`." if claude_outcome else "No incident note was written."
    body = (
        f"**What happened.** Workflow `{wf}` failed"
        + (f" ({run_url})" if run_url else "")
        + f", and the Engineer run did not produce an incident note ({why})\n\n"
        "**Owner action.** Inspect the failed workflow log and the Engineer run log; check Claude quota/secrets if the Engineer step was skipped or failed."
    )
    return {
        "path": "",
        "date": today,
        "mode": "failure",
        "status": "needs-owner",
        "workflow": wf,
        "branch": "-",
        "title": f"{wf} failed without an Engineer incident note",
        "body": body,
    }


def _ensure_label(repo: str, hdr: dict, session) -> None:
    try:
        session.post(
            f"https://api.github.com/repos/{repo}/labels",
            headers=hdr,
            json={"name": LABEL, "color": LABEL_COLOR, "description": LABEL_DESC},
            timeout=30,
        )
    except Exception:
        pass


def sync_alert(
    incident: dict,
    token: str | None,
    repo: str | None,
    default_branch: str = "main",
    run_url: str = "",
    enabled: bool = True,
    session=requests,
) -> str:
    """Open or update one deduplicated GitHub Issue for a `needs-owner` incident."""
    if not enabled:
        return "alerts disabled"
    if incident.get("status") != "needs-owner":
        return f"skipped (status={incident.get('status') or 'none'})"
    if not token or not repo:
        return "skipped (missing GITHUB_TOKEN or GITHUB_REPOSITORY)"

    api = f"https://api.github.com/repos/{repo}/issues"
    hdr = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    _ensure_label(repo, hdr, session)

    key = dedup_key(incident)
    key_tag = marker_for(key)
    occ_tag = occurrence_marker(incident, run_url)

    resp = session.get(api, headers=hdr, params={"labels": LABEL, "state": "open", "per_page": 100}, timeout=30)
    resp.raise_for_status()
    open_issues = resp.json() if isinstance(resp.json(), list) else []

    existing = next((iss for iss in open_issues if key_tag in (iss.get("body") or "")), None)
    if existing:
        num = existing["number"]
        if occ_tag in (existing.get("body") or ""):
            return f"already reported on issue #{num}"
        c_resp = session.get(f"{api}/{num}/comments", headers=hdr, params={"per_page": 100}, timeout=30)
        c_resp.raise_for_status()
        comments = c_resp.json() if isinstance(c_resp.json(), list) else []
        if any(occ_tag in (c.get("body") or "") for c in comments):
            return f"already reported on issue #{num}"
        comment = format_recurrence_comment(incident, repo, default_branch, run_url)
        post = session.post(f"{api}/{num}/comments", headers=hdr, json={"body": comment}, timeout=30)
        post.raise_for_status()
        return f"commented on issue #{num} ({key})"

    title, body = format_issue(incident, repo, default_branch, run_url)
    created = session.post(api, headers=hdr, json={"title": title, "body": body, "labels": [LABEL]}, timeout=30)
    created.raise_for_status()
    return f"opened issue #{created.json().get('number')} ({key})"


def process_run(
    incident_paths: list[Path],
    mode: str,
    workflow: str,
    run_url: str,
    default_branch: str,
    token: str | None,
    repo: str | None,
    enabled: bool = True,
    claude_outcome: str = "",
    today: str | None = None,
    session=requests,
) -> list[str]:
    """Process all incident notes created/changed in a run, plus fallback on silent failure runs."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    incidents = [parse_incident(p) for p in incident_paths if p.exists() and p.suffix == ".md"]
    results = []
    for inc in incidents:
        results.append(sync_alert(inc, token, repo, default_branch, run_url, enabled, session=session))
    # If a watched workflow failed and no incident note was written (e.g. Claude skipped or errored),
    # still alert so failures never go silent.
    if mode == "failure" and not incidents:
        fb = fallback_failure_incident(workflow, run_url, today, claude_outcome)
        results.append(sync_alert(fb, token, repo, default_branch, run_url, enabled, session=session))
    return results


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Open or update deduplicated needs-owner GitHub Issues.")
    ap.add_argument("--incidents-file", default="", help="Newline-separated list of incident markdown paths")
    ap.add_argument("--incident", action="append", default=[], help="Explicit incident markdown path (repeatable)")
    ap.add_argument("--mode", default="")
    ap.add_argument("--workflow", default="")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--default-branch", default="main")
    ap.add_argument("--claude-outcome", default="")
    a = ap.parse_args(argv)

    paths: list[Path] = []
    if a.incidents_file:
        fp = Path(a.incidents_file)
        if fp.exists():
            paths.extend(Path(line.strip()) for line in fp.read_text().splitlines() if line.strip())
    paths.extend(Path(p) for p in a.incident if p)

    enabled = os.environ.get("ALERTS_ENABLED", "true").lower() not in ("false", "0", "no", "off")
    results = process_run(
        incident_paths=paths,
        mode=a.mode,
        workflow=a.workflow,
        run_url=a.run_url,
        default_branch=a.default_branch,
        token=os.environ.get("GITHUB_TOKEN"),
        repo=os.environ.get("GITHUB_REPOSITORY"),
        enabled=enabled,
        claude_outcome=a.claude_outcome,
    )
    if not results:
        print("alerts: nothing to alert")
    for line in results:
        print("alerts:", line)


if __name__ == "__main__":
    main()
