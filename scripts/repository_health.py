"""Turn scheduled health checks and public dependency advisories into issues."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


BOOTSTRAP_PACKAGES = {"pip", "setuptools", "wheel"}
GITHUB_ADVISORY = re.compile(r"GHSA(?:-[a-z0-9]{4}){3}")


@dataclass(frozen=True)
class Finding:
    key: str
    title: str
    details: str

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


def findings_for_run(ci_result, pypi_result, smoke_result, docs_result, advisories, *, compatibility_result=None):
    findings = []
    if ci_result == "failure":
        findings.append(Finding(
            "source-ci", "[Repo health] Main branch tests or build failed",
            "The scheduled source tests or package build failed. Check the failed job and reproduce its command locally.",
        ))
    if compatibility_result == "failure":
        findings.append(Finding(
            "python-compatibility", "[Repo health] Supported Python smoke test failed",
            "The installed quick starts or tutorial failed on Python 3.9, 3.10, or 3.12. "
            "See the failed compatibility job for the Python version and error.",
        ))
    if pypi_result == "failure":
        if smoke_result == "success":
            findings.append(Finding(
                "dependency-audit", "[Repo health] Published package dependency audit did not finish",
                "The installed package passed its smoke test. Check the audit step for a scanner or advisory service error.",
            ))
        else:
            findings.append(Finding(
                "pypi-smoke", "[Repo health] Published PyPI package failed its smoke test",
                "A clean PyPI install or the CSV-to-HTML-and-JSON workflow failed. See the install and smoke-test step.",
            ))
    if docs_result == "failure":
        findings.append(Finding(
            "published-docs", "[Repo health] Published documentation is unreachable",
            "A public docs page, chart, or tutorial dataset could not be loaded. The failed step lists the URL.",
        ))

    for advisory in advisories:
        name, version, advisory_id = (advisory[key] for key in ("package", "version", "id"))
        fixes = advisory["fix_versions"]
        if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*", value)
                   for value in (name, version, advisory_id, *fixes)):
            raise ValueError("Unexpected package or advisory metadata from pip-audit.")
        github_id = advisory["github_id"] or advisory_id
        advisory_url = (
            f"https://github.com/advisories/{github_id}"
            if GITHUB_ADVISORY.fullmatch(github_id)
            else f"https://osv.dev/vulnerability/{advisory_id}"
        )
        guidance = (
            "Public fix versions: " + ", ".join(f"`{fix}`" for fix in fixes) + "."
            if fixes else "The audit feed listed no fixed version."
        )
        findings.append(Finding(
            f"advisory:{name}:{advisory_id}", f"[Repo health] {name} dependency advisory {advisory_id}",
            f"A clean install of the published NowEDA package selected `{name}=={version}`. "
            f"pip-audit reported [{advisory_id}]({advisory_url}). "
            f"{guidance} Check which supported environments resolve to this version before updating dependencies.",
        ))
    return findings


def open_new_issues(findings, repository, run_url, commit):
    if not findings:
        print("No repository health issues to open.")
        return

    pages = json.loads(subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", f"repos/{repository}/issues?state=open&per_page=100"],
        text=True,
    ))
    open_issues = [issue for page in pages for issue in page if "pull_request" not in issue]
    with TemporaryDirectory() as directory:
        path = Path(directory) / "issue.md"
        for finding in findings:
            if any(issue["title"] == finding.title or finding.marker in (issue.get("body") or "")
                   for issue in open_issues):
                print(f"Already tracked: {finding.title}")
                continue
            body = (
                f"{finding.marker}\n\n{finding.details}\n\n"
                f"Detected on commit `{commit}`. [View the workflow run]({run_url}).\n\n"
                "Close this issue after a later check confirms the fix.\n"
            )
            path.write_text(body, encoding="utf-8")
            subprocess.run(
                ["gh", "issue", "create", "--repo", repository,
                 "--title", finding.title, "--body-file", str(path)],
                check=True,
            )
            open_issues.append({"title": finding.title, "body": body})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit", help="Extract public advisories from pip-audit JSON")
    audit.add_argument("report", type=Path)
    audit.add_argument("status", type=int)
    commands.add_parser("report", help="Open issues for new findings in a GitHub Actions run")
    args = parser.parse_args()
    if args.command == "audit":
        report = json.loads(args.report.read_text(encoding="utf-8"))
        print(json.dumps(read_advisories(report, args.status), separators=(",", ":")))
        return

    env = os.environ
    repository = env["GITHUB_REPOSITORY"]
    run_url = (
        f"{env['GITHUB_SERVER_URL']}/{repository}/actions/runs/{env['GITHUB_RUN_ID']}"
        f"/attempts/{env['GITHUB_RUN_ATTEMPT']}"
    )
    findings = findings_for_run(
        env.get("CI_RESULT"), env.get("PYPI_RESULT"), env.get("SMOKE_RESULT"), env.get("DOCS_RESULT"),
        json.loads(env.get("ADVISORIES") or "[]"),
        compatibility_result=env.get("COMPATIBILITY_RESULT"),
    )
    open_new_issues(findings, repository, run_url, env["GITHUB_SHA"])


if __name__ == "__main__":
    main()
