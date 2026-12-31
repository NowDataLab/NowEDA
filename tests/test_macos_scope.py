import pytest

from scripts.macos_scope import can_skip_macos


def diff(path, modes="100644 100644", status="M"):
    return f":{modes} aaaaaaa bbbbbbb {status}\0{path}\0"


def test_portable_files_can_wait_for_nightly_checks():
    changes = diff("docs/retired.md", "100644 000000", "D")
    changes += diff("changelog.d/issue-123.md", "000000 100644", "A")
    changes += diff("docs/assets/report preview.PNG", "000000 100644", "A")
    changes += "".join(diff(path) for path in [
        "README.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "docs/user-guide/reports.md",
        "noweda/ml_tasks.py", "noweda/plugins/stats.py", "noweda/scoring/scorer.py",
        "noweda/insights/findings.py", "tests/test_ml_tasks.py", "browser_tests/test_demo.py",
    ])
    assert can_skip_macos(changes)


@pytest.mark.parametrize("path", [
    "pyproject.toml", "setup.py", "setup.cfg", "MANIFEST.in", "requirements-quality.txt",
    "browser_tests/requirements.txt", ".github/workflows/ci.yml", "scripts/macos_scope.py",
    "scripts/check_installed_workflow.py", "playground.ipynb", "playground_advanced.ipynb",
    "docs/examples/basic-eda.md", "examples/customers.csv", "noweda/_version.py",
    "noweda/io.py", "noweda/cli.py", "noweda/large.py", "noweda/report/html.py",
    "noweda/visualization.py", "noweda/new_module.py", "noweda/plugins/special.ipynb",
    "docs/assets/javascripts/sandbox.js", "docs/tutorials/assets/customers-report.html",
    "unknown", "README.md\nmalformed",
])
def test_platform_or_unknown_changes_take_priority_over_portable_files(path):
    assert not can_skip_macos(diff("docs/changelog.md") + diff(path))


@pytest.mark.parametrize("modes", [
    "100644 120000", "000000 120000", "120000 000000", "000000 160000", "100644 100755",
])
def test_special_files_require_platform_checks(modes):
    assert not can_skip_macos(diff("docs/file.md", modes))


def test_move_out_of_package_requires_platform_checks():
    assert not can_skip_macos(diff("noweda/io.py", "100644 000000", "D")
                              + diff("tests/test_io.py", "000000 100644", "A"))


@pytest.mark.parametrize("raw", ["", "missing metadata\0", ":100644 100644\0README.md", "\0\0"])
def test_empty_or_incomplete_diff_requires_platform_checks(raw):
    assert not can_skip_macos(raw)
