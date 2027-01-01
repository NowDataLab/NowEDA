import json
from pathlib import Path
from subprocess import CalledProcessError
import sys

import pytest

from scripts import repository_health as health


def audit_report(*packages):
    return {"dependencies": [{"name": "noweda", "version": "0.3.2", "vulns": []}, *packages]}


def test_no_findings_or_confirmed_successes_need_no_api_calls(monkeypatch):
    def unexpected_api_call(*args, **kwargs):
        pytest.fail("No results to reconcile")

    monkeypatch.setattr(health.subprocess, "check_output", unexpected_api_call)
    advisories = health.read_advisories(audit_report(), 0)
    findings = health.findings_for_run("skipped", "skipped", "skipped", "cancelled", advisories)
    assert findings == []
    assert health.add_run_evidence(findings, "NowDataLab/NowEDA", "42", "1", "https://example.org/run") == []
    health.report_issues(findings, "NowDataLab/NowEDA", "https://example.org/run", "abc123")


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
    assert finding.key == "advisory:example-lib"
    assert finding.details == "`noweda==0.3.5` from PyPI"
    details = health.new_advisory_details(finding.advisories, "")
    assert "https://osv.dev/vulnerability/PYSEC-2026-1" in details
    assert "`1.2.4`" in details


def test_report_links_to_github_advisory_when_an_alias_is_available():
    report = audit_report({
        "name": "example",
        "version": "1.0.0",
        "vulns": [{"id": "CVE-2026-1000", "aliases": ["GHSA-abcd-1234-efgh"], "fix_versions": []}],
    })
    advisories = health.read_advisories(report, 1)
    finding, = health.findings_for_run("skipped", "success", "success", "success", advisories)
    assert finding.key == "advisory:example"
    details = health.new_advisory_details(finding.advisories, "")
    assert "https://github.com/advisories/GHSA-abcd-1234-efgh" in details
    assert "None listed" in details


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
    health.report_issues([old_title, renamed, new, new], "NowDataLab/NowEDA", "https://example.org/run", "abc123")

    (title, body), = posted
    assert title == new.title
    assert new.marker in body
    assert "`abc123`" in body and "https://example.org/run" in body


@pytest.mark.parametrize("also_failed", [False, True])
@pytest.mark.parametrize("conclusion", ["failure", "timed_out", "cancelled"])
def test_macos_issue_is_separate_from_other_ci_failures(monkeypatch, also_failed, conclusion):
    jobs = [
        {"id": 10, "name": "Test and build main / macOS wheel and notebook smoke test",
         "conclusion": conclusion, "labels": ["macos-26"]},
        {"id": 11, "name": "Test and build main / Verify platform checks", "conclusion": "failure"},
        {"id": 12, "name": "Test and build main / build",
         "conclusion": "failure" if also_failed else "success"},
    ]
    monkeypatch.setattr(health, "evidence_pages", lambda endpoint: [{"jobs": jobs}])
    findings = health.findings_for_run("failure", "success", "success", "success", [])
    results = health.add_run_evidence(findings, "NowDataLab/NowEDA", "1", "1", "https://example.org/run")
    assert [item.key for item in results] == (["macos-smoke", "source-ci"] if also_failed else ["macos-smoke"])
    assert "/job/10" in results[0].details and "macos-26" in results[0].details
    assert all("/job/11" not in item.details for item in results)
    if also_failed:
        assert "/job/12" in results[1].details and "/job/10" not in results[1].details


def test_legacy_and_default_advisories_share_one_issue_per_dependency():
    record = {"package": "example", "id": "CVE-2026-42", "github_id": None,
              "version": "3.1", "fix_versions": ["3.2"]}
    legacy = dict(record, version="1.0")
    findings = health.findings_for_run(
        "success", "success", "success", "success", [record],
        legacy_advisories=[legacy, legacy, dict(legacy, id="CVE-2026-43"), dict(legacy, package="other")],
    )
    assert [finding.key for finding in findings] == ["advisory:example", "advisory:other"]
    shared, oldest = findings[0].advisories
    assert shared.identifier == "CVE-2026-42"
    assert shared.resolutions == (("3.8", "1.0"), ("3.11", "3.1"))
    assert oldest.identifier == "CVE-2026-43"
    assert oldest.resolutions == (("3.8", "1.0"),)


