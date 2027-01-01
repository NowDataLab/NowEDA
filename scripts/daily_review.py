"""Preview or file confirmed findings from the read-only daily review job."""

from datetime import datetime
import inspect
import json
import os
import re
import subprocess

from scripts.label_issue import AREA_LABELS
from scripts.review_probes import CHECKS, valid_values


REPO = "NowDataLab/NowEDA"
PREFIX = "<!-- noweda-codex-review:"
LIMIT = 2


def github(resource, data=None):
    command = ["gh", "api", f"repos/{REPO}/{resource}"]
    if data is not None:
        command.extend(["--method", "POST", "--input", "-"])
    return json.loads(subprocess.check_output(
        command, text=True, input=json.dumps(data) if data is not None else None,
    ))


def history():
    # The issues endpoint also returns pull requests, including merged ones.
    pages = json.loads(subprocess.check_output([
        "gh", "api", "--paginate", "--slurp",
        f"repos/{REPO}/issues?state=all&per_page=100",
    ], text=True))
    if not pages or not all(isinstance(page, list) for page in pages):
        raise ValueError("Incomplete issue history")
    return [item for page in pages for item in page]


def marker(key):
    return f"{PREFIX}{key} -->"


def matches(key, items):
    check = CHECKS[key]
    found = []
    for item in items:
        body = item["body"] or ""
        if (marker(key) in body or item["title"] == check.title
                or re.search(check.related, item["title"] + "\n" + body, re.I)):
            found.append(item["number"])
    return found


def used_today(items, today, zone):
    return sum(
        1 for item in items
        if "pull_request" not in item and re.search(PREFIX + r"[a-z0-9-]+ -->", item["body"] or "")
        and datetime.strptime(item["created_at"], "%Y-%m-%dT%H:%M:%S%z").astimezone(zone).date() == today
    )


def payload(key, result, sha, versions):
    check = CHECKS[key]
    values, expected, actual = result
    if (not valid_values(values) or type(expected) not in (int, bool)
            or type(actual) is not type(expected) or expected == actual
            or not all(0 <= n <= len(values) for n in (expected, actual))):
        raise ValueError("Invalid comparison")
    python, noweda, pandas, matplotlib, duckdb = versions
    url = f"https://github.com/{REPO}"
    source, line = inspect.getsourcelines(check.probe)
    example = "".join(source) + f"\nprint({check.probe.__name__}({values!r}))"
    body = f"""{marker(key)}
Automated NowEDA daily review. The same comparison failed twice on [main at {sha[:8]}]({url}/commit/{sha}).

### Where did you run into the problem?

{check.area}

### What did you expect, and what happened?

{check.measure}. Expected `{expected}`, got `{actual}`. {check.impact}

### How can we reproduce it?

Run this example with that checkout. It prints the expected result first and the observed result second.

```python
{example}
```

### Environment

Linux, Python {python}, NowEDA {noweda}, pandas {pandas}, Matplotlib {matplotlib}, DuckDB {duckdb}.

### Anything else that might help?

Add a regression test that the two results agree for these rows.
See the [check]({url}/blob/{sha}/scripts/review_probes.py#L{line}) and
[relevant module]({url}/blob/{sha}/{check.source}).
"""
    return {"title": check.title, "body": body, "labels": ["bug", "needs-triage", AREA_LABELS[check.area]]}


def review(report, sha, publish, zone):
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Invalid commit")
    versions = report["versions"]
    if not all(re.fullmatch(r"[a-zA-Z0-9.+_-]{1,50}", v) for v in versions):
        raise ValueError("Invalid version")
    proposed = {key: payload(key, result, sha, versions)
                for key, result in report["findings"].items()}
    if not proposed:
        return ["No repeated differences."]
    messages = []
    remaining = LIMIT
    for key, data in proposed.items():
        items = history()
        related = matches(key, items)
        if related:
            messages.append(f"{key} already covered by " + ", ".join(f"#{n}" for n in related))
            continue
        # Track our own budget even if the issues API lags behind a successful write.
        remaining = min(remaining, LIMIT - used_today(items, datetime.now(zone).date(), zone))
        if remaining <= 0:
            messages.append(f"{key} deferred at the daily limit.")
            continue
        if github("commits/main")["sha"] != sha:
            messages.append("Main changed. Run the review again before filing.")
            break
        remaining -= 1
        if not publish:
            messages.append(f"Preview only — {data['title']}")
            continue
        # One attempt only. A future run checks for the marker after any uncertain write.
        number = github("issues", data)["number"]
        issue = github(f"issues/{number}")
        if marker(key) not in (issue["body"] or ""):
            raise RuntimeError("Could not verify the new report")
        messages.append(f"Opened #{number} for {key}.")
    return messages


def publishing_enabled(env):
    if env["GITHUB_REPOSITORY"] != REPO or env["GITHUB_REF"] != "refs/heads/main":
        return False
    event = env["GITHUB_EVENT_NAME"]
    return event == "schedule" or (event == "workflow_dispatch" and env.get("PUBLISH") == "true")


def main():
    from zoneinfo import ZoneInfo

    env = os.environ
    messages = review(json.loads(env["REPORT"]), env["GITHUB_SHA"],
                      publishing_enabled(env), ZoneInfo("America/New_York"))
    with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        for message in messages:
            print(message)
            print("- " + message, file=summary)


if __name__ == "__main__":
    main()
