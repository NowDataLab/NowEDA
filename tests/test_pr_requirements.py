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
BODY = """## Change type

Documentation

## Problem

Readers cannot tell which table contains the total.

## Summary

Clarify the report output.

## Related issue

No existing issue

## Change details

### Review notes

Check that the total is described next to the report table.

## User impact

Readers can now identify the total in the report.

## Testing

### Checks

Built the docs and opened the updated example.

### Results

The example points to the correct table.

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


def with_change_details(change_type, details):
    body = BODY.replace("\nDocumentation\n", f"\n{change_type}\n", 1)
    before, remaining = body.split("## Change details\n", 1)
    after = remaining.split("## User impact\n", 1)[1]
    return f"{before}## Change details\n\n{details.strip()}\n\n## User impact\n{after}"


RELEASE_BODY = with_change_details("Release", """
### Release version
0.3.3

### Release highlights
The report now marks the total in the output table.
""").replace("Status: Not needed", "Status: Added")


@pytest.mark.parametrize("fence", ["~~~", "```", "~~~~"])
def test_comment_markers_inside_examples_do_not_hide_the_next_heading(fence):
    body = f"""## Problem
{fence}python
start = '<!--'
# <!-- complete --> stays too
{fence}
## Summary
<!-- Explain what changed
{fence}
over several lines -->
Render a comment.
"""

    found = pr_requirements.sections(body)

    assert found == {
        "problem": f"{fence}python\nstart = '<!--'\n# <!-- complete --> stays too\n{fence}",
        "summary": "Render a comment.",
    }


def test_a_template_comment_alone_is_not_an_answer():
    found = pr_requirements.sections("## Problem\n<!-- Explain the need -->\n## Summary\nDone")

    assert not pr_requirements.has_description(found["problem"])
    assert found["summary"] == "Done"


def test_documentation_only_pr_can_explain_why_it_needs_no_changelog():
    assert check() == []
    assert check(BODY.replace("Fixes a spelling error in the guide.", "")) == [
        "Explain why the changelog entry is not needed."
    ]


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


def test_package_change_with_a_separate_note_needs_added_status():
    paths = ("noweda/io.py", "changelog.d/fix-csv.md")
    body = BODY.replace("Status: Not needed", "Status: Added")
    assert check_requirements(body, paths, BASE_CHANGELOG, BASE_CHANGELOG, added_notes=True) == []
    assert check_requirements(BODY, paths, BASE_CHANGELOG, BASE_CHANGELOG, added_notes=True)
    assert check(body, ("noweda/io.py",))


def test_changelog_check_accepts_notes_under_the_new_package_version():
    paths = ("noweda/_version.py", "docs/changelog.md")
    changelog = BASE_CHANGELOG.replace("## Unreleased", "## [0.3.3]")
    assert check_requirements(RELEASE_BODY, paths, BASE_CHANGELOG, changelog, release_version="0.3.3") == []
    assert check_requirements(RELEASE_BODY, paths, BASE_CHANGELOG, changelog)
    errors = check_requirements(RELEASE_BODY, paths, BASE_CHANGELOG, changelog, release_version="0.3.4")
    assert "In Release version, enter 0.3.4 to match noweda/_version.py." in errors


def test_release_pr_needs_the_same_review_details_as_a_contributor_pr():
    body = RELEASE_BODY.replace("## Related issue\n\nNo existing issue\n\n", "")
    body = body.replace("Readers can now identify the total in the report.", "")
    body = body.replace("Updated the Quick Start.", "")
    changelog = BASE_CHANGELOG.replace("## Unreleased", "## [0.3.3]")
    errors = check_requirements(
        body, ("noweda/_version.py", "docs/changelog.md"), BASE_CHANGELOG, changelog, release_version="0.3.3",
    )
    assert len(errors) == 3
    assert all(any(label in error for error in errors) for label in ("Related issue", "User impact", "Documentation"))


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
    assert any("Change type" in error for error in errors)
    assert "Fill in the Summary section of the PR description." in errors
    assert "Add a '### Checks' answer under Testing." in errors
    assert "Add a '### Results' answer under Testing." in errors


@pytest.mark.parametrize("reference", [
    "None", "No existing issue", "#123", "Fixes #123", "NowDataLab/NowEDA#123",
    "[Issue 123](https://github.com/NowDataLab/NowEDA/issues/123)",
    "Builds on PR #51", "Depends on PR https://github.com/NowDataLab/NowEDA/pull/51",
    "Related to #51 and #83", "Fixes #123\n\nFixes #124",
])
def test_related_issue_accepts_standard_references_or_none(reference):
    assert check(BODY.replace("No existing issue", reference)) == []


@pytest.mark.parametrize(("section", "original", "replacement", "expected"), [
    ("Related issue", "No existing issue", "Needs investigation",
     "In Related issue, link a GitHub issue or PR, or write No existing issue."),
    ("User impact", "Readers can now identify the total in the report.", "TBD",
     "Fill in the User impact section of the PR description."),
    ("Documentation", "Updated the Quick Start.", "None",
     "Fill in the Documentation section of the PR description."),
])
def test_pr_review_details_cannot_be_left_as_placeholders(section, original, replacement, expected):
    body = BODY.replace(f"## {section}\n\n{original}", f"## {section}\n\n{replacement}")
    assert check(body) == [expected]


def test_internal_change_can_explain_why_docs_are_unnecessary():
    body = BODY.replace("Updated the Quick Start.", "This only changes an internal CI check.")
    assert check(body) == []


BUG_DETAILS = """
### Reproduction
Run `noweda data.xml` on a file whose closing tag is missing.

