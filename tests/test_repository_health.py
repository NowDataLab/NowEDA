import json
from pathlib import Path
from subprocess import CalledProcessError

import pytest

from scripts import repository_health as health


def audit_report(*packages):
    return {"dependencies": [{"name": "noweda", "version": "0.3.2", "vulns": []}, *packages]}


def test_healthy_and_skipped_checks_open_nothing(monkeypatch):
    def unexpected_api_call(*args, **kwargs):
        pytest.fail("A healthy run should not call the issue API")

    monkeypatch.setattr(health.subprocess, "check_output", unexpected_api_call)
    advisories = health.read_advisories(audit_report(), 0)
    findings = health.findings_for_run("skipped", "success", "success", "success", advisories)
    assert findings == []
    assert health.add_run_evidence(findings, "NowDataLab/NowEDA", "42", "1", "https://example.org/run") == []
    health.open_new_issues(findings, "NowDataLab/NowEDA", "https://example.org/run", "abc123")


def test_audit_keeps_public_dependency_findings_and_skips_bootstrap_tools():
    vulnerability = {"id": "PYSEC-2026-1", "fix_versions": ["1.2.4"]}
    report = audit_report(
        {"name": "Example_Lib", "version": "1.2.3", "vulns": [vulnerability]},
        {"name": "pip", "version": "24.0", "vulns": [vulnerability]},
    )
    advisories = health.read_advisories(report, 1)
    assert advisories == [{
        "package": "example-lib", "version": "1.2.3", "id": "PYSEC-2026-1", "github_id": None,
        "fix_versions": ["1.2.4"],
    }]
    finding, = health.findings_for_run(
        "success", "success", "success", "success", advisories, audited_noweda_version="0.3.5",
    )
    assert finding.key == "advisory:example-lib:PYSEC-2026-1"
    assert "`noweda==0.3.5` from PyPI" in finding.details
    assert "https://osv.dev/vulnerability/PYSEC-2026-1" in finding.details
    assert "`1.2.4`" in finding.details


def test_report_links_to_github_advisory_when_an_alias_is_available():
    report = audit_report({
        "name": "example",
        "version": "1.0.0",
        "vulns": [{"id": "CVE-2026-1000", "aliases": ["GHSA-abcd-1234-efgh"], "fix_versions": []}],
    })
    advisories = health.read_advisories(report, 1)
    finding, = health.findings_for_run("skipped", "success", "success", "success", advisories)
    assert finding.key == "advisory:example:CVE-2026-1000"
    assert "https://github.com/advisories/GHSA-abcd-1234-efgh" in finding.details
    assert "The audit feed listed no fixed version." in finding.details


@pytest.mark.parametrize(("report", "status"), [
    ({"dependencies": []}, 0),
    (audit_report({"name": "example", "skip_reason": "Unavailable"}), 0),
    (audit_report(), 1),
    (audit_report(), 2),
])
def test_audit_rejects_incomplete_or_failed_scans(report, status):
    with pytest.raises(ValueError):
        health.read_advisories(report, status)


def test_scan_failure_and_package_failure_are_reported_separately():
    findings = health.findings_for_run("failure", "failure", "success", "failure", [])
    assert [item.key for item in findings] == ["source-ci", "dependency-audit", "published-docs"]
    findings = health.findings_for_run("skipped", "failure", "failure", "success", [])
    assert [item.key for item in findings] == ["pypi-smoke"]
    findings = health.findings_for_run("skipped", "failure", "skipped", "success", [])
    assert [item.key for item in findings] == ["pypi-smoke"]


def test_compatibility_failures_have_their_own_issue():
    findings = health.findings_for_run("success", "success", "success", "success", [],
                                      compatibility_result="failure")
    assert [item.key for item in findings] == ["python-compatibility"]


