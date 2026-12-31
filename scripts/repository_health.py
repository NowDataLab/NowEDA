"""Turn scheduled health checks and public dependency advisories into issues."""

import argparse
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

if __package__:
    from .label_issue import health_issue_key
else:
    from label_issue import health_issue_key


BOOTSTRAP_PACKAGES = {"pip", "setuptools", "wheel"}
GITHUB_ADVISORY = re.compile(r"GHSA(?:-[a-z0-9]{4}){3}")
ADVISORY_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*")
FAILURE_CONCLUSIONS = {"failure", "timed_out"}
RECOVERY_MESSAGES = {
    "source-ci": "The main-branch test and build workflow passed.",
    "macos-smoke": "The macOS wheel and notebook check passed.",
    "python-compatibility": "The supported Python compatibility checks passed.",
    "pypi-smoke": "The published package passed its install and export checks.",
    "dependency-audit": "Both dependency audits completed successfully.",
    "published-docs": "The published documentation and badge checks passed.",
}
CHECK_JOBS = {
    "macos-smoke": re.compile(r"Test and build main / macOS wheel and notebook smoke test"),
    "source-ci": re.compile(r"Test and build main / (?!Verify platform checks$).+"),
    "python-compatibility": re.compile(r"Python \d+(?:\.\d+)+ compatibility smoke test"),
    "pypi-smoke": re.compile(r"Smoke-test the published PyPI package"),
    "published-docs": re.compile(r"Check the published docs"),
}
PYTHON_SETUP_ERROR = re.compile(
    r"The version '([0-9]+(?:\.[0-9]+)+)' with architecture '(x64|x86|arm64)' "
    r"was not found for ((?:Ubuntu|Windows|macOS) [0-9]+(?:\.[0-9]+)*)\."
)
PUBLIC_DOCS_ERROR = re.compile(
    r"Could not load (https://nowdatalab\.github\.io/NowEDA/[A-Za-z0-9/._-]*"
    r"|https://raw\.githubusercontent\.com/NowDataLab/NowEDA/main/examples/customers\.csv)"
)


@dataclass(frozen=True)
class DependencyAdvisory:
    key: str
    identifier: str
    resolutions: tuple
    fixed_versions: tuple
    aliases: tuple = ()

    @property
    def link(self):
        url = (
            f"https://github.com/advisories/{self.key}"
            if GITHUB_ADVISORY.fullmatch(self.key)
            else f"https://osv.dev/vulnerability/{self.identifier}"
        )
        return f"[{self.identifier}]({url})"


@dataclass(frozen=True)
class Finding:
    key: str
    title: str
    details: str
    advisories: tuple = ()

    @property
    def marker(self):
        return f"<!-- noweda-health:{self.key} -->"


def read_advisories(report, status):
    """Validate pip-audit's result before treating exit status 1 as findings."""
    if status not in (0, 1):
        raise ValueError(f"pip-audit exited with unexpected status {status}.")
    dependencies = report["dependencies"]
    if not any(pkg["name"].lower() == "noweda" and "vulns" in pkg for pkg in dependencies):
        raise ValueError("The audit did not scan the installed NowEDA package.")
    if any("skip_reason" in pkg for pkg in dependencies):
        raise ValueError("pip-audit skipped one or more installed packages. See the audit output.")
    if bool(status) != any(pkg["vulns"] for pkg in dependencies):
        raise ValueError("pip-audit's exit status disagrees with its report.")

    advisories = []
    for package in dependencies:
        name = re.sub(r"[-_.]+", "-", package["name"].lower())
        if name in BOOTSTRAP_PACKAGES:
            continue
        for advisory in package["vulns"]:
            github_id = next(
                (alias for alias in advisory.get("aliases", []) if GITHUB_ADVISORY.fullmatch(alias)),
                None,
            )
            advisories.append({
                "package": name,
                "version": package["version"],
                "id": advisory["id"],
                "github_id": github_id,
                "fix_versions": advisory["fix_versions"],
            })
    return advisories