### Before
The CLI prints a traceback.

### Expected behavior
The CLI prints the filename and parse location, then exits with status 2.
"""


@pytest.mark.parametrize("related", ["Fixes #47", "Related to #47", "No existing issue"])
def test_bug_fixes_with_and_without_a_filed_issue(related):
    body = with_change_details("Bug fix", BUG_DETAILS).replace("No existing issue", related)
    assert check(body, paths=("tests/test_input_formats.py",)) == []


@pytest.mark.parametrize("missing", ["Reproduction", "Before", "Expected behavior"])
def test_bug_fix_requires_all_three_answers(missing):
    body = with_change_details("Bug fix", BUG_DETAILS.replace(f"### {missing}\n", "#### Other notes\n"))
    assert check(body, paths=("tests/test_input_formats.py",)) == [
        f"Add a '### {missing}' answer under Change details for a bug fix PR."
    ]


@pytest.mark.parametrize("test_path", ["tests/test_input_formats.py", "browser_tests/test_sandbox.py"])
def test_bug_fix_accepts_changed_tests_or_explained_existing_coverage(test_path):
    body = with_change_details("Bug fix", BUG_DETAILS)
    assert check(body, paths=(test_path,)) == []
    explanation = f"### Regression coverage\n\n`{test_path}` checks that the error identifies the input file."
    assert check(body.replace("### Results", explanation + "\n\n### Results")) == []


@pytest.mark.parametrize(("source", "accepted"), [
    ("", False),
    ("import pandas", False),
    ("def test_mean():\n    # Just a comment\n    assert mean == 0", False),
    ('def test_mean():\n    """New docstring."""\n    assert mean == 0', False),
    ("def test_mean():\n    assert mean == 25", True),
    ("@pytest.mark.parametrize('mean', [0])\ndef test_mean(mean):\n    assert mean == 0", True),
    ("def test_new():\n    assert result == 25", True),
])
def test_only_changed_test_code_counts_as_regression_coverage(tmp_path, monkeypatch, source, accepted):
    monkeypatch.chdir(tmp_path)
    path = Path("tests/test_input_formats.py")
    path.parent.mkdir()
    path.write_text(source, encoding="utf-8")
    previous = pr_requirements.subprocess.CompletedProcess([], 0, stdout="def test_mean():\n    assert mean == 0")
    monkeypatch.setattr(pr_requirements.subprocess, "run", lambda *args, **kwargs: previous)
    assert pr_requirements.has_regression_coverage({}, [path.as_posix()], "HEAD^1") is accepted


@pytest.mark.parametrize("answer", [
    "", "Ran the full suite", "tests/test_missing_file.py checks invalid XML",
    "tests/test_input_formats.py", "`tests/test_input_formats.py::test_xml`", "tests/test_input_formats.py - TBD",
    "tests/test_input_formats.pyx checks XML", "other/tests/test_input_formats.py checks XML",
    "tests/test_input_formats.py.bak checks XML", "tests/test_input_formats.py:27",
    "`tests/test_input_formats.py::test_xml[invalid xml]`",
])
def test_bug_fix_cannot_pass_with_missing_or_unexplained_coverage(answer):
    body = with_change_details("Bug fix", BUG_DETAILS)
    body = body.replace("### Results", f"### Regression coverage\n\n{answer}\n\n### Results")
    errors = check(body, paths=("tests/__init__.py", "tests/test_deleted_file.py", "docs/faq.md"))
    assert len(errors) == 1 and "regression test" in errors[0]


@pytest.mark.parametrize(("source", "error"), [
    ('__version__ = "0.3.3"  # current version\n', None),
    ('__version__ = "0.3.4"  # release\n', "enter 0.3.4"),
    ('__version__ = "0.3.1"', "must increase"),
    ('__version__ = "0.3.2"', "must increase"),
    ('__version__ = "0.3.3"\n__version__ = "0.3.4"', "one literal"),
    ('__version__ = get_version()', "one literal"),
    ('__version__ = "0.3.x"', "one literal"),
    (None, "one literal"),
])
def test_release_pr_checks_the_actual_version_file(tmp_path, monkeypatch, source, error):
    monkeypatch.chdir(tmp_path)
    base_files = {"HEAD^1:docs/changelog.md": BASE_CHANGELOG, "HEAD^1:noweda/_version.py": '__version__ = "0.3.2"',
                  "changelog.d": ""}
    monkeypatch.setattr(pr_requirements.subprocess, "check_output", lambda args, **_: base_files[args[-1]])
    version = Path("noweda/_version.py")
    if source is not None:
        version.parent.mkdir()
        version.write_text(source, encoding="utf-8")
    changelog = Path("docs/changelog.md")
    changelog.parent.mkdir()
    released = BASE_CHANGELOG.replace("## Unreleased", "## Unreleased\n\n---\n\n## [0.3.3]")
    changelog.write_text(BASE_CHANGELOG, encoding="utf-8")
    monkeypatch.setattr(pr_requirements, "build_changelog", lambda *args: released)
    errors = pr_requirements.check_contributor_pr(
        {"body": RELEASE_BODY}, "HEAD^1", ["noweda/_version.py"],
    )
    if error is None:
        assert errors == []
    else:
        assert any(error in message for message in errors)


def test_feature_example_can_contain_markdown_headings():
    body = with_change_details("Feature", """