def test_advisory_link_alias_enrichment_does_not_report_old_details_again():
    record = {"package": "example", "id": "CVE-2026-42", "github_id": None,
              "version": "1.0", "fix_versions": ["1.1"]}
    before, = health.dependency_findings([record], [], None)
    after, = health.dependency_findings([dict(record, github_id="GHSA-abcd-1234-efgh")], [], None)
    assert health.new_advisory_details(after.advisories, health.new_advisory_details(before.advisories, "")) == ""
    assert health.new_advisory_details(before.advisories, health.new_advisory_details(after.advisories, "")) == ""


@pytest.mark.parametrize("state,action", [("open", "comment"), ("closed", "reopen")])
def test_reporter_appends_new_details_and_opens_an_issue_for_a_new_dependency(monkeypatch, state, action):
    repo = "NowDataLab/NowEDA"
    already_known = health.DependencyAdvisory("CVE-2026-1", "CVE-2026-1", (("3.8", "1.0"),), ("1.1",))
    updated = health.DependencyAdvisory(
        "CVE-2026-1", "CVE-2026-1", (("3.8", "1.0"), ("3.11", "2.0")), ("1.1", "2.1"),
    )
    new = health.DependencyAdvisory("CVE-2026-2", "CVE-2026-2", (("3.8", "1.0"),), ())
    tracked = health.Finding("advisory:example", "Example advisory", "NowEDA 0.3.8", (updated, new))
    another = health.Finding("advisory:another", "Another advisory", "NowEDA 0.3.8", (new,))
    original = (
        f"{tracked.marker}\n\n{health.new_advisory_details((already_known,), '')}"
        "\n\nA maintainer's investigation notes.\n"
    )
    old = {"title": tracked.title, "number": 65, "state": state, "body": original,
           "user": {"login": "github-actions[bot]"}}
    comments = [{"body": health.new_advisory_details((new,), ""), "user": {"login": "another-user"}}]
    changes = []

    def list_issues(command, text):
        if command[-1] == f"repos/{repo}/issues/65/comments?per_page=100":
            return json.dumps([comments[:1], comments[1:]])
        assert command[-1] == f"repos/{repo}/issues?state=all&per_page=100" and text
        return json.dumps([[old]])

    def change_issue(command, check):
        assert check
        body = command[-1] if command[2] == "reopen" else Path(command[-1]).read_text()
        changes.append((command, body))
        if command[2] in ("comment", "reopen"):
            old["state"] = "open"
            comments.append({"body": body, "user": {"login": "github-actions[bot]"}})

    monkeypatch.setattr(health.subprocess, "check_output", list_issues)
    monkeypatch.setattr(health.subprocess, "run", change_issue)
    health.report_issues([tracked, another], repo, "https://example.org/run", "abc123")
    health.report_issues([tracked], repo, "https://example.org/later-run", "def456")

    (comment, append), (create, new_body) = changes
    assert comment[1:4] == ["issue", action, "65"]
    assert old["state"] == "open"
    assert old["body"] == original
    assert "Python 3.11 with `2.0`" in append and "`2.1`" in append
    assert "Python 3.8 with `1.0`" in append and "CVE-2026-2" in append
    assert "`1.1`" not in append and "A maintainer" not in append
    assert create[:3] == ["gh", "issue", "create"]
    assert another.marker in new_body


