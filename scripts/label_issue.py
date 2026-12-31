"""Label new issues and fill in missing bug report and repository health labels."""

import json
import os
from pathlib import Path
import re
import subprocess


AREA_LABELS = {
    "Installation or import": "area: setup",
    "Reading files or large mode": "area: io",
    "Statistics or data comparison": "area: analysis",
    "Charts": "area: charts",
    "Model guidance": "area: ml",
    "Reports or command line": "area: reports",
    "Docs, tutorials, or playground notebooks": "documentation",
}
AREA_FIELD = re.compile(
    r"^### Where did you run into the problem\?[ \t]*\r?\n(?:[ \t]*\r?\n)*([^\r\n]*)",
    re.MULTILINE,
)
HEALTH_MARKER = re.compile(r"<!-- noweda-health:([A-Za-z0-9._:+-]+) -->")


def health_issue_key(issue):
    if (issue.get("user") or {}).get("login") == "github-actions[bot]":
        marker = HEALTH_MARKER.match(issue.get("body") or "")
        if marker:
            return marker[1]
    return None


def issue_labels(issue):
    existing = {label["name"].casefold() for label in issue.get("labels", [])}
    labels = [] if "good first issue" in existing else ["needs-triage"]
    health_key = health_issue_key(issue)
    if health_key:
        if health_key.startswith("advisory:"):
            labels.extend(("dependencies", "security"))
        elif health_key == "published-docs":
            labels.append("documentation")
        else:
            labels.append("ci")
    elif "bug" in existing and not any(name.startswith("area:") for name in existing):
        area = AREA_FIELD.search(issue.get("body") or "")
        if area and area[1].strip() in AREA_LABELS:
            labels.append(AREA_LABELS[area[1].strip()])
    return [label for label in labels if label not in existing]


def repository_labels(repository):
    names = subprocess.check_output(
        ["gh", "api", "--paginate", f"repos/{repository}/labels", "--jq", ".[].name"],
        text=True,
    )
    return {name.casefold() for name in names.splitlines()}


def list_repo_items(repository, resource):
    pages = json.loads(subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", f"repos/{repository}/{resource}?per_page=100"],
        text=True,
    ))
    return [item for page in pages for item in page]


def manually_removed_labels(events):
    """Keep a manual removal in force until someone explicitly puts the label back."""
    removed = set()
    for event in events:
        action = event.get("event")
        name = ((event.get("label") or {}).get("name") or "").casefold()
        if action not in {"labeled", "unlabeled"} or not name:
            continue
        actor = event.get("actor") or {}
        if actor.get("type") == "Bot" or actor.get("login", "").casefold().endswith("[bot]"):
            # Once reviewed, even an automated health issue stays out of triage.
            if name == "needs-triage" and action == "unlabeled":
                removed.add(name)
            continue
        if action == "unlabeled":
            removed.add(name)
        else:
            removed.discard(name)
    return removed


def add_labels(repository, number, labels):
    if not labels:
        return
    history = list_repo_items(repository, f"issues/{number}/events")
    removed = manually_removed_labels(history)
    labels = [label for label in labels if label.casefold() not in removed]
    if not labels:
        return

    existing = repository_labels(repository)
    for label in labels:
        if label not in existing:
            created = subprocess.run(
                ["gh", "label", "create", label, "--repo", repository, "--color", "7057ff"],
                text=True,
                capture_output=True,
            )
            # Another issue or the PR labeler may have created it concurrently.
            if created.returncode and label not in repository_labels(repository):
                raise RuntimeError(f"Could not create label {label!r}: {created.stderr.strip()}")

    subprocess.run(
        ["gh", "api", "--method", "POST", f"repos/{repository}/issues/{number}/labels", "--input", "-", "--silent"],
        input=json.dumps({"labels": labels}),
        text=True,
        check=True,
    )


def add_issue_labels(repository, issue):
    labels = issue_labels(issue)
    if labels:
        add_labels(repository, int(issue["number"]), labels)


def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    event_name = os.environ["GITHUB_EVENT_NAME"]
    if event_name == "issues":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        if event.get("action") == "opened" and "issue" in event:
            add_issue_labels(repository, event["issue"])
    elif event_name in {"schedule", "workflow_dispatch"}:
        # Issues created with GITHUB_TOKEN do not trigger another workflow.
        for issue in list_repo_items(repository, "issues"):
            if "pull_request" in issue:
                continue
            if health_issue_key(issue):
                add_issue_labels(repository, issue)
            else:
                # Backfill recognized form areas without reopening triage on old issues.
                areas = [label for label in issue_labels(issue) if label != "needs-triage"]
                if areas:
                    add_labels(repository, int(issue["number"]), areas)


if __name__ == "__main__":
    main()