### Use case
Readers need reports they can paste into an issue.

### Usage example
```markdown
## Problem

### Before
```
""")
    assert check(body) == []
    assert check(body.replace("### Use case", "#### Other notes")) == [
        "Add a '### Use case' answer under Change details for a feature PR."
    ]


def test_maintenance_requires_workflow_notes():
    assert check(with_change_details("Maintenance", "### Affected workflow\nRefresh the lint job's cache.")) == []
    assert check(with_change_details("Maintenance", "### Affected workflow\nTBD")) == [
        "Add a '### Affected workflow' answer under Change details for a maintenance PR."
    ]


def test_version_bump_cannot_use_other_change_type():
    body = BODY.replace("Status: Not needed", "Status: Added")
    changelog = BASE_CHANGELOG.replace("## Unreleased", "## [0.3.3]")
    assert check_requirements(
        body, ("noweda/_version.py", "docs/changelog.md"), BASE_CHANGELOG, changelog, release_version="0.3.3",
    ) == ["Changes to noweda/_version.py require the Release change type."]


@pytest.mark.parametrize("placeholder", ["TODO", "- TBD.", "```sh\n```", "<!-- Write a result here -->", "Not tested"])
def test_testing_requires_results_even_when_checks_are_listed(placeholder):
    body = BODY.replace("The example points to the correct table.", placeholder)
    assert check(body) == ["Add a '### Results' answer under Testing."]


def test_testing_can_explain_a_check_that_could_not_run():
    body = BODY.replace("Built the docs and opened the updated example.", "Planned to run the browser demo tests.")
    body = body.replace("The example points to the correct table.", "Could not run WebKit because it was unavailable locally. The strict docs build passed.")
    assert check(body) == []


def test_contributing_example_passes_the_check():
    guide = (Path(__file__).resolve().parents[1] / "CONTRIBUTING.md").read_text(encoding="utf-8")
    body = guide.split("```markdown\n## Change type", 1)[1].split("\n```", 1)[0]
    body = "## Change type" + body
    paths = ("noweda/accessor.py", "changelog.d/issue-99999.md", "docs/plugins/missing.md", "tests/test_dataframe_methods.py")
    assert "Fixes #99999" in body
    assert paths[1] in body
    assert check_requirements(body, paths, BASE_CHANGELOG, BASE_CHANGELOG, added_notes=True) == []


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
