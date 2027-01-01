"""Exercise the actual Bash gate without triggering GitHub Actions or publishing."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import textwrap

import pytest


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
pytestmark = pytest.mark.skipif(not shutil.which("bash"), reason="The CI gate runs on Ubuntu.")


def run_gate(tmp_path, event, **overrides):
    workflow = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    gate = workflow.split("        id: gate\n", 1)[1].split("        run: |\n", 1)[1]
    output = tmp_path / "output"
    env = dict(os.environ, GITHUB_OUTPUT=str(output), EVENT=event, PUBLISHED="", RELEASE_VERSION="", SKIP_MACOS="",
               LINT_RESULT="success", TEST_RESULT="success", BUILD_RESULT="success",
               DOCS_AND_LINUX_RESULT="success", BROWSER_RESULT="success", WINDOWS_RESULT="success",
               MACOS_RESULT="success", DEPENDENCY_RESULT="success")
    env.update(overrides)
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", textwrap.dedent(gate)], env=env)
    return result.returncode == 0, output.read_text() if output.exists() else ""


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
@pytest.mark.parametrize("job", ["WINDOWS", "MACOS", "DOCS_AND_LINUX", "TEST", "BUILD", "LINT", "BROWSER"])
def test_release_requires_all_platforms_and_code_checks(tmp_path, job, result):
    assert run_gate(tmp_path, "push", PUBLISHED="false", RELEASE_VERSION="1.0.0", **{job + "_RESULT": result}) == (False, "")


@pytest.mark.parametrize(("event", "overrides", "success", "output"), [
    ("push", {"PUBLISHED": "false", "RELEASE_VERSION": "1.0.0"}, True, "publish=true\n"),
    ("workflow_dispatch", {"PUBLISHED": "false", "RELEASE_VERSION": "1.0.0"}, True, ""),
    ("schedule", {"PUBLISHED": "false", "RELEASE_VERSION": "1.0.0"}, True, ""),
    ("push", {"PUBLISHED": "false"}, True, ""),
    ("workflow_dispatch", {"PUBLISHED": "false"}, True, ""),
    ("push", {}, True, ""),
    ("push", {"PUBLISHED": "true", "MACOS_RESULT": "skipped", "WINDOWS_RESULT": "skipped"}, True, ""),
    ("schedule", {}, True, ""),
    ("schedule", {"MACOS_RESULT": "skipped"}, False, ""),
    ("pull_request", {"MACOS_RESULT": "skipped", "SKIP_MACOS": "true"}, True, ""),
    ("pull_request", {"MACOS_RESULT": "failure", "SKIP_MACOS": "true"}, False, ""),
    ("pull_request", {"MACOS_RESULT": "skipped"}, False, ""),
    ("pull_request", {"DEPENDENCY_RESULT": "skipped"}, False, ""),
    ("pull_request", {"PUBLISHED": "false", "RELEASE_VERSION": "1.0.0"}, True, ""),
])
def test_gate_distinguishes_releases_nightly_checks_and_prs(tmp_path, event, overrides, success, output):
    assert run_gate(tmp_path, event, **overrides) == (success, output)


def test_macos_uses_intel_except_for_scheduled_checks():
    workflow = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    macos_job = workflow.split("\n  macos-smoke:\n", 1)[1].split("\n  dependency-review:", 1)[0]
    assert "runs-on: ${{ github.event_name == 'schedule' && 'macos-26' || 'macos-26-intel' }}" in macos_job


CALLER = (WORKFLOWS / "pr-ci.yml").read_text(encoding="utf-8")


def test_every_pr_run_has_a_required_result_even_after_text_edits():
    shared = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert "types: [opened, synchronize, reopened, edited]" in CALLER
    assert "  workflow_call:" in shared and "\n  pull_request:" not in shared
    assert "github.event.action" not in shared
    assert "group: noweda-ci-${{ github.event.pull_request.number }}\n" in CALLER
    assert "cancel-in-progress: ${{ github.event.action != 'edited' || github.event.changes.base != null }}" in CALLER
    suite, result = CALLER.split("\n  result:\n")
    assert "uses: ./.github/workflows/ci.yml" in suite
    assert "if: needs.previous.outputs.verified == ''" in suite
    assert "name: PR CI\n    if: always()" in result
    assert "needs: [previous, suite]" in result
    assert "VERIFIED: ${{ needs.previous.outputs.verified }}" in result
    assert "RESULT: ${{ needs.suite.result }}" in result


def previous_run(action="edited", changes=None, **overrides):
    """Run the workflow's read-only lookup against a simulated Actions response."""
    if not shutil.which("node"):
        pytest.skip("GitHub Script requires Node.js")
    pr = {"number": 197, "head": {"sha": "abc"}, "base": {"ref": "main", "sha": "def"}}
    run = {"id": 20, "path": ".github/workflows/pr-ci.yml", "run_number": 2,
           "head_sha": "abc", "status": "completed", "conclusion": "success", "pull_requests": [pr]}
    payload = {"action": action, "changes": changes, "pull_request": pr}
    runs = [dict(run, id=10, run_number=1), dict(run, id=30, run_number=3),
            dict(run, **overrides)]
    script = textwrap.dedent(CALLER.split("script: |\n", 1)[1].split("\n  suite:", 1)[0])
    stub = """
        const [payload, runs] = JSON.parse(process.argv[1]);
        const context = {payload, runNumber: 3};
        const core = {setOutput: (key, value) => console.log(key, value), warning: () => {}};
        const github = {rest: {actions: {listWorkflowRunsForRepo: async () => {
          if (payload.changes?.offline) throw new Error("offline");
          return {data: {workflow_runs: runs}};
        }}}};
    """
    program = stub + "\nasync function lookup() {\n" + script + "\n}\nawait lookup();"
    return subprocess.check_output(
        ["node", "--input-type=module", "-e", program, json.dumps([payload, runs])], text=True
    ).strip()