def dependency_findings(advisories, legacy_advisories, audited_noweda_version):
    packages = {}
    audits = (("3.8", legacy_advisories), ("3.11", advisories))
    github_ids = {
        (record["package"], record["id"]): record["github_id"]
        for _, records in audits for record in records
        if record["github_id"] and GITHUB_ADVISORY.fullmatch(record["github_id"])
    }
    for python, records in audits:
        for record in records:
            name, advisory_id = record["package"], record["id"]
            values = (name, advisory_id, record["version"], *record["fix_versions"])
            if not all(ADVISORY_VALUE.fullmatch(value) for value in values):
                raise ValueError("Unexpected package or advisory metadata from pip-audit.")
            key = github_ids.get((name, advisory_id), advisory_id)
            packages.setdefault(name, {}).setdefault(key, []).append((python, record))

    installation = "the published NowEDA package"
    if audited_noweda_version and ADVISORY_VALUE.fullmatch(audited_noweda_version):
        installation = f"`noweda=={audited_noweda_version}` from PyPI"

    for name, records in sorted(packages.items()):
        entries = tuple(
            DependencyAdvisory(
                key,
                min(record["id"] for _, record in observations),
                tuple(sorted(
                    {(python, record["version"]) for python, record in observations},
                    key=lambda item: (tuple(map(int, item[0].split("."))), item[1]),
                )),
                tuple(sorted({fix for _, record in observations for fix in record["fix_versions"]})),
                tuple(sorted({record["id"] for _, record in observations})),
            )
            for key, observations in sorted(records.items())
        )
        yield Finding(f"advisory:{name}", f"[Repo health] {name} dependency advisories", installation, entries)


def findings_for_run(
    ci_result, pypi_result, smoke_result, docs_result, advisories, *,
    compatibility_result=None, audited_noweda_version=None, legacy_advisories=(),
):
    findings = []
    if ci_result == "failure":
        findings.append(Finding(
            "source-ci", "[Repo health] Main branch tests or build failed",
            "A job in the main-branch test and build workflow failed.",
        ))
    if compatibility_result == "failure":
        findings.append(Finding(
            "python-compatibility", "[Repo health] Supported Python smoke test failed",
            "A Python compatibility job failed. Check the failed step for setup, installed examples, "
            "pandas compatibility, optional readers or large-file measurements.",
        ))
    if pypi_result == "failure":
        if smoke_result == "success":
            findings.append(Finding(
                "dependency-audit", "[Repo health] Published PyPI check failed after its smoke test",
                "The installed package passed its smoke test. GitHub recorded a failure later in the same job.",
            ))
        else:
            findings.append(Finding(
                "pypi-smoke", "[Repo health] Published PyPI smoke check failed",
                "The published-package check did not complete its smoke test successfully.",
            ))
    if docs_result == "failure":
        findings.append(Finding(
            "published-docs", "[Repo health] Published documentation check failed",
            "The workflow could not verify all published documentation and tutorial assets.",
        ))

    findings.extend(dependency_findings(advisories, legacy_advisories, audited_noweda_version))
    return findings


def evidence_pages(endpoint):
    try:
        return json.loads(subprocess.check_output(
            ["gh", "api", "--paginate", "--slurp", endpoint],
            text=True, stderr=subprocess.DEVNULL, timeout=15,
        ))
    except (OSError, subprocess.SubprocessError, ValueError):
        print("GitHub Actions evidence is unavailable. The issue will still link to the run.")
        return []


