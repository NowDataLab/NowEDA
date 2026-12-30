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
    ("workflow_dispatch", {"PUBLISHED": "false", "RELEASE_VERSION": "1.0.0"}, True, "publish=true\n"),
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
