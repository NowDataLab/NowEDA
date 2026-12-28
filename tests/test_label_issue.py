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


def test_apply_labels_handles_concurrent_label_creation(monkeypatch):
    repo = "NowDataLab/NowEDA"
    names = iter([set(), {"needs-triage"}])
    monkeypatch.setattr(label_issue, "repository_labels", lambda _: next(names))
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