def test_reporter_stops_if_it_cannot_check_previous_comments(monkeypatch):
    repo = "NowDataLab/NowEDA"
    advisory = health.DependencyAdvisory("CVE-2026-1", "CVE-2026-1", (("3.8", "1.0"),), ())
    finding = health.Finding("advisory:example", "Example advisory", "NowEDA 0.3.8", (advisory,))
    tracked = {"title": finding.title, "number": 65, "body": finding.marker,
               "user": {"login": "github-actions[bot]"}}

    def list_issues(command, **kwargs):
        if "/comments?" in command[-1]:
            raise CalledProcessError(1, command)
        return json.dumps([[tracked]])

    monkeypatch.setattr(health.subprocess, "check_output", list_issues)
    monkeypatch.setattr(health.subprocess, "run", lambda *args, **kwargs: pytest.fail("Unexpected issue update."))
    with pytest.raises(CalledProcessError):
        health.report_issues([finding], repo, "https://example.org/run", "abc123")


def test_legacy_version_cannot_inject_issue_markup():
    record = {"package": "example", "version": "1.0\\n@mention", "id": "example",
              "github_id": None, "fix_versions": []}
    with pytest.raises(ValueError, match="metadata"):
        health.findings_for_run("success", "success", "success", "success", [],
                                legacy_advisories=[record])


BOT = {"login": "github-actions[bot]"}
REPOSITORY = "NowDataLab/NowEDA"


def tracked_issue(number, key, **overrides):
    marker = health.Finding(key, "", "").marker
    return {
        "number": number, "title": "Renamed by a maintainer", "state": "open", "user": BOT,
        "body": f"{marker}\n\nOriginal failure report.", **overrides,
    }


@pytest.fixture
def reporter(monkeypatch):
    """Run the actual report command against an in-memory issue list."""
    issues, writes = [], []
    env = {
        "GITHUB_REPOSITORY": REPOSITORY, "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": "abc123",
        "CI_RESULT": "success", "MACOS_RESULT": "success", "COMPATIBILITY_RESULT": "success",
        "DOCS_RESULT": "success", "PYPI_RESULT": "success", "SMOKE_RESULT": "success",
        "ADVISORIES": "[]", "LEGACY_ADVISORIES": "[]", "AUDITED_NOWEDA_VERSION": "0.3.9",
    }

    def read(command, **kwargs):
        assert command[:2] == ["gh", "api"]
        if "--jq" in command:
            assert "repository-health.yml/runs?branch=main" in command[2]
            return "42\n"
        if "/comments?" in command[-1]:
            return "[[]]"
        assert command[-1].startswith(f"repos/{REPOSITORY}/issues?state=")
        listed = issues if "state=all" in command[-1] else [i for i in issues if i["state"] == "open"]
        return json.dumps([listed[:1], listed[1:]])

    def write(command, check):
        assert check and command[:2] == ["gh", "issue"]
        assert command[command.index("--repo") + 1] == REPOSITORY
        writes.append(command)
        if command[2] == "close":
            issue = next(row for row in issues if row["number"] == int(command[3]))
            assert issue["state"] == "open"
            issue["state"] = "closed"
        elif command[2] == "reopen":
            issue = next(row for row in issues if row["number"] == int(command[3]))
            assert issue["state"] == "closed"
            issue["state"] = "open"

    monkeypatch.setattr(health.os, "environ", env)
    monkeypatch.setattr(sys, "argv", ["repository_health.py", "report"])
    monkeypatch.setattr(health.subprocess, "check_output", read)
    monkeypatch.setattr(health.subprocess, "run", write)
    monkeypatch.setattr(health, "evidence_pages", lambda endpoint: [])
    return env, issues, writes