def verified_diagnostics(repository, group, job, failed_steps):
    # Use only recognized annotations. Logs and free-form messages may contain sensitive values.
    setup_failed = any(name.startswith("Run actions/setup-python@") for name in failed_steps)
    docs_failed = group == "published-docs" and "Check public docs, tutorials, and sample data" in failed_steps
    if not (setup_failed or docs_failed):
        return []
    check_run = re.search(r"/check-runs/([1-9]\d*)$", job.get("check_run_url") or "")
    if check_run is None:
        return []

    pages = evidence_pages(f"repos/{repository}/check-runs/{check_run[1]}/annotations?per_page=100")
    diagnostics = []
    for page in pages:
        for annotation in page:
            if annotation.get("annotation_level") != "failure":
                continue
            first_line = (annotation.get("message") or "").partition("\n")[0]
            setup_error = PYTHON_SETUP_ERROR.fullmatch(first_line) if setup_failed else None
            docs_error = PUBLIC_DOCS_ERROR.fullmatch(first_line) if docs_failed else None
            if setup_error:
                version, architecture, platform = setup_error.groups()
                diagnostics.append(f"GitHub could not find Python `{version}` for `{platform}` (`{architecture}`).")
            elif docs_error:
                diagnostics.append(f"The public URL check failed for <{docs_error[1]}>.")
    return list(dict.fromkeys(diagnostics))


def inline_label(value):
    return "`" + " ".join(value.split()).replace("`", "'")[:160] + "`"


def run_failure_details(repository, run_id, attempt, run_url):
    """Group verified job and step failures for the attempt that reported them."""
    pages = evidence_pages(f"repos/{repository}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    groups = {}
    for page in pages:
        for job in page["jobs"]:
            group = next((key for key, name in CHECK_JOBS.items() if name.fullmatch(job["name"])), None)
            if group is None:
                continue
            # A queued macOS runner can time out before even the first step.
            cancelled_mac = group == "macos-smoke" and job["conclusion"] == "cancelled"
            if job["conclusion"] not in FAILURE_CONCLUSIONS and not cancelled_mac:
                continue
            job_url = f"{run_url}/job/{int(job['id'])}"
            result = job["conclusion"].replace("_", " ")
            steps = [
                step["name"] for step in (job.get("steps") or [])
                if step.get("conclusion") in FAILURE_CONCLUSIONS
            ]
            lines = [f"- [{inline_label(job['name'])}]({job_url}) ({result})"]
            if job.get("labels"):
                lines.append("  - Runner labels " + ", ".join(map(inline_label, job["labels"])))
            if steps:
                lines.append("  - Failed steps " + ", ".join(map(inline_label, steps)))
            lines.extend(f"  - {detail}" for detail in verified_diagnostics(repository, group, job, steps))
            groups.setdefault(group, []).append("\n".join(lines))
    return groups


def add_run_evidence(findings, repository, run_id, attempt, run_url):
    groups = ["pypi-smoke" if finding.key == "dependency-audit" else finding.key for finding in findings]
    if not any(group in CHECK_JOBS for group in groups):
        return findings

    failure_details = run_failure_details(repository, run_id, attempt, run_url)
    output = []
    for finding, group in zip(findings, groups):
        if group == "source-ci" and "macos-smoke" in failure_details:
            # Do not bury a new macOS failure under an existing Linux issue.
            details = "\n".join(failure_details["macos-smoke"])
            output.append(Finding(
                "macos-smoke", "[Repo health] macOS wheel and notebook check failed",
                "The macOS check on main did not complete successfully. "
                "Review the runner and failed steps before diagnosing a package problem."
                f"\n\n### Failed jobs\n\n{details}",
            ))
            if group not in failure_details:
                continue
        if group in failure_details:
            details = "\n".join(failure_details[group])
            finding = replace(finding, details=f"{finding.details}\n\n### Failed jobs\n\n{details}")
        output.append(finding)
    return output


def new_observation_keys(advisory, observation, seen):
    keys = {f"{key}:{observation}" for key in (advisory.key, advisory.identifier, *advisory.aliases)}
    return [] if seen & keys else sorted(keys)


def new_advisory_details(advisories, history):
    seen = set(re.findall(r"<!-- noweda-health:seen:([A-Za-z0-9.!+_:-]+) -->", history))
    rows, markers = [], []
    for advisory in advisories:
        resolutions, fixes = [], []
        for python, version in advisory.resolutions:
            keys = new_observation_keys(advisory, f"python:{python}:{version}", seen)
            if keys:
                resolutions.append(f"Python {python} with `{version}`")
                markers.extend(keys)
        for version in advisory.fixed_versions:
            keys = new_observation_keys(advisory, f"fix:{version}", seen)
            if keys:
                fixes.append(f"`{version}`")
                markers.extend(keys)
        if resolutions or fixes:
            affected = "<br>".join(resolutions) if resolutions else "Previously reported"
            fixed = ", ".join(fixes) if fixes else ("Previously reported" if advisory.fixed_versions else "None listed")
            rows.append(f"| {advisory.link} | {affected} | {fixed} |")
    if not rows:
        return ""
    return "\n".join((
        "| Advisory | Newly observed installations | Newly listed fixed versions |",
        "| --- | --- | --- |",
        *rows,
        "",
        *(f"<!-- noweda-health:seen:{marker} -->" for marker in markers),
    ))


def issue_api_items(endpoint):
    pages = json.loads(subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", endpoint], text=True,
    ))
    return [item for page in pages for item in page]


