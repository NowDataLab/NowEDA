import json
import sys
from pathlib import Path

import pytest

from scripts import check_pr_requirements as pr_requirements
from scripts.check_pr_requirements import (
    RELEASE_MAINTAINER_ID,
    check_release_ownership,
    check_requirements,
)

BASE_CHANGELOG = "# Changelog\n\n## Unreleased\n\n- Existing note.\n\n## [0.3.2]\n\n- Published note.\n"
BODY = """## Summary

Clarify the report output.

## Related issue

None

## User impact

None

## Testing

Verified the example in CI.

## Documentation

Updated the Quick Start.

## Changelog

Status: Not needed
Reason: Fixes a spelling error in the guide.

## AI assistance

Used AI: No
"""


def check(body=BODY, paths=("docs/quickstart.md",), changelog=BASE_CHANGELOG):
    return check_requirements(body, paths, BASE_CHANGELOG, changelog)


def test_documentation_only_pr_can_explain_why_it_needs_no_changelog():
    assert check() == []
    assert check(BODY.replace("Fixes a spelling error in the guide.", "")) == [
        "Explain why the changelog entry is not needed."
    ]


def test_docs_only_scope_includes_guides_and_documentation_images():
    assert pr_requirements.is_documentation_only([
        "README.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
        "docs/user-guide/reports.md", "docs/assets/report preview.PNG",
    ])
    assert not pr_requirements.is_documentation_only([])


@pytest.mark.parametrize("path", [
    "noweda/io.py", "pyproject.toml", "requirements-quality.txt", ".github/workflows/ci.yml",
    ".github/PULL_REQUEST_TEMPLATE.md", "mkdocs.yml", "scripts/check_pr_requirements.py",
    "docs/assets/javascripts/sandbox.js", "docs/tutorials/assets/customers-report.html",
    "playground.ipynb", "examples/customers.csv", "tests/test_readme_badges.py",
])
def test_mixed_changes_keep_macos_required(path):
    assert not pr_requirements.is_documentation_only(["docs/quickstart.md", path])


