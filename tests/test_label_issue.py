import json
from subprocess import CompletedProcess

import pytest

from scripts import label_issue


@pytest.mark.parametrize(("area", "existing", "expected"), [
    ("Reading files or large mode", ["bug"], ["needs-triage", "area: io"]),
    ("Charts", ["bug", "area: charts"], ["needs-triage"]),
    ("Docs, tutorials, or playground notebooks", ["bug"], ["needs-triage", "documentation"]),
    ("Something else", ["bug"], ["needs-triage"]),
    ("Charts", [], ["needs-triage"]),
    ("Charts", ["Bug", "needs-triage"], ["area: charts"]),
    ("Charts && unexpected input", ["bug"], ["needs-triage"]),
])
def test_labels_use_only_an_allowed_bug_form_area(area, existing, expected):
    issue = {
        "body": f"### Where did you run into the problem?\r\n\r\n{area}\r\n\r\n### What happened?\r\n\r\nA description.",
        "labels": [{"name": name} for name in existing],
    }
    assert label_issue.issue_labels(issue) == expected


def test_blank_issue_gets_triage_only():
    assert label_issue.issue_labels({"body": None}) == ["needs-triage"]


def test_beginner_issue_does_not_go_back_to_triage():
    assert label_issue.issue_labels({"labels": [{"name": "Good first issue"}]}) == []
    events = [
        {"event": "unlabeled", "actor": {"type": "Bot"}, "label": {"name": "needs-triage"}},
        {"event": "unlabeled", "actor": {"type": "User"}, "label": {"name": "Help Wanted"}},
        {"event": "labeled", "actor": {"type": "Bot"}, "label": {"name": "help wanted"}},
    ]
    assert label_issue.manually_removed_labels(events) == {"needs-triage", "help wanted"}
    events.append({"event": "labeled", "actor": {"type": "User"}, "label": {"name": "help wanted"}})
    assert label_issue.manually_removed_labels(events) == {"needs-triage"}


def test_apply_labels_handles_concurrent_label_creation(monkeypatch):
    repo = "NowDataLab/NowEDA"
    names = iter([set(), {"needs-triage"}])
    monkeypatch.setattr(label_issue, "repository_labels", lambda _: next(names))
    monkeypatch.setattr(label_issue, "list_repo_items", lambda *_: [])
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        if args[1:3] == ["label", "create"]:
            return CompletedProcess(args, 1, stderr="label already exists")
        return CompletedProcess(args, 0)

    monkeypatch.setattr(label_issue.subprocess, "run", run)
    label_issue.add_issue_labels(repo, {"number": 42, "labels": [{"name": "question"}]})

    assert calls[0][0] == ["gh", "label", "create", "needs-triage", "--repo", repo, "--color", "7057ff"]
    args, kwargs = calls[1]
    assert args == ["gh", "api", "--method", "POST", f"repos/{repo}/issues/42/labels", "--input", "-", "--silent"]
    assert json.loads(kwargs["input"]) == {"labels": ["needs-triage"]}
    assert kwargs["check"]


def test_already_labeled_issue_avoids_api_calls(monkeypatch):
    def unexpected_call(*args, **kwargs):
        pytest.fail("No API calls are needed when the issue has all matching labels.")

    monkeypatch.setattr(label_issue, "repository_labels", unexpected_call)
    label_issue.add_issue_labels("NowDataLab/NowEDA", {"labels": [{"name": "needs-triage"}]})


def test_delayed_issue_labeling_also_respects_manual_removal(monkeypatch):
    monkeypatch.setattr(label_issue, "list_repo_items", lambda *_: [
        {"event": "unlabeled", "actor": {"type": "User"}, "label": {"name": "needs-triage"}},
    ])

    def unexpected_call(*args, **kwargs):
        pytest.fail("A human removed the label before the issue job could finish.")

    monkeypatch.setattr(label_issue, "repository_labels", unexpected_call)
    label_issue.add_issue_labels("NowDataLab/NowEDA", {"number": 42, "labels": []})


@pytest.mark.parametrize(("key", "expected"), [
    ("advisory:pillow", ["needs-triage", "dependencies", "security"]),
    ("advisory:pillow:CVE-2026-1", ["needs-triage", "dependencies", "security"]),
    ("published-docs", ["needs-triage", "documentation"]),
    ("source-ci", ["needs-triage", "ci"]),
])
def test_repo_health_issues_get_labels_for_their_findings(key, expected):
    issue = {"body": f"<!-- noweda-health:{key} -->", "user": {"login": "github-actions[bot]"}}
    assert label_issue.issue_labels(issue) == expected
    issue["user"]["login"] = "contributor"
    assert label_issue.issue_labels(issue) == ["needs-triage"]


def test_issue_open_event_labels_the_new_issue_directly(monkeypatch, tmp_path):
    repo = "NowDataLab/NowEDA"
    issue = {"number": 70, "labels": [{"name": "bug"}]}
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps({"action": "opened", "issue": issue}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "issues")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event_path))
    called = []
    monkeypatch.setattr(label_issue, "add_issue_labels", lambda *args: called.append(args))

    label_issue.main()

    assert called == [(repo, issue)]


def test_scheduled_issue_sweep_backfills_only_bot_authored_health_findings(monkeypatch):
    repo = "NowDataLab/NowEDA"
    advisory = {"number": 65, "body": "<!-- noweda-health:advisory:pillow -->",
                "user": {"login": "github-actions[bot]"}}
    items = [
        advisory,
        dict(advisory, number=24, pull_request={}),
        dict(advisory, number=66, body=None),
        dict(advisory, number=67, user={"login": "contributor"}),
    ]
    monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setattr(label_issue, "list_repo_items", lambda *_: items)
    called = []
    monkeypatch.setattr(label_issue, "add_issue_labels", lambda *args: called.append(args))

    label_issue.main()

    assert called == [(repo, advisory)]


@pytest.mark.parametrize("trigger", ["schedule", "workflow_dispatch"])
def test_refresh_backfills_missing_areas_without_overwriting_or_retriaging(monkeypatch, trigger):
    repo = "NowDataLab/NowEDA"
    bug = {"name": "bug"}
    report = {
        "number": 40, "labels": [bug],
        "body": "### Where did you run into the problem?\n\nCharts",
    }
    items = [
        report,
        dict(report, number=41, labels=[bug, {"name": "area: io"}]),
        dict(report, number=42, labels=[bug, {"name": "area: charts"}]),
        dict(report, number=43, pull_request={}),
        dict(report, number=44, labels=[]),
    ]
    monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    monkeypatch.setenv("GITHUB_EVENT_NAME", trigger)
    monkeypatch.setattr(label_issue, "list_repo_items", lambda *_: items)
    calls = []
    monkeypatch.setattr(label_issue, "add_labels", lambda *args: calls.append(args))
    label_issue.main()
    assert calls == [(repo, 40, ["area: charts"])]