def passed_checks(env, *, audits_complete):
    """Require positive evidence for each check, including both dependency scans."""
    passed = {
        key for key, variable in (
            ("source-ci", "CI_RESULT"), ("macos-smoke", "MACOS_RESULT"),
            ("python-compatibility", "COMPATIBILITY_RESULT"), ("published-docs", "DOCS_RESULT"),
        ) if env.get(variable) == "success"
    }
    # A later audit step can fail after a successful PyPI smoke test.
    if env.get("PYPI_RESULT") in ("success", "failure") and env.get("SMOKE_RESULT") == "success":
        passed.add("pypi-smoke")
        if env["PYPI_RESULT"] == "success" and audits_complete:
            passed.add("dependency-audit")
    return passed


def audit_output(raw):
    """An absent output is different from an audit that explicitly returned []."""
    if not raw:
        return None
    records = json.loads(raw)
    if not isinstance(records, list):
        raise ValueError("Expected a list of dependency advisories.")
    return records


def close_recovered_issues(repository, issues, passed, active, run_url, commit):
    for issue in issues:
        if issue.get("state") != "open" or "pull_request" in issue:
            continue
        key = health_issue_key(issue)
        if not key or key in active:
            continue
        if key in passed:
            message = RECOVERY_MESSAGES[key]
        elif "dependency-audit" in passed and re.fullmatch(r"advisory:[a-z0-9][a-z0-9-]*", key):
            package = key.split(":")[1]
            message = f"Neither the Python 3.8 nor the Python 3.11 audit reported advisories for `{package}`."
        else:
            continue
        comment = f"{message} [View the passing check]({run_url}) on `{commit}`."
        subprocess.run(
            ["gh", "issue", "close", str(issue["number"]), "--repo", repository,
             "--reason", "completed", "--comment", comment],
            check=True,
        )


def matching_issue(issues, finding):
    # Older checks could have several closed reports. Reuse one thread even
    # when its title was edited or a maintainer closed it manually.
    tracked = max(
        (issue for issue in issues if health_issue_key(issue) == finding.key),
        key=lambda issue: (issue.get("state") == "open", issue["number"]),
        default=None,
    )
    if tracked or finding.advisories:
        return tracked
    # Preserve deduplication for legacy open reports. A title alone never
    # authorizes a comment or a state change.
    return next((
        issue for issue in issues if issue.get("state") != "closed"
        and (issue["title"] == finding.title or finding.marker in (issue.get("body") or ""))
    ), None)


def advisory_update(repository, issue, finding):
    history = [issue.get("body") or ""]
    comments = issue_api_items(f"repos/{repository}/issues/{issue['number']}/comments?per_page=100")
    history.extend(
        comment.get("body") or "" for comment in comments
        if (comment.get("user") or {}).get("login") == "github-actions[bot]"
    )
    details = new_advisory_details(finding.advisories, "\n".join(history))
    if not details and issue.get("state") != "closed":
        return ""
    if not details:
        details = "The audit found a previously reported advisory for this dependency again."
    return f"### Audit update\n\nAudited {finding.details}.\n\n{details}"