def test_failures_link_to_their_own_jobs_and_include_verified_setup_details(monkeypatch):
    jobs = [
        {
            "id": 81,
            "name": "Python 3.9 compatibility smoke test",
            "conclusion": "failure",
            "labels": ["ubuntu-latest"],
            "check_run_url": "https://api.github.com/repos/NowDataLab/NowEDA/check-runs/81",
            "steps": [
                {"name": "Run actions/setup-python@v5", "conclusion": "failure"},
                {"name": "Run the installed quick starts and tutorial", "conclusion": "skipped"},
            ],
        },
        {
            "id": 82,
            "name": "Test and build main / Browser demo (webkit)",
            "conclusion": "failure",
            "steps": [{"name": "Test the browser demo", "conclusion": "failure"}],
        },
        {"id": 83, "name": "Test and build main / Browser demo (chromium)", "conclusion": "success"},
    ]
    repository = "NowDataLab/NowEDA"
    base = f"repos/{repository}"
    responses = {
        f"{base}/actions/runs/42/attempts/2/jobs?per_page=100": [{"jobs": jobs[:1]}, {"jobs": jobs[1:]}],
        f"{base}/check-runs/81/annotations?per_page=100": [[
            {
                "annotation_level": "failure",
                "message": "The version '3.9' with architecture 'x64' was not found for Ubuntu 26.04.\nExtra text",
            },
            {"annotation_level": "failure", "message": "Unstructured failure text"},
        ]],
    }

    def github_api(command, **kwargs):
        assert command[:4] == ["gh", "api", "--paginate", "--slurp"]
        return json.dumps(responses.pop(command[-1]))

    monkeypatch.setattr(health.subprocess, "check_output", github_api)
    findings = health.findings_for_run("failure", "success", "success", "success", [],
                                      compatibility_result="failure")
    ci, compatibility = health.add_run_evidence(findings, repository, "42", "2", "https://example.org/run")
    assert responses == {}
    assert "[`Test and build main / Browser demo (webkit)`](https://example.org/run/job/82)" in ci.details
    assert "`Test the browser demo`" in ci.details and "chromium" not in ci.details
    assert "Python 3.9" not in ci.details
    assert "https://example.org/run/job/81" in compatibility.details
    assert "`Run actions/setup-python@v5`" in compatibility.details
    assert "`ubuntu-latest`" in compatibility.details
    assert "GitHub could not find Python `3.9` for `Ubuntu 26.04` (`x64`)." in compatibility.details
    assert "Run the installed quick starts and tutorial" not in compatibility.details
    assert "Extra text" not in compatibility.details and "Unstructured failure text" not in compatibility.details


def test_docs_failure_uses_only_supported_public_url_annotations(monkeypatch):
    job = {
        "conclusion": "failure",
        "name": "Check the published docs",
        "id": 51,
        "check_run_url": "https://api.github.com/repos/NowDataLab/NowEDA/check-runs/51",
        "steps": [{"name": "Check public docs, tutorials, and sample data", "conclusion": "failure"}],
    }
    responses = [
        [{"jobs": [job]}],
        [[
            {"annotation_level": "failure", "message": "Could not load https://nowdatalab.github.io/NowEDA/tutorials/"},
            {"annotation_level": "failure", "message": "Could not load https://nowdatalab.github.io/NowEDA/private?token=example"},
            {"annotation_level": "warning", "message": "Could not load https://nowdatalab.github.io/NowEDA/changelog/"},
        ]],
    ]
    monkeypatch.setattr(health.subprocess, "check_output", lambda *args, **kwargs: json.dumps(responses.pop(0)))
    base = health.findings_for_run("success", "success", "success", "failure", [])
    finding, = health.add_run_evidence(base, "NowDataLab/NowEDA", "42", "1", "https://example.org/run")
    assert "The public URL check failed for <https://nowdatalab.github.io/NowEDA/tutorials/>." in finding.details
    assert "token=" not in finding.details and "/changelog/" not in finding.details


def test_api_failure_keeps_the_original_finding(monkeypatch):
    def fail(command, **kwargs):
        raise CalledProcessError(1, command)

    monkeypatch.setattr(health.subprocess, "check_output", fail)
    base = health.findings_for_run("failure", "success", "success", "success", [])
    assert health.add_run_evidence(base, "NowDataLab/NowEDA", "42", "1", "https://example.org/run") == base


def test_reporter_matches_open_issues_by_title_or_marker_and_creates_new_issue_once(monkeypatch):
    old_title = health.Finding("source-ci", "Test failure", "The suite failed.")
    renamed = health.Finding("published-docs", "Missing tutorial", "The tutorial failed to load.")
    new = health.Finding("pypi-smoke", "Published CLI failure", "Export failed.")
    pages = [
        [{"title": old_title.title, "body": None}],
        [{"title": "Edited documentation issue title", "body": renamed.marker},
         {"title": new.title, "pull_request": {}}],
    ]
    posted = []

    def list_issues(command, text):
        assert command[:4] == ["gh", "api", "--paginate", "--slurp"] and text
        return json.dumps(pages)

    def create_issue(command, check):
        assert command[:3] == ["gh", "issue", "create"] and check
        posted.append((command[command.index("--title") + 1], Path(command[-1]).read_text()))

    monkeypatch.setattr(health.subprocess, "check_output", list_issues)
    monkeypatch.setattr(health.subprocess, "run", create_issue)
    health.open_new_issues([old_title, renamed, new, new], "NowDataLab/NowEDA", "https://example.org/run", "abc123")

    (title, body), = posted
    assert title == new.title
    assert new.marker in body
    assert "`abc123`" in body and "https://example.org/run" in body
