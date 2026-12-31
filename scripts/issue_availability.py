"""Refresh beginner and help-wanted labels using GitHub's linked PRs and label history."""

import argparse
import json
import os
import subprocess
from urllib.parse import quote

from scripts.label_issue import add_labels, list_repo_items


BEGINNER = "good first issue"
HELP = "help wanted"
TRIAGE = "needs-triage"

# Ask GitHub for actual closing links, including manually linked PRs. A mention
# in a comment or a "Related to #123" in the body does not claim an issue.
CONNECTIONS = {
    "labels": ("", "name"),
    "closedByPullRequestsReferences": (", includeClosedPrs: true", "state repository { nameWithOwner }"),
    "timelineItems": (", itemTypes: [LABELED_EVENT, UNLABELED_EVENT]", """
        __typename
        ... on LabeledEvent { createdAt actor { __typename login } label { name } }
        ... on UnlabeledEvent { actor { __typename login } label { name } }
    """),
}


def selection(field, *, paginate=False):
    """Expose one pagination cursor at a time to gh api --paginate."""
    options, fields = CONNECTIONS[field]
    cursor = ", after: $endCursor" if paginate else ""
    page_info = "hasNextPage endCursor" if paginate else "more: hasNextPage"
    return f"{field}(first: 100{options}{cursor}) {{ nodes {{ {fields} }} pageInfo {{ {page_info} }} }}"


ISSUE_FIELDS = "number state " + " ".join(selection(field) for field in CONNECTIONS)
OPEN_ISSUES = """
query($owner: String!, $name: String!, $endCursor: String) {
  repository(owner: $owner, name: $name) {
    issues(first: 25, after: $endCursor, states: OPEN, orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes { """ + ISSUE_FIELDS + """ }
    }
  }
}
"""
SINGLE_ISSUE = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { issue(number: $number) { """ + ISSUE_FIELDS + """ } }
}
"""


def github_pages(repository, query, number=None):
    owner, name = repository.split("/")
    command = [
        "gh", "api", "graphql", "-f", f"query={query}",
        "-F", f"owner={owner}", "-F", f"name={name}",
    ]
    if "$endCursor" in query:
        command.extend(["--paginate", "--slurp"])
    if number is not None:
        command.extend(["-F", f"number={int(number)}"])
    pages = json.loads(subprocess.check_output(command, text=True))
    if isinstance(pages, dict):
        pages = [pages]
    if not pages or any(page.get("errors") for page in pages):
        raise RuntimeError("Could not read the open issues from GitHub.")
    return [page["data"]["repository"] for page in pages]


def all_nodes(batches):
    if batches[-1]["pageInfo"]["hasNextPage"]:
        raise RuntimeError("GitHub did not return the last page.")
    return [issue for batch in batches for issue in batch["nodes"]]


def complete_issue(repository, issue):
    # Busy issues can have more than 100 label events. Only those need extra calls.
    for field in CONNECTIONS:
        if issue[field] and issue[field]["pageInfo"]["more"]:
            query = """
            query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
              repository(owner: $owner, name: $name) {
                issue(number: $number) { """ + selection(field, paginate=True) + """ }
              }
            }
            """
            pages = github_pages(repository, query, issue["number"])
            nodes = all_nodes([page["issue"][field] for page in pages])
            issue[field] = {"nodes": nodes, "pageInfo": {"more": False}}
    return issue


def availability_changes(repository, issue):
    """Return only the labels to add and remove, leaving all other labels alone."""
    if issue["state"] != "OPEN":
        return [], []
    links = issue["closedByPullRequestsReferences"]
    for connection in (links, issue["labels"], issue["timelineItems"]):
        if not connection or connection["pageInfo"]["more"] or None in connection["nodes"]:
            print(f"::warning::Skipping #{issue['number']} because its GitHub data is incomplete.")
            return [], []

    labels = {item["name"].casefold() for item in issue["labels"]["nodes"]}
    # Only restore a label we took off. An explicit re-add after a removal
    # is also a maintainer override, even while a PR is still open.
    hidden = set()
    removed = set()
    keep = set()
    approved_at = None
    for event in issue["timelineItems"]["nodes"]:
        name = event["label"]["name"].casefold()
        actor = event.get("actor") or {}
        ours = actor.get("__typename") == "Bot" and actor.get("login") in {
            "github-actions", "github-actions[bot]",
        }
        hidden.discard(name)
        keep.discard(name)
        if event["__typename"] == "UnlabeledEvent":
            removed.add(name)
            if ours:
                hidden.add(name)
        elif not ours:
            if name == BEGINNER:
                approved_at = event.get("createdAt")
                # A new explicit approval supersedes an earlier return to triage.
                keep.discard(TRIAGE)
            # Respect a maintainer who explicitly sends an approved task back
            # to triage. Labels set together on creation share a timestamp.
            if name in removed or (name == TRIAGE and (
                BEGINNER in hidden or HELP in hidden
                or (approved_at and event.get("createdAt", "") > approved_at)
            )):
                keep.add(name)

    claimed = any(
        pr["repository"]["nameWithOwner"].casefold() == repository.casefold() and pr["state"] != "CLOSED"
        for pr in links["nodes"]
    )
    add, remove = [], []
    beginner = BEGINNER in labels or BEGINNER in hidden
    if beginner and TRIAGE in labels and TRIAGE not in keep:
        remove.append(TRIAGE)
    if claimed:
        remove.extend(name for name in (BEGINNER, HELP) if name in labels and name not in keep)
    elif TRIAGE not in keep:
        if BEGINNER in hidden and BEGINNER not in labels:
            add.append(BEGINNER)
        if HELP not in labels and (HELP in hidden or (beginner and HELP not in removed)):
            add.append(HELP)
    return add, remove


def remove_label(repository, number, label):
    try:
        subprocess.run([
            "gh", "api", "--method", "DELETE",
            f"repos/{repository}/issues/{number}/labels/{quote(label, safe='')}", "--silent",
        ], check=True, text=True, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as error:
        # A concurrent removal is fine. Fail on missing permissions or a stale repository.
        if "HTTP 404" not in (error.stderr or ""):
            raise
        current = list_repo_items(repository, f"issues/{number}/labels")
        if any(item["name"].casefold() == label for item in current):
            raise


def refresh(repository, *, apply=False):
    issues = all_nodes([page["issues"] for page in github_pages(repository, OPEN_ISSUES)])
    changed = 0
    for issue in issues:
        add, remove = availability_changes(repository, complete_issue(repository, issue))
        if not (add or remove):
            continue
        number = int(issue["number"])
        if apply:
            # Respect edits made since the sweep started, including a PR closing.
            latest = github_pages(repository, SINGLE_ISSUE, number)[0]["issue"]
            add, remove = availability_changes(repository, complete_issue(repository, latest))
            if not (add or remove):
                continue
        print(f"#{number} add {add}, remove {remove}")
        changed += 1
        if apply:
            add_labels(repository, number, add)
            for label in remove:
                remove_label(repository, number, label)
    print(f"Checked {len(issues)} open issues. {changed} need label changes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply changes instead of previewing them.")
    refresh(os.environ["GITHUB_REPOSITORY"], apply=parser.parse_args().apply)