@pytest.mark.parametrize(("changed", "body", "expected"), [
    (":100644 100644 aaaaaaa bbbbbbb M\0README.md\0"
     ":000000 100644 0000000 ccccccc A\0docs/assets/report.png\0"
     ":100644 000000 ddddddd 0000000 D\0docs/retired.md\0", BODY, "docs_only=true\n"),
    (":100644 100644 aaaaaaa bbbbbbb M\0README.md\0"
     ":100644 100644 ccccccc ddddddd M\0.github/workflows/ci.yml\0", BODY, "docs_only=false\n"),
    (":100644 120000 aaaaaaa bbbbbbb T\0README.md\0", BODY, "docs_only=false\n"),
    (":000000 120000 0000000 aaaaaaa A\0docs/linked-guide.md\0", BODY, "docs_only=false\n"),
    (":120000 000000 aaaaaaa 0000000 D\0docs/linked-guide.md\0", BODY, "docs_only=false\n"),
    (":000000 160000 0000000 aaaaaaa A\0docs/component.md\0", BODY, "docs_only=false\n"),
    (":100644 100644 aaaaaaa bbbbbbb M\0README.md\0", "", None),
])
def test_pr_requirements_reports_scope_of_validated_diff(monkeypatch, tmp_path, changed, body, expected):
    event = tmp_path / "event.json"
    output = tmp_path / "output"
    event.write_text(json.dumps({"pull_request": {
        "user": {"id": 42}, "head": {}, "base": {"repo": {"id": 100}}, "body": body,
    }}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    git_output = {
        ("diff", "--raw", "--no-renames", "-z", "HEAD^1", "HEAD"): changed,
        ("show", "HEAD^1:docs/changelog.md"): BASE_CHANGELOG,
    }
    monkeypatch.setattr(pr_requirements.subprocess, "check_output", lambda args, **_: git_output[tuple(args[1:])])

    assert pr_requirements.main() is (expected is None)
    if expected is None:
        assert not output.exists()
    else:
        assert output.read_text(encoding="utf-8") == expected


@pytest.mark.parametrize("path", ["noweda/io.py", "pyproject.toml", "setup.py", "MANIFEST.in"])
def test_package_changes_require_an_unreleased_entry(path):
    assert "Package changes require" in check(paths=(path,))[0]


def test_changelog_check_requires_a_new_unreleased_bullet():
    body = BODY.replace("Status: Not needed", "Status: Added")
    paths = ("noweda/io.py", "docs/changelog.md")
    assert check(body, paths, BASE_CHANGELOG.replace("- Published note.", "- Updated note."))
    assert check(body, paths, BASE_CHANGELOG.replace("- Existing note.", "- Existing note.  "))
    updated = BASE_CHANGELOG.replace("- Existing note.", "- Existing note.\n- Fix CSV loading.")
    assert check(body, paths, updated) == []


def test_changelog_check_accepts_notes_under_the_new_package_version():
    body = BODY.replace("Status: Not needed", "Status: Added")
    paths = ("noweda/_version.py", "docs/changelog.md")
    changelog = BASE_CHANGELOG.replace("## Unreleased", "## [0.3.3]")
    assert check_requirements(body, paths, BASE_CHANGELOG, changelog, release_version="0.3.3") == []
    assert check_requirements(body, paths, BASE_CHANGELOG, changelog)
    assert check_requirements(body, paths, BASE_CHANGELOG, changelog, release_version="0.3.4")


def test_release_pr_needs_the_same_review_details_as_a_contributor_pr():
    body = BODY.replace("Status: Not needed", "Status: Added")
    for section, answer in (
        ("Related issue", "None"), ("User impact", "None"), ("Documentation", "Updated the Quick Start."),
    ):
        body = body.replace(f"## {section}\n\n{answer}\n\n", "")
    changelog = BASE_CHANGELOG.replace("## Unreleased", "## [0.3.3]")
    errors = check_requirements(
        body, ("noweda/_version.py", "docs/changelog.md"), BASE_CHANGELOG, changelog, release_version="0.3.3",
    )
    assert len(errors) == 3
    assert all(label in error for label, error in zip(("Related issue", "User impact", "Documentation"), errors))


@pytest.mark.parametrize(("author", "head_repo", "allowed"), [
    (RELEASE_MAINTAINER_ID, {"id": 100}, True),
    (RELEASE_MAINTAINER_ID, {"id": 200}, False),
    (RELEASE_MAINTAINER_ID, None, False),
    (42, {"id": 100}, False),
    (42, {"id": 200}, False),
])
def test_version_file_changes_require_a_maintainer_release_branch(author, head_repo, allowed):
    pull_request = {
        "user": {"id": author},
        "head": {"repo": head_repo},
        "base": {"repo": {"id": 100}},
    }
    assert not check_release_ownership(pull_request, ("noweda/cli.py",))
    errors = check_release_ownership(pull_request, ("noweda/_version.py",))
    assert (errors == []) is allowed


def test_template_hints_alone_do_not_pass_the_check():
    template = Path(__file__).resolve().parents[1] / ".github/PULL_REQUEST_TEMPLATE.md"
    errors = check(template.read_text(encoding="utf-8"))
    assert len(errors) == 7
    assert "Fill in the Summary section of the PR description." in errors
    assert "Fill in the Testing section of the PR description." in errors


@pytest.mark.parametrize("reference", [
    "None", "#123", "Fixes #123", "NowDataLab/NowEDA#123",
    "[Issue 123](https://github.com/NowDataLab/NowEDA/issues/123)",
])
def test_related_issue_accepts_standard_references_or_none(reference):
    assert check(BODY.replace("## Related issue\n\nNone", f"## Related issue\n\n{reference}")) == []


@pytest.mark.parametrize(("section", "original", "replacement", "expected"), [
    ("Related issue", "None", "Needs investigation", "In Related issue, link a GitHub issue or write None."),
    ("User impact", "None", "TBD", "In User impact, describe what users will notice or write None."),
    ("Documentation", "Updated the Quick Start.", "None",
     "In Documentation, list updates or explain why they are unnecessary."),
])
def test_pr_review_details_cannot_be_left_as_placeholders(section, original, replacement, expected):
    body = BODY.replace(f"## {section}\n\n{original}", f"## {section}\n\n{replacement}")
    assert check(body) == [expected]


def test_internal_change_can_explain_why_docs_are_unnecessary():
    body = BODY.replace("Updated the Quick Start.", "This only changes an internal CI check.")
    assert check(body) == []


def test_ai_use_requires_tools_model_and_scope():
    body = BODY.replace("Used AI: No", "Used AI: Yes")
    assert len(check(body)) == 3
    assert len(check(body + "Tools: Example assistant\nModels: N/A\nScope: Review\n")) == 1
    assert check(body + "Tools: Example assistant\nModels: Model not disclosed\nScope: Review\n") == []


@pytest.mark.parametrize("models", [
    "GPT-6 Sol",
    "GPT-6 Luna",
    "GPT-6 Luna, Sol",
    "GPT-6 (variant not shown)",
    "GPT-6 Luna, Claude Sonnet",
])
def test_accepts_full_model_labels_and_explicit_unknown_variants(models):
    body = BODY.replace("Used AI: No", "Used AI: Yes")
    assert check(body + f"Tools: Example assistant\nModels: {models}\nScope: Review\n") == []


def test_bare_gpt6_label_requires_variant_even_with_repeated_model_fields():
    body = BODY.replace("Used AI: No", "Used AI: Yes")
    body += "Tools: Example assistant\nModels: GPT-6\nModels: GPT-6 Sol\nScope: Review\n"
    assert check(body) == ["Use the full GPT-6 label, such as GPT-6 Sol, or write GPT-6 (variant not shown)."]


@pytest.mark.parametrize("answer", ["", "Maybe", "Sometimes"])
def test_ai_use_requires_yes_or_no(answer):
    assert check(BODY.replace("Used AI: No", f"Used AI: {answer}")) == [
        "Answer Yes or No in the Used AI field."
    ]


@pytest.fixture
def dependabot_pr():
    return {
        "user": {"id": 49699333, "login": "dependabot[bot]", "type": "Bot"},
        "head": {"ref": "dependabot/pip/ruff-0.18.0", "repo": {"id": 100}},
        "base": {"repo": {"id": 100}},
        "body": "Bumps ruff from 0.17.8 to 0.18.0.",
    }


@pytest.mark.parametrize(("section", "field", "value"), [
    ("user", "id", 42),
    ("user", "login", "another-bot[bot]"),
    ("user", "type", "User"),
    ("head", "repo", {"id": 200}),
    ("head", "repo", None),
    ("head", "ref", "update-ruff"),
])
def test_dependabot_checklist_requires_the_official_account_and_branch(dependabot_pr, section, field, value):
    assert pr_requirements.is_dependabot_update(dependabot_pr)
    dependabot_pr[section][field] = value
    assert not pr_requirements.is_dependabot_update(dependabot_pr)


@pytest.mark.parametrize(("path", "before", "after", "allowed"), [
    ("requirements-quality.txt", "ruff==0.17.8\n", "ruff==0.18.0\n", True),
    ("browser_tests/requirements.txt", "pytest>=7,<10\n", "pytest>=7, <11\n", True),
    ("requirements-quality.txt", "ruff==0.17.8\n", "ruff==0.18.0\n-e ./local-project\n", False),
    ("requirements-checks.txt", "pytest>=7; python_version >= '3.8'\n", "pytest>=8; python_version >= '3.11'\n", False),
    (".github/workflows/ci.yml", "    - uses: actions/checkout@v4\n", "    - uses: actions/checkout@v5\n", True),
    (".github/workflows/ci.yml", "    - uses: actions/checkout@abcd # v4.0.0\n",
     "    - uses: actions/checkout@dcba # v5.0.0\n", True),
    (".github/workflows/ci.yml", "    - uses: actions/checkout@v4\n",
     "    - uses: another-org/checkout@v5\n", False),
    (".github/workflows/ci.yml", "    - uses: actions/checkout@v4\n",
     "    - uses: actions/checkout@v5\n      with:\n        persist-credentials: true\n", False),
    ("noweda/_version.py", '__version__ = "0.3.6"\n', '__version__ = "0.3.7"\n', False),
    pytest.param("pyproject.toml", '[project]\ndependencies = ["pandas>=1.3"]\n',
                 '[project]\ndependencies = ["pandas>=1.4"]\n', True,
                 marks=pytest.mark.skipif(sys.version_info < (3, 11), reason="The PR check uses Python 3.11.")),
    pytest.param("pyproject.toml", '[project]\nrequires-python = ">=3.8"\ndependencies = ["pandas>=1.3"]\n',
                 '[project]\nrequires-python = ">=3.11"\ndependencies = ["pandas>=1.4"]\n', False,
                 marks=pytest.mark.skipif(sys.version_info < (3, 11), reason="The PR check uses Python 3.11.")),
])
def test_dependabot_checks_the_actual_diff(monkeypatch, path, before, after, allowed):
    git_output = {
        ("diff", "--summary", "--no-renames", "HEAD^1", "HEAD"): "",
        ("show", f"HEAD^1:{path}"): before,
        ("show", f"HEAD:{path}"): after,
    }
    monkeypatch.setattr(pr_requirements.subprocess, "check_output", lambda args, **_: git_output[tuple(args[1:])])
    assert (pr_requirements.check_dependabot_changes("HEAD^1", [path]) == []) is allowed


def test_dependabot_run_cannot_bump_noweda_version(monkeypatch, tmp_path, capsys, dependabot_pr):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": dependabot_pr}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))

    def git_output(args, **_):
        if "--raw" in args:
            return ":100644 100644 aaaaaaa bbbbbbb M\0noweda/_version.py\0"
        assert "--summary" in args
        return ""

    monkeypatch.setattr(pr_requirements.subprocess, "check_output", git_output)
    assert pr_requirements.main()
    assert "belong in a release PR opened by the maintainer" in capsys.readouterr().out
