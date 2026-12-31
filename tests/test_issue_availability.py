"""Exercise the issue label lifecycle without writing to GitHub."""

import json
import subprocess

import pytest

from scripts import issue_availability as bot
from scripts.issue_availability import BEGINNER, HELP, TRIAGE


REPO = "NowDataLab/NowEDA"
HUMAN = {"__typename": "User", "login": "maintainer"}
ACTIONS = {"__typename": "Bot", "login": "github-actions"}


def event(name, actor=HUMAN, *, added=False):
    return {
        "__typename": "LabeledEvent" if added else "UnlabeledEvent",
        "label": {"name": name},
        "actor": actor,
    }


def issue(labels=(), states=(), history=()):
    def connection(nodes):
        return {"nodes": list(nodes), "pageInfo": {"more": False}}

    return {
        "number": 42,
        "state": "OPEN",
        "labels": connection({"name": name} for name in labels),
        "closedByPullRequestsReferences": connection(
            {"state": state, "repository": {"nameWithOwner": REPO}} for state in states
        ),
        "timelineItems": connection(history),
    }


def test_beginner_review_claim_close_and_second_claim():
    current = issue([TRIAGE, "bug", "area: io", BEGINNER])

    def apply_and_repeat(add, remove):
        assert bot.availability_changes(REPO, current) == (add, remove)
        labels = current["labels"]["nodes"]
        history = current["timelineItems"]["nodes"]
        for name in remove:
            labels.remove({"name": name})
            history.append(event(name, ACTIONS))
        for name in add:
            labels.append({"name": name})
            history.append(event(name, ACTIONS, added=True))
        assert bot.availability_changes(REPO, current) == ([], [])

    apply_and_repeat([HELP], [TRIAGE])
    links = current["closedByPullRequestsReferences"]["nodes"]
    links.extend(issue(states=["OPEN", "OPEN"])["closedByPullRequestsReferences"]["nodes"])
    links[0]["isDraft"] = True
    apply_and_repeat([], [BEGINNER, HELP])
    links[1]["state"] = "CLOSED"
    apply_and_repeat([], [])
    links[0]["state"] = "CLOSED"
    apply_and_repeat([BEGINNER, HELP], [])
    links[1]["state"] = "OPEN"
    apply_and_repeat([], [BEGINNER, HELP])
    links[1]["state"] = "MERGED"
    apply_and_repeat([], [])
    assert current["labels"]["nodes"] == [{"name": "bug"}, {"name": "area: io"}]


@pytest.mark.parametrize(("current", "expected"), [
    (issue([TRIAGE, "bug"]), ([], [])),
    (issue(["Good First Issue", "Needs-Triage"]), ([HELP], [TRIAGE])),
    (issue([BEGINNER], history=[event(HELP)]), ([], [])),
    (issue([BEGINNER, HELP, TRIAGE], history=[event(TRIAGE, ACTIONS), event(TRIAGE, added=True)]), ([], [])),
    (issue([HELP], ["OPEN"]), ([], [HELP])),
    (issue([], ["CLOSED"], [event(HELP, ACTIONS)]), ([HELP], [])),
    (issue([BEGINNER, TRIAGE], ["OPEN"]), ([], [TRIAGE, BEGINNER])),
    (issue([], ["CLOSED"], [event(BEGINNER, ACTIONS)]), ([BEGINNER, HELP], [])),
    (issue([], ["CLOSED"], [event(BEGINNER), event(HELP)]), ([], [])),
    (issue([], ["CLOSED"], [event(BEGINNER, ACTIONS), event(HELP)]), ([BEGINNER], [])),
    (issue([], ["CLOSED"], [event(HELP, ACTIONS), event(HELP, added=True), event(HELP)]), ([], [])),
    (issue([HELP], ["OPEN"], [event(HELP, ACTIONS), event(HELP, added=True)]), ([], [])),
    (issue(history=[event(BEGINNER, None)]), ([], [])),
    (issue(history=[event(BEGINNER, {"__typename": "Bot", "login": "other"})]), ([], [])),
    (issue(history=[event(BEGINNER, {"__typename": "User", "login": "github-actions"})]), ([], [])),
])
def test_only_undo_our_own_removals(current, expected):
    assert bot.availability_changes(REPO, current) == expected


def test_explicit_return_to_triage_is_different_from_labels_set_together():
    first = dict(event(BEGINNER, added=True), createdAt="2026-01-01T00:00:00Z")
    triage = dict(event(TRIAGE, added=True), createdAt=first["createdAt"])
    current = issue([BEGINNER, HELP, TRIAGE], history=[first, triage])
    assert bot.availability_changes(REPO, current) == ([], [TRIAGE])
    triage["createdAt"] = "2026-01-02T00:00:00Z"
    assert bot.availability_changes(REPO, current) == ([], [])


def test_return_to_triage_blocks_restoration_until_a_new_approval():
    history = [
        dict(event(BEGINNER, added=True), createdAt="2026-01-01T00:00:00Z"),
        event(HELP, ACTIONS, added=True),
        event(BEGINNER, ACTIONS),
        event(HELP, ACTIONS),
        dict(event(TRIAGE, added=True), createdAt="2026-01-02T00:00:00Z"),
    ]
    for state in ("OPEN", "CLOSED"):
        current = issue([TRIAGE], [state], history)
        assert bot.availability_changes(REPO, current) == ([], [])

    history.append(dict(event(BEGINNER, added=True), createdAt="2026-01-03T00:00:00Z"))
    approved = issue([BEGINNER, TRIAGE], ["CLOSED"], history)
    assert bot.availability_changes(REPO, approved) == ([HELP], [TRIAGE])
    history.extend([event(HELP, ACTIONS, added=True), event(TRIAGE, ACTIONS)])
    refreshed = issue([BEGINNER, HELP], ["CLOSED"], history)
    assert bot.availability_changes(REPO, refreshed) == ([], [])