def test_success_closes_only_open_bot_reports_and_leaves_evidence_once(reporter):
    env, issues, writes = reporter
    issues.extend([
        tracked_issue(269, "source-ci"),
        tracked_issue(195, "python-compatibility"),
        tracked_issue(122, "advisory:fonttools"),
        tracked_issue(1, "source-ci", state="closed"),
        tracked_issue(2, "source-ci", user={"login": "contributor"}),
        tracked_issue(3, "source-ci", pull_request={}),
        tracked_issue(4, "source-ci", title="[Repo health] Main branch tests or build failed", body=None),
        tracked_issue(5, "unrelated"),
        tracked_issue(6, "advisory:example:CVE-2026-1"),
        tracked_issue(7, "source-ci", body="Quoted marker <!-- noweda-health:source-ci -->"),
    ])
    health.main()
    env["GITHUB_RUN_ID"] = "43"
    health.main()
    assert [command[2:4] for command in writes] == [
        ["close", "269"], ["close", "195"], ["close", "122"],
    ]
    for command in writes:
        assert command[command.index("--reason") + 1] == "completed"
        comment = command[command.index("--comment") + 1]
        assert "abc123" in comment and "/actions/runs/42/attempts/1" in comment
    assert "fonttools" in writes[-1][-1]


def test_partial_success_only_closes_the_checks_that_passed(reporter):
    env, issues, writes = reporter
    env.update(CI_RESULT="failure", COMPATIBILITY_RESULT="skipped", PYPI_RESULT="failure")
    for number, key in enumerate(("source-ci", "macos-smoke", "python-compatibility", "pypi-smoke",
                                  "dependency-audit", "published-docs", "advisory:example"), start=1):
        issues.append(tracked_issue(number, key))
    health.main()
    assert [command[2:4] for command in writes] == [
        ["close", "2"], ["close", "4"], ["close", "6"],
    ]


@pytest.mark.parametrize("result", ["cancelled", "skipped", "", None])
def test_inconclusive_results_never_resolve_issues(reporter, result):
    env, issues, writes = reporter
    for key in list(env):
        if key.endswith("_RESULT"):
            if result is None:
                del env[key]
            else:
                env[key] = result
    issues.extend(tracked_issue(i, key) for i, key in enumerate(health.RECOVERY_MESSAGES, 1))
    issues.append(tracked_issue(20, "advisory:example"))
    health.main()
    assert writes == []


@pytest.mark.parametrize("output", ["ADVISORIES", "LEGACY_ADVISORIES"])
def test_missing_scan_cannot_clear_an_advisory_or_audit_failure(reporter, output):
    env, issues, writes = reporter
    env[output] = ""
    issues.extend([tracked_issue(1, "dependency-audit"), tracked_issue(2, "advisory:example")])
    health.main()
    assert writes == []
    env[output] = "{}"
    with pytest.raises(ValueError, match="list"):
        health.main()
    assert writes == []


@pytest.mark.parametrize("output", ["ADVISORIES", "LEGACY_ADVISORIES"])
def test_complete_audits_close_only_clean_dependencies(reporter, output):
    env, issues, writes = reporter
    env[output] = json.dumps([{
        "package": "example", "id": "CVE-2026-1", "github_id": None,
        "version": "1.0", "fix_versions": [],
    }])
    issues.extend([tracked_issue(1, "dependency-audit"), tracked_issue(2, "advisory:example"),
                   tracked_issue(3, "advisory:another")])
    health.main()
    assert [command[2:4] for command in writes] == [
        ["comment", "2"], ["close", "1"], ["close", "3"],
    ]


@pytest.mark.parametrize("closer", [BOT, {"login": "maintainer"}, None])
def test_recurring_advisory_reopens_even_without_new_details(reporter, closer):
    env, issues, writes = reporter
    records = [{
        "package": "example", "id": "CVE-2026-1", "github_id": None,
        "version": "1.0", "fix_versions": [],
    }]
    env["LEGACY_ADVISORIES"] = json.dumps(records)
    finding, = health.dependency_findings([], records, None)
    issue = tracked_issue(8, finding.key, state="closed", closed_by=closer)
    issue["body"] += health.new_advisory_details(finding.advisories, "")
    issues.append(issue)
    health.main()
    env["GITHUB_RUN_ID"] = "43"
    health.main()
    assert [command[2:4] for command in writes] == [["reopen", "8"]]
    assert "previously reported" in writes[0][-1]
    assert "/actions/runs/42/attempts/1" in writes[0][-1]
    assert "CVE-2026-1" not in writes[0][-1]


