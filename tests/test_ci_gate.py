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


def test_pr_macos_uses_intel_and_other_events_keep_apple_silicon():
    workflow = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    macos_job = workflow.split("\n  macos-smoke:\n", 1)[1].split("\n  dependency-review:", 1)[0]
    assert "runs-on: ${{ github.event_name == 'pull_request' && 'macos-26-intel' || 'macos-26' }}" in macos_job
