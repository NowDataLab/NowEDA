"""Add labels from NowEDA's issue form to newly opened GitHub issues."""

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


def issue_labels(issue):
    existing = {label["name"].casefold() for label in issue.get("labels", [])}
    labels = ["needs-triage"]
    if "bug" in existing:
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


def add_issue_labels(repository, issue):
    labels = issue_labels(issue)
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

    number = int(issue["number"])
    subprocess.run(
        ["gh", "api", "--method", "POST", f"repos/{repository}/issues/{number}/labels", "--input", "-", "--silent"],
        input=json.dumps({"labels": labels}),
        text=True,
        check=True,
    )


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    if event.get("action") == "opened" and "issue" in event:
        add_issue_labels(os.environ["GITHUB_REPOSITORY"], event["issue"])


if __name__ == "__main__":
    main()