def test_failure_reopens_only_newest_matching_bot_issue_and_closes_on_recovery(reporter):
    env, issues, writes = reporter
    issues.extend([
        tracked_issue(13, "source-ci", state="closed"),
        tracked_issue(269, "source-ci", state="closed", closed_by={"login": "maintainer"}),
        tracked_issue(18, "source-ci", state="closed"),
        tracked_issue(270, "python-compatibility", state="closed"),
        tracked_issue(271, "source-ci", state="closed", user={"login": "contributor"}),
        tracked_issue(272, "source-ci", state="closed", pull_request={}),
        tracked_issue(273, "source-ci", state="closed", body=None,
                      title="[Repo health] Main branch tests or build failed"),
    ])
    env["CI_RESULT"] = "failure"
    health.main()
    env["GITHUB_RUN_ID"] = "43"
    health.main()
    assert [cmd[2:4] for cmd in writes] == [["reopen", "269"]]
    assert "main-branch" in writes[0][-1] and "abc123" in writes[0][-1]
    assert "/actions/runs/42/attempts/1" in writes[0][-1]
    env.update(CI_RESULT="success", GITHUB_RUN_ID="44")
    health.main()
    assert [cmd[2:4] for cmd in writes] == [["reopen", "269"], ["close", "269"]]


def test_open_report_has_priority_over_newer_closed_duplicates(reporter):
    env, issues, writes = reporter
    env["DOCS_RESULT"] = "failure"
    issues.extend([tracked_issue(12, "published-docs", state="closed"), tracked_issue(9, "published-docs")])
    health.main()
    assert writes == []


def test_closed_title_matches_and_copied_markers_do_not_authorize_reopening(reporter):
    env, issues, writes = reporter
    env["CI_RESULT"] = "failure"
    issues.extend([
        tracked_issue(1, "source-ci", state="closed", user={"login": "contributor"}),
        tracked_issue(2, "source-ci", state="closed", body=None,
                      title="[Repo health] Main branch tests or build failed"),
        tracked_issue(3, "source-ci", state="closed", pull_request={}),
    ])
    health.main()
    assert [cmd[2] for cmd in writes] == ["create"]


def test_only_the_latest_workflow_can_resolve_issues_on_a_retry(reporter):
    env, issues, writes = reporter
    env.update(GITHUB_RUN_ID="41", GITHUB_RUN_ATTEMPT="2")
    issues.append(tracked_issue(1, "source-ci"))
    health.main()
    assert writes == []
    env["GITHUB_RUN_ID"] = "42"
    health.main()
    assert writes[0][2:4] == ["close", "1"]
    assert "/actions/runs/42/attempts/2" in writes[0][-1]


def test_health_workflow_reports_successes_on_main_and_forwards_macos_result():
    workflows = Path(__file__).resolve().parents[1] / ".github/workflows"
    daily = (workflows / "repository-health.yml").read_text(encoding="utf-8")
    report = daily.split("\n  report:\n", 1)[1]
    condition = report.split("if: >-", 1)[1].split("needs:", 1)[0].strip()
    assert condition == "${{ !cancelled() && github.repository == 'NowDataLab/NowEDA' && github.ref == 'refs/heads/main' }}"
    assert "needs: [ci, compatibility, pypi, docs]" in report
    assert "MACOS_RESULT: ${{ needs.ci.outputs.macos_result }}" in report
    shared = (workflows / "ci.yml").read_text(encoding="utf-8")
    assert "value: ${{ jobs.pr-check.outputs.macos_result }}" in shared
    assert "macos_result: ${{ needs.macos-smoke.result }}" in shared