def update_issue(repository, issue, finding, evidence, path):
    if finding.advisories:
        details = advisory_update(repository, issue, finding)
        if not details:
            return
    elif issue.get("state") == "closed":
        details = f"### Check failed again\n\n{finding.details}"
    else:
        return
    update = f"{details}\n\n{evidence}\n"
    if issue.get("state") == "closed":
        subprocess.run(
            ["gh", "issue", "reopen", str(issue["number"]), "--repo", repository, "--comment", update],
            check=True,
        )
        return
    path.write_text(update, encoding="utf-8")
    subprocess.run(
        ["gh", "issue", "comment", str(issue["number"]), "--repo", repository, "--body-file", str(path)],
        check=True,
    )


def report_issues(findings, repository, run_url, commit, *, passed=()):
    if not findings and not passed:
        print("No repository health issues to update.")
        return

    # Only a current finding can reopen a closed report.
    active = {finding.key: finding for finding in findings}
    state = "all" if active else "open"
    issues = [
        issue for issue in issue_api_items(f"repos/{repository}/issues?state={state}&per_page=100")
        if "pull_request" not in issue
    ]
    evidence = f"Detected on commit `{commit}`. [View the workflow run]({run_url})."
    with TemporaryDirectory() as directory:
        path = Path(directory) / "issue.md"
        for finding in active.values():
            existing = matching_issue(issues, finding)
            if existing is not None:
                update_issue(repository, existing, finding, evidence, path)
                print(f"Already tracked: {finding.title}")
                continue
            details = finding.details
            if finding.advisories:
                details = (
                    f"Audited {finding.details}. This issue tracks public advisories for one dependency. "
                    "Check that fixed versions support the affected Python releases.\n\n"
                    f"{new_advisory_details(finding.advisories, '')}"
                )
            body = (
                f"{finding.marker}\n\n{details}\n\n{evidence}\n\n"
                "The bot closes this issue when the check passes and reopens it if the problem returns.\n"
            )
            path.write_text(body, encoding="utf-8")
            subprocess.run(
                ["gh", "issue", "create", "--repo", repository,
                 "--title", finding.title, "--body-file", str(path)],
                check=True,
            )
    close_recovered_issues(repository, issues, passed, active, run_url, commit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit", help="Extract public advisories from pip-audit JSON")
    audit.add_argument("report", type=Path)
    audit.add_argument("status", type=int)
    commands.add_parser("report", help="Open, update or close issues for a GitHub Actions run")
    args = parser.parse_args()
    if args.command == "audit":
        report = json.loads(args.report.read_text(encoding="utf-8"))
        print(json.dumps(read_advisories(report, args.status), separators=(",", ":")))
        return

    env = os.environ
    repository = env["GITHUB_REPOSITORY"]
    run_id, attempt = env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"]
    run_url = f"{env['GITHUB_SERVER_URL']}/{repository}/actions/runs/{run_id}"
    if attempt != "1":
        # Replaying an old run must not undo the results of a more recent check.
        latest = subprocess.check_output([
            "gh", "api", f"repos/{repository}/actions/workflows/repository-health.yml/runs?branch=main&per_page=1",
            "--jq", ".workflow_runs[0].id",
        ], text=True).strip()
        if latest != run_id:
            print("A more recent repository health run exists. Leaving issues unchanged.")
            return
    advisories = audit_output(env.get("ADVISORIES"))
    legacy = audit_output(env.get("LEGACY_ADVISORIES"))
    findings = findings_for_run(
        env.get("CI_RESULT"), env.get("PYPI_RESULT"), env.get("SMOKE_RESULT"), env.get("DOCS_RESULT"),
        advisories or [], legacy_advisories=legacy or [],
        compatibility_result=env.get("COMPATIBILITY_RESULT"),
        audited_noweda_version=env.get("AUDITED_NOWEDA_VERSION"),
    )
    findings = add_run_evidence(findings, repository, run_id, attempt, run_url)
    passed = passed_checks(env, audits_complete=advisories is not None and legacy is not None)
    report_issues(findings, repository, f"{run_url}/attempts/{attempt}", env["GITHUB_SHA"], passed=passed)


if __name__ == "__main__":
    main()
