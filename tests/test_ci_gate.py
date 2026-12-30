"""Exercise the actual Bash gate without triggering GitHub Actions or publishing."""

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
    env = dict(os.environ, GITHUB_OUTPUT=str(output), EVENT=event, PUBLISHED="", SKIP_MACOS="",
               LINT_RESULT="success", TEST_RESULT="success", BUILD_RESULT="success",
               DOCS_AND_LINUX_RESULT="success", BROWSER_RESULT="success", WINDOWS_RESULT="success",
               MACOS_RESULT="success", DEPENDENCY_RESULT="success")
    env.update(overrides)
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", textwrap.dedent(gate)], env=env)
    return result.returncode == 0, output.read_text() if output.exists() else ""


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
@pytest.mark.parametrize("job", ["WINDOWS", "MACOS", "DOCS_AND_LINUX", "TEST", "BUILD", "LINT", "BROWSER"])
def test_release_requires_all_platforms_and_code_checks(tmp_path, job, result):
    assert run_gate(tmp_path, "push", PUBLISHED="false", **{job + "_RESULT": result}) == (False, "")


@pytest.mark.parametrize(("event", "overrides", "success", "output"), [
    ("push", {"PUBLISHED": "false"}, True, "publish=true\n"),
    ("workflow_dispatch", {"PUBLISHED": "false"}, True, "publish=true\n"),
    ("push", {}, True, ""),
    ("push", {"PUBLISHED": "true", "MACOS_RESULT": "skipped", "WINDOWS_RESULT": "skipped"}, True, ""),
    ("schedule", {}, True, ""),
    ("schedule", {"MACOS_RESULT": "skipped"}, False, ""),
    ("pull_request", {"MACOS_RESULT": "skipped", "SKIP_MACOS": "true"}, True, ""),
    ("pull_request", {"MACOS_RESULT": "failure", "SKIP_MACOS": "true"}, False, ""),
    ("pull_request", {"MACOS_RESULT": "skipped"}, False, ""),
    ("pull_request", {"DEPENDENCY_RESULT": "skipped"}, False, ""),
    ("pull_request", {"PUBLISHED": "false"}, True, ""),
])
def test_gate_distinguishes_releases_nightly_checks_and_prs(tmp_path, event, overrides, success, output):
    assert run_gate(tmp_path, event, **overrides) == (success, output)


def test_macos_uses_intel_except_for_scheduled_checks():
    workflow = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    macos_job = workflow.split("\n  macos-smoke:\n", 1)[1].split("\n  dependency-review:", 1)[0]
    assert "runs-on: ${{ github.event_name == 'schedule' && 'macos-26' || 'macos-26-intel' }}" in macos_job


def test_pr_edits_are_filtered_before_the_suite_and_never_replace_pr_ci():
    caller = (WORKFLOWS / "pr-ci.yml").read_text(encoding="utf-8")
    shared = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert "types: [opened, synchronize, reopened, edited]" in caller
    assert "  workflow_call:" in shared and "\n  pull_request:" not in shared
    assert "github.event.action" not in shared
    suite, result = caller.split("\n  result:\n")
    assert "uses: ./.github/workflows/ci.yml" in suite
    assert "if: github.event.action != 'edited' || github.event.changes.base != null" in suite
    text_only = "github.event.action == 'edited' && github.event.changes.base == null"
    assert text_only + " && 'metadata' || 'code'" in suite
    assert text_only + " && 'PR text updated' || 'PR CI'" in result
    assert "if: always()" in result and "needs: suite" in result
    assert "TEXT_ONLY: ${{ " + text_only + " }}" in result
    assert "RESULT: ${{ needs.suite.result }}" in result


@pytest.mark.parametrize(("text_only", "outcome", "passed"), [
    ("true", "skipped", True),
    ("false", "success", True),
    ("false", "failure", False),
    ("false", "cancelled", False),
    ("false", "skipped", False),
    ("false", "", False),
])
def test_pr_result_reports_text_edits_and_requires_success_for_code(tmp_path, text_only, outcome, passed):
    caller = (WORKFLOWS / "pr-ci.yml").read_text(encoding="utf-8")
    script = textwrap.dedent(caller.split("        run: |\n", 1)[1])
    summary = tmp_path / "summary"
    env = dict(os.environ, TEXT_ONLY=text_only, RESULT=outcome, GITHUB_STEP_SUMMARY=str(summary))
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env)
    assert (result.returncode == 0) == passed
    if text_only == "true":
        assert "PR requirements" in summary.read_text() and "PR CI" in summary.read_text()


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