def test_only_verified_edits_can_reuse_the_latest_successful_run():
    assert previous_run(changes={"title": {"from": "Old"}}) == "verified 20"
    assert previous_run(changes={"body": {"from": "Old"}}) == "verified 20"
    assert previous_run(changes={"base": {"ref": {"from": "old"}}}) == ""
    for action in ("synchronize", "opened", "reopened"):
        assert previous_run(action) == ""


@pytest.mark.parametrize("changes", [
    {"status": "in_progress"}, {"conclusion": "failure"}, {"conclusion": "cancelled"},
    {"conclusion": "skipped"}, {"head_sha": "other"}, {"pull_requests": []},
    {"changes": {"offline": True}},
])
def test_lookup_never_falls_back_to_an_older_success(changes):
    assert previous_run(**changes) == ""


@pytest.mark.parametrize(("number", "head", "base", "target"), [
    (196, "abc", "main", "def"), (197, "old", "main", "def"),
    (197, "abc", "release", "def"), (197, "abc", "main", "old"),
])
def test_lookup_requires_exact_pr_head_and_target(number, head, base, target):
    pr = {"number": number, "head": {"sha": head}, "base": {"ref": base, "sha": target}}
    assert previous_run(pull_requests=[pr]) == ""


@pytest.mark.parametrize(("verified", "lookup", "outcome", "passed"), [
    ("20", "success", "skipped", True),
    ("", "success", "success", True),
    ("", "success", "failure", False),
    ("", "success", "cancelled", False),
    ("", "success", "skipped", False),
    ("20", "success", "failure", False),
    ("20", "failure", "skipped", False),
    ("invalid", "success", "skipped", False),
    ("", "success", "", False),
])
def test_pr_ci_requires_current_or_verified_success(tmp_path, verified, lookup, outcome, passed):
    script = textwrap.dedent(CALLER.split("        run: |\n", 1)[1])
    summary = tmp_path / "summary"
    env = dict(os.environ, VERIFIED=verified, LOOKUP=lookup, RESULT=outcome, GITHUB_STEP_SUMMARY=str(summary))
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env)
    assert (result.returncode == 0) == passed
    if passed and verified:
        assert "/actions/runs/20" in summary.read_text()


@pytest.mark.parametrize(("first", "second", "attempts", "passed"), [
    (0, 1, 1, True),
    (124, 0, 2, True),  # GNU timeout
    (1, 0, 2, True),
    (1, 124, 2, False),
])
def test_browser_setup_retries_only_once(tmp_path, first, second, attempts, passed):
    workflow = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    job = workflow.split("\n  browser-demo:\n", 1)[1].split("\n  windows-smoke:", 1)[0]
    assert "timeout-minutes: 20" in job
    setup = job.split("- name: Install test browser", 1)[1].split("\n      - name:", 1)[0]
    script = textwrap.dedent(setup.split("        run: |\n", 1)[1])
    # Simulate the installer and the retry delay without downloading a browser.
    stub = """
        sleep() { :; }
        timeout() {
          echo "$*" >> attempts
          if [[ $(wc -l < attempts) -eq 1 ]]; then return "$FIRST"; fi
          return "$SECOND"
        }
    """
    env = dict(os.environ, BROWSER="webkit", FIRST=str(first), SECOND=str(second))
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", stub + script], env=env, cwd=tmp_path, timeout=10)
    assert (result.returncode == 0) == passed
    assert (tmp_path / "attempts").read_text().splitlines() == [
        "--kill-after=30s 7m python -m playwright install --with-deps webkit"
    ] * attempts
