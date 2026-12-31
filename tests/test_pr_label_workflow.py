"""Check that the PR sweep uses trusted code and honors per-item overrides."""

import json
from pathlib import Path

from scripts import label_issue, label_pull_requests


WORKFLOW = (Path(__file__).resolve().parents[1] / ".github/workflows/label-issues-and-pull-requests.yml").read_text(
    encoding="utf-8"
)
REPO = "NowDataLab/NowEDA"


def test_pr_labeler_runs_only_on_main_from_a_trusted_trigger():
    assert WORKFLOW.startswith("name: Label issues and pull requests\n")
    assert "\n  pull_request_target:" not in WORKFLOW
    assert "\n  schedule:" in WORKFLOW
    assert "\n  workflow_dispatch:" in WORKFLOW
    assert "\n  issues:\n    types: [opened, reopened, labeled, unlabeled]" in WORKFLOW
    assert '\n  workflow_run:\n    workflows: ["Validate pull request"]\n    types: [requested]' in WORKFLOW
    requirements = (Path(__file__).resolve().parents[1] / ".github/workflows/pr-requirements.yml").read_text(
        encoding="utf-8"
    )
    assert requirements.startswith("name: Validate pull request\n")
    for action in ("opened", "reopened", "edited", "synchronize", "closed"):
        assert f"      - {action}\n" in requirements
    assert "if: github.event.action != 'closed'" in requirements
    assert "workflow_run.head" not in WORKFLOW and "download-artifact" not in WORKFLOW
    issue_job = WORKFLOW.split("\n  issues:\n    name: Label issues", 1)[1].split("\n  pull-requests:", 1)[0]
    assert "github.ref == 'refs/heads/main'" in issue_job
    assert "github.event.workflow_run.event == 'pull_request'" in issue_job
    assert "pull-requests: read" in issue_job
    assert "group: label-issues\n      queue: max" in issue_job
    for name in ("good first issue", "needs-triage", "help wanted"):
        assert f"github.event.label.name == '{name}'" in issue_job
    assert "run: python scripts/label_issue.py" in issue_job
    assert "run: python -m scripts.issue_availability --apply" in issue_job
    pr_job = WORKFLOW.split("\n  pull-requests:\n", 1)[1]
    assert "github.ref == 'refs/heads/main'" in pr_job
    assert "github.event.workflow_run.event == 'pull_request'" in pr_job
    assert "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'" in pr_job
    assert "persist-credentials: false" in pr_job
    assert "run: python -m scripts.label_pull_requests" in pr_job


def test_refresh_leaves_maintainer_replacement_alone(monkeypatch):
    pull_request = {"number": 63, "labels": [{"name": "maintainer pick"}]}
    rules = {"documentation": ["docs/**"], "tests": ["tests/**"]}
    events = [
        {"event": "unlabeled", "actor": {"type": "User"}, "label": {"name": "Documentation"}},
        {"event": "labeled", "actor": {"type": "User"}, "label": {"name": "maintainer pick"}},
    ]
    posts = []

    def list_items(repository, resource):
        assert repository == REPO
        if resource == "pulls/63/files":
            return [{"filename": "docs/a.md"}, {"filename": "tests/test_a.py"}]
        assert resource == "issues/63/events"
        return events

    monkeypatch.setattr(label_pull_requests, "list_repo_items", list_items)
    monkeypatch.setattr(label_issue, "list_repo_items", list_items)
    monkeypatch.setattr(label_issue, "repository_labels", lambda _: {"tests", "documentation"})
    monkeypatch.setattr(label_issue.subprocess, "run", lambda args, **kwargs: posts.append((args, kwargs)))

    label_pull_requests.label_pull_request(REPO, pull_request, rules)
    assert len(posts) == 1
    method = posts[0][0]
    assert method[1:5] == ["api", "--method", "POST", f"repos/{REPO}/issues/63/labels"]
    assert json.loads(posts[0][1]["input"]) == {"labels": ["tests"]}

    pull_request["labels"].append({"name": "tests"})
    label_pull_requests.label_pull_request(REPO, pull_request, rules)
    assert len(posts) == 1


def test_bot_removal_does_not_become_a_human_override(monkeypatch):
    monkeypatch.setattr(label_issue, "list_repo_items", lambda *_: [
        {"event": "unlabeled", "actor": {"type": "Bot"}, "label": {"name": "documentation"}},
        {"event": "labeled", "actor": {"type": "User"}, "label": {"name": "documentation"}},
    ])
    monkeypatch.setattr(label_issue, "repository_labels", lambda _: {"documentation"})
    posts = []
    monkeypatch.setattr(label_issue.subprocess, "run", lambda *args, **kwargs: posts.append(kwargs))
    label_issue.add_labels(REPO, 63, ["documentation"])
    assert [json.loads(post["input"]) for post in posts] == [{"labels": ["documentation"]}]


def test_list_repo_items_reads_every_page(monkeypatch):
    def answer(args, text):
        assert args == ["gh", "api", "--paginate", "--slurp", f"repos/{REPO}/issues/63/events?per_page=100"]
        assert text
        return '[[{"id": 1}], [{"id": 2}]]'

    monkeypatch.setattr(label_issue.subprocess, "check_output", answer)
    assert label_issue.list_repo_items(REPO, "issues/63/events") == [{"id": 1}, {"id": 2}]


def test_main_only_labels_open_prs_from_the_config(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    pulls = [{"number": 63, "labels": []}]
    monkeypatch.setattr(label_pull_requests, "list_repo_items", lambda repo, path: pulls if path == "pulls" else [])
    calls = []
    monkeypatch.setattr(label_pull_requests, "label_pull_request", lambda repo, pr, rules: calls.append((repo, pr, rules)))
    label_pull_requests.main()
    assert len(calls) == 1
    repo, pr, rules = calls[0]
    assert (repo, pr) == (REPO, pulls[0])
    assert "docs/**" in rules["documentation"]
    assert set(label_issue.AREA_LABELS.values()) <= rules.keys()
