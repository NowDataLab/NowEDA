"""Turn scheduled health checks and public dependency advisories into issues."""

import argparse
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


BOOTSTRAP_PACKAGES = {"pip", "setuptools", "wheel"}
GITHUB_ADVISORY = re.compile(r"GHSA(?:-[a-z0-9]{4}){3}")
FAILURE_CONCLUSIONS = {"failure", "timed_out"}
CHECK_JOBS = {
    "source-ci": re.compile(r"Test and build main / .+"),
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


def findings_for_run(
    ci_result, pypi_result, smoke_result, docs_result, advisories, *,
    compatibility_result=None, audited_noweda_version=None,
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
            "A Python compatibility job failed. Its steps cover Python setup, package installation, and the installed examples.",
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
            "The audit feed lists " + ", ".join(f"`{fix}`" for fix in fixes) + " as fixed versions."
            if fixes else "The audit feed listed no fixed version."
        )
        package_install = "the published NowEDA package"
        if audited_noweda_version and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*", audited_noweda_version):
            package_install = f"`noweda=={audited_noweda_version}` from PyPI"
        findings.append(Finding(
            f"advisory:{name}:{advisory_id}", f"[Repo health] {name} dependency advisory {advisory_id}",
            f"A clean install of {package_install} selected `{name}=={version}`. "
            f"pip-audit reported [{advisory_id}]({advisory_url}).\n\n"
            f"{guidance} Check which supported environments resolve to this version before updating dependencies.",
        ))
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
            if job["conclusion"] not in FAILURE_CONCLUSIONS:
                continue
            group = next((key for key, name in CHECK_JOBS.items() if name.fullmatch(job["name"])), None)
            if group is None:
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
        if group in failure_details:
            details = "\n".join(failure_details[group])
            finding = replace(finding, details=f"{finding.details}\n\n### Failed jobs\n\n{details}")
        output.append(finding)
    return output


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
    run_id, attempt = env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"]
    run_url = f"{env['GITHUB_SERVER_URL']}/{repository}/actions/runs/{run_id}"
    findings = findings_for_run(
        env.get("CI_RESULT"), env.get("PYPI_RESULT"), env.get("SMOKE_RESULT"), env.get("DOCS_RESULT"),
        json.loads(env.get("ADVISORIES") or "[]"),
        compatibility_result=env.get("COMPATIBILITY_RESULT"),
        audited_noweda_version=env.get("AUDITED_NOWEDA_VERSION"),
    )
    findings = add_run_evidence(findings, repository, run_id, attempt, run_url)
    open_new_issues(findings, repository, f"{run_url}/attempts/{attempt}", env["GITHUB_SHA"])


if __name__ == "__main__":
    main()
