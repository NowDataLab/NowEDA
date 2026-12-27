from pathlib import Path

import pytest

from scripts.check_pr_requirements import RELEASE_MAINTAINER_ID, check_release_ownership, check_requirements


BASE_CHANGELOG = "# Changelog\n\n## Unreleased\n\n- Existing note.\n\n## [0.3.2]\n\n- Published note.\n"
BODY = """## Summary

Clarify the report output.

## Testing

Verified the example in CI.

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
    assert len(errors) == 4
    assert "Fill in the Summary section of the PR description." in errors
    assert "Fill in the Testing section of the PR description." in errors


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
