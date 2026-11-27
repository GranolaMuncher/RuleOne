"""Tests for deduplicated `needs-owner` GitHub Issue alerting."""
from pathlib import Path

from ruleone.alerts import dedup_key, fallback_failure_incident, parse_incident, process_run, sync_alert


class _Resp:
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeGitHub:
    def __init__(self):
        self.issues = []
        self.comments = {}
        self.labels = []

    def get(self, url, headers=None, params=None, timeout=30):
        if url.endswith("/issues"):
            return _Resp(list(self.issues))
        if "/comments" in url:
            num = int(url.split("/issues/")[1].split("/")[0])
            return _Resp(list(self.comments.get(num, [])))
        return _Resp([])

    def post(self, url, headers=None, json=None, timeout=30):
        if url.endswith("/labels"):
            self.labels.append(json)
            return _Resp(json, 201)
        if url.endswith("/issues"):
            num = len(self.issues) + 1
            iss = {"number": num, "title": json["title"], "body": json["body"], "labels": json["labels"]}
            self.issues.append(iss)
            return _Resp(iss, 201)
        if "/comments" in url:
            num = int(url.split("/issues/")[1].split("/")[0])
            self.comments.setdefault(num, []).append({"body": json["body"]})
            return _Resp({"id": len(self.comments[num])}, 201)
        raise AssertionError(f"unexpected POST {url}")


SAMPLE_INCIDENT = """---
date: 2026-11-13
mode: failure
status: needs-owner
workflow: Radar (daily news and filings)
branch: -
---
# Radar: git pull lost credentials

**What happened.** Run failed on git pull --rebase.
**Root cause.** claude-code-action stripped git auth headers.
**Owner action.** Apply the composite action diff to `.github/workflows/radar.yml`.
"""


def test_parse_incident_and_dedup_key(tmp_path: Path):
    p = tmp_path / "2026-11-13-failure-radar-git-auth.md"
    p.write_text(SAMPLE_INCIDENT)
    inc = parse_incident(p)
    assert inc["status"] == "needs-owner"
    assert inc["mode"] == "failure"
    assert inc["workflow"] == "Radar (daily news and filings)"
    assert inc["title"] == "Radar: git pull lost credentials"
    assert dedup_key(inc) == "failure:radar-daily-news-and-filings"


def test_sync_alert_opens_deduplicates_and_is_idempotent(tmp_path: Path):
    gh = FakeGitHub()
    p1 = tmp_path / "2026-11-13-failure-radar.md"
    p1.write_text(SAMPLE_INCIDENT)
    p2 = tmp_path / "2026-11-14-failure-radar-recurred.md"
    p2.write_text(SAMPLE_INCIDENT.replace("2026-11-13", "2026-11-14"))

    # First occurrence opens one issue
    r1 = sync_alert(parse_incident(p1), "tok", "owner/repo", "main", "https://run/1", session=gh)
    assert r1.startswith("opened issue #1")
    assert len(gh.issues) == 1
    assert gh.issues[0]["labels"] == ["needs-owner"]
    assert "Apply the composite action diff" in gh.issues[0]["body"]

    # Exact replay of the same incident is idempotent (no duplicate comment)
    r1_dup = sync_alert(parse_incident(p1), "tok", "owner/repo", "main", "https://run/1", session=gh)
    assert r1_dup == "already reported on issue #1"
    assert len(gh.comments.get(1, [])) == 0

    # Next-day recurrence comments on the same issue rather than opening #2
    r2 = sync_alert(parse_incident(p2), "tok", "owner/repo", "main", "https://run/2", session=gh)
    assert r2.startswith("commented on issue #1")
    assert len(gh.issues) == 1
    assert len(gh.comments[1]) == 1
    assert "https://run/2" in gh.comments[1][0]["body"]

    # Replay of day-2 recurrence is also idempotent
    r2_dup = sync_alert(parse_incident(p2), "tok", "owner/repo", "main", "https://run/2", session=gh)
    assert r2_dup == "already reported on issue #1"
    assert len(gh.comments[1]) == 1


def test_sync_alert_skips_non_owner_statuses_and_respects_disabled(tmp_path: Path):
    gh = FakeGitHub()
    p = tmp_path / "2026-11-15-health-ok.md"
    p.write_text(SAMPLE_INCIDENT.replace("status: needs-owner", "status: fixed-on-branch"))
    assert sync_alert(parse_incident(p), "tok", "owner/repo", session=gh) == "skipped (status=fixed-on-branch)"
    assert gh.issues == []

    p2 = tmp_path / "2026-11-16-owner.md"
    p2.write_text(SAMPLE_INCIDENT)
    assert sync_alert(parse_incident(p2), "tok", "owner/repo", enabled=False, session=gh) == "alerts disabled"
    assert gh.issues == []


def test_process_run_falls_back_when_failure_has_no_incident_note():
    gh = FakeGitHub()
    res = process_run(
        incident_paths=[],
        mode="failure",
        workflow="Weekly Rule One run",
        run_url="https://github.com/owner/repo/actions/runs/99",
        default_branch="main",
        token="tok",
        repo="owner/repo",
        claude_outcome="skipped",
        today="2026-11-26",
        session=gh,
    )
    assert len(res) == 1 and res[0].startswith("opened issue #1")
    assert "Weekly Rule One run" in gh.issues[0]["title"]
    assert "skipped" in gh.issues[0]["body"]
    # Non-failure mode with no incidents does nothing
    assert process_run([], "health", "", "", "main", "tok", "owner/repo", session=gh) == []
    assert fallback_failure_incident("Deploy site", "", "2026-11-26")["status"] == "needs-owner"