def test_return_to_triage_with_only_help_hidden_respects_manual_edits():
    history = [event(HELP, ACTIONS), event(TRIAGE, added=True)]
    assert bot.availability_changes(REPO, issue([TRIAGE], ["CLOSED"], history)) == ([], [])
    history.append(event(TRIAGE))
    assert bot.availability_changes(REPO, issue([], ["CLOSED"], history)) == ([HELP], [])


def test_closed_issues_and_foreign_prs_do_not_claim_work():
    current = issue([BEGINNER, HELP], ["OPEN"])
    current["state"] = "CLOSED"
    assert bot.availability_changes(REPO, current) == ([], [])
    current["state"] = "OPEN"
    current["closedByPullRequestsReferences"]["nodes"][0]["repository"]["nameWithOwner"] = "other/NowEDA"
    assert bot.availability_changes(REPO, current) == ([], [])


@pytest.mark.parametrize("field", bot.CONNECTIONS)
def test_missing_connection_cannot_restore_or_drop_labels(field):
    current = issue([BEGINNER, TRIAGE])
    current[field] = None
    assert bot.availability_changes(REPO, current) == ([], [])


def page(nodes, more=False):
    return {"nodes": nodes, "pageInfo": {"hasNextPage": more}}


def test_real_commands_paginate_and_recheck_candidates_before_writing(monkeypatch):
    current = issue([BEGINNER, HELP], ["OPEN"])
    updated = issue([BEGINNER, HELP], ["CLOSED"])
    deletes = []

    def read(command, text):
        assert text and command[:3] == ["gh", "api", "graphql"]
        if "--paginate" in command:
            assert "--slurp" in command
            return json.dumps([
                {"data": {"repository": {"issues": page([issue([TRIAGE])], True)}}},
                {"data": {"repository": {"issues": page([current])}}},
            ])
        assert "--slurp" not in command and "number=42" in command
        return json.dumps({"data": {"repository": {"issue": updated}}})

    monkeypatch.setattr(bot.subprocess, "check_output", read)
    monkeypatch.setattr(bot.subprocess, "run", lambda args, **kw: deletes.append(args))
    bot.refresh(REPO)
    bot.refresh(REPO, apply=True)
    assert deletes == []
    updated = current
    bot.refresh(REPO, apply=True)
    assert deletes == [
        ["gh", "api", "--method", "DELETE", f"repos/{REPO}/issues/42/labels/{name}", "--silent"]
        for name in ("good%20first%20issue", "help%20wanted")
    ]


def test_restore_only_missing_labels_and_honor_a_last_second_manual_removal(monkeypatch):
    current = issue(["bug"], ["CLOSED"], [event(BEGINNER, ACTIONS), event(HELP, ACTIONS)])
    posts = []

    def read(command, text):
        if command[2] == "graphql":
            if "--paginate" in command:
                return json.dumps([{"data": {"repository": {"issues": page([current])}}}])
            return json.dumps({"data": {"repository": {"issue": current}}})
        if f"repos/{REPO}/issues/42/events?per_page=100" in command:
            return json.dumps([[
                {"event": "unlabeled", "label": {"name": BEGINNER}, "actor": {"type": "Bot"}},
                {"event": "unlabeled", "label": {"name": HELP}, "actor": {"type": "User"}},
            ]])
        assert f"repos/{REPO}/labels" in command
        return f"{BEGINNER}\n{HELP}\n"

    def write(command, **kwargs):
        assert command[2:5] == ["--method", "POST", f"repos/{REPO}/issues/42/labels"]
        posts.append(json.loads(kwargs["input"]))

    monkeypatch.setattr(bot.subprocess, "check_output", read)
    monkeypatch.setattr(bot.subprocess, "run", write)
    bot.refresh(REPO)
    assert posts == []
    bot.refresh(REPO, apply=True)
    assert posts == [{"labels": [BEGINNER]}]


def test_late_manual_removal_on_next_history_page_wins(monkeypatch):
    current = issue([BEGINNER])
    current["timelineItems"]["pageInfo"]["more"] = True

    def pages(repo, query, number):
        assert repo == REPO and number == 42
        assert "timelineItems(first: 100" in query and "after: $endCursor" in query
        return [
            {"issue": {"timelineItems": page([event(HELP, ACTIONS)], True)}},
            {"issue": {"timelineItems": page([event(HELP, added=True), event(HELP)])}},
        ]
    monkeypatch.setattr(bot, "github_pages", pages)
    assert bot.availability_changes(REPO, bot.complete_issue(REPO, current)) == ([], [])


def test_incomplete_github_read_fails_before_writes(monkeypatch):
    monkeypatch.setattr(bot.subprocess, "check_output", lambda *a, **k: '[{"errors": [{}]}]')
    with pytest.raises(RuntimeError, match="Could not read"):
        bot.refresh(REPO, apply=True)
    with pytest.raises(RuntimeError, match="last page"):
        bot.all_nodes([page([issue([BEGINNER])], True)])


def test_concurrent_removal_must_be_verified(monkeypatch):
    def missing(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 404")
    monkeypatch.setattr(bot.subprocess, "run", missing)
    monkeypatch.setattr(bot, "list_repo_items", lambda *_: [])
    bot.remove_label(REPO, 42, HELP)
    monkeypatch.setattr(bot, "list_repo_items", lambda *_: [{"name": HELP}])
    with pytest.raises(subprocess.CalledProcessError):
        bot.remove_label(REPO, 42, HELP)
