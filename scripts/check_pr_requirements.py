"""Check the pull request checklist against the change GitHub is testing."""

import ast
import json
import os
import re
import subprocess
from collections import Counter
from functools import partial
from pathlib import Path

if __package__:
    from .changelog import NOTES, pending_notes
else:
    from changelog import NOTES, pending_notes

CHANGELOG = "docs/changelog.md"
VERSION_FILE = "noweda/_version.py"
PACKAGE_FILES = {"pyproject.toml", "setup.py", "MANIFEST.in"}
RELEASE_MAINTAINER_ID = 55808718  # GitHub account codewithdaniel1.
DEPENDABOT_ID = 49699333  # GitHub account dependabot[bot].
REQUIREMENTS_FILES = {"requirements-checks.txt", "requirements-quality.txt", "browser_tests/requirements.txt"}
WORKFLOW_FILE = re.compile(r"\.github/workflows/[^/]+\.ya?ml")
ACTION_REF = re.compile(
    r"^(?P<action>[ \t]*(?:-[ \t]+)?uses:[ \t]+(?P<quote>['\"]?)"
    r"[\w.-]+/[\w.-]+(?:/[\w.-]+)*@)[\w./-]+(?P=quote)(?:[ \t]+#[ \t]+v[\w.-]+)?[ \t]*$",
    re.MULTILINE,
)
VERSION_SPEC = r"(?:===|==|!=|<=|>=|~=|<|>)[ \t]*[\w.*!+-]+"
REQUIREMENT_VERSION = re.compile(
    rf"^(?P<name>[ \t]*[\w.-]+(?:\[[\w., \t-]+\])?)"
    rf"[ \t]*{VERSION_SPEC}(?:[ \t]*,[ \t]*{VERSION_SPEC})*(?=[ \t]*(?:[;#]|$))",
    re.MULTILINE,
)
ISSUE_REFERENCE = re.compile(
    r"(?<![\w#])(?:[\w.-]+/[\w.-]+)?#[1-9]\d*\b"
    r"|https://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/[1-9]\d*\b",
    re.IGNORECASE,
)
TEST_FILE = re.compile(r"(?:browser_tests|tests)/(?:[\w-]+/)*test_[\w-]+\.py")
TEST_REFERENCE = re.compile(
    rf"`?({TEST_FILE.pattern})(?:::[\w.-]+)*(?:\[[^\n\]]+\]|:\d+)?`?:?\s+(.+)",
    re.DOTALL,
)
PLACEHOLDER_ANSWERS = {"", "none", "n/a", "na", "tbd", "todo", "-", "—", "not run", "not tested", "pending"}
CHANGE_DETAILS = {
    "bug fix": ("Reproduction", "Before", "Expected behavior"),
    "feature": ("Use case", "Usage example"),
    "documentation": ("Review notes",),
    "maintenance": ("Affected workflow",),
    "release": ("Release version", "Release highlights"),
}


def sections(body, level=2):
    """Collect review headings while preserving fenced reproduction and example code."""
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    heading = re.compile(rf" {{0,3}}{'#' * level}[ \t]+(.+?)\s*$")
    fence = None
    content = None
    found = {}
    for line in body.splitlines():
        marker = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if marker:
            run, suffix = marker.groups()
            if fence is None:
                fence = run
            elif run.startswith(fence) and not suffix.strip():
                fence = None
        match = heading.fullmatch(line) if fence is None else None
        if match:
            content = []
            found[match[1].casefold()] = content
        elif content is not None:
            content.append(line)
    return {title: "\n".join(lines).strip() for title, lines in found.items()}


def has_description(answer):
    for line in answer.splitlines():
        if re.match(r"^\s*(?:`{3,}|~{3,})", line):
            continue
        stripped = re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", line)
        if stripped.strip().casefold().rstrip(".") not in PLACEHOLDER_ANSWERS:
            return True
    return False


def fields(section):
    return {
        key.strip().lower(): value.strip()
        for key, value in re.findall(r"^([A-Za-z][A-Za-z ]*):([^\n]*)$", section, flags=re.M)
    }


def changelog_entries(changelog, heading):
    match = re.search(
        rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^##[ \t]|\Z)",
        changelog, re.M | re.S,
    )
    entries = re.findall(r"^-[ \t]+(\S.*)$", match[1], re.M) if match else []
    return Counter(entry.strip() for entry in entries)


def _release_version(source):
    """Read one literal version without executing code from the pull request."""
    try:
        statements = ast.parse(source).body
    except SyntaxError:
        return None
    if len(statements) != 1 or not isinstance(statements[0], ast.Assign):
        return None
    assignment = statements[0]
    if len(assignment.targets) != 1 or not isinstance(assignment.targets[0], ast.Name):
        return None
    if assignment.targets[0].id != "__version__" or not isinstance(assignment.value, ast.Constant):
        return None
    value = assignment.value.value
    if isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        return tuple(map(int, value.split(".")))
    return None


def _test_cases(source):
    """Compare test code and parametrization without running a contributor's files."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    cases = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            if ast.get_docstring(node) is not None:
                node.body = node.body[1:]
            cases.add(ast.dump(node))
    return cases


def has_regression_coverage(testing, changed_paths, base=None):
    """A regression test can be part of the fix or already in the suite."""
    tests = [
        path for path in changed_paths
        if TEST_FILE.fullmatch(path) and Path(path).is_file() and not Path(path).is_symlink()
    ]
    for path in tests:
        if base is None:
            return True
        previous = subprocess.run(
            ["git", "show", f"{base}:{path}"], capture_output=True, text=True,
        )
        if _test_cases(Path(path).read_text(encoding="utf-8")) - _test_cases(previous.stdout):
            return True
    explanation = testing.get("regression coverage", "")
    match = TEST_REFERENCE.fullmatch(explanation)
    if not match or not Path(match[1]).is_file() or Path(match[1]).is_symlink():
        return False
    return has_description(match[2].strip(" \t\n`:-–—."))


def check_release_ownership(pull_request, changed_paths):
    if VERSION_FILE not in changed_paths:
        return []
    maintainer = (pull_request.get("user") or {}).get("id") == RELEASE_MAINTAINER_ID
    head_repo = (pull_request.get("head") or {}).get("repo") or {}
    base_repo = (pull_request.get("base") or {}).get("repo") or {}
    if maintainer and head_repo.get("id") and head_repo["id"] == base_repo.get("id"):
        return []
    return [f"Changes to {VERSION_FILE} belong in a release PR opened by the maintainer from this repository."]


def is_dependabot_update(pull_request):
    author = pull_request["user"]
    head = pull_request["head"]
    head_repo = head.get("repo") or {}
    base_repo = pull_request["base"]["repo"]
    return (
        author.get("id") == DEPENDABOT_ID
        and author.get("login") == "dependabot[bot]"
        and author.get("type") == "Bot"
        and head_repo.get("id") is not None
        and head_repo["id"] == base_repo["id"]
        and head["ref"].startswith("dependabot/")
    )


def _without_project_dependency_versions(source):
    # The PR requirements job uses Python 3.11. NowEDA also tests on older Python.
    import tomllib

    metadata = tomllib.loads(source)
    project = metadata.get("project", {})
    dependency_lists = [
        (project, "dependencies"),
        (metadata.get("build-system", {}), "requires"),
    ]
    optional = project.get("optional-dependencies", {})
    dependency_lists.extend((optional, group) for group in optional)
    for table, key in dependency_lists:
        if key in table:
            table[key] = [REQUIREMENT_VERSION.sub(r"\g<name>", item) for item in table[key]]
    return metadata


def check_dependabot_changes(base, changed_paths):
    summary = subprocess.check_output(["git", "diff", "--summary", "--no-renames", base, "HEAD"], text=True)
    if summary or not changed_paths:
        return ["Dependabot PRs must update existing dependency files without changing file modes."]

    errors = []
    for path in changed_paths:
        if path == "pyproject.toml":
            normalize = _without_project_dependency_versions
        elif path in REQUIREMENTS_FILES:
            normalize = partial(REQUIREMENT_VERSION.sub, r"\g<name>")
        elif WORKFLOW_FILE.fullmatch(path):
            normalize = partial(ACTION_REF.sub, r"\g<action>*\g<quote>")
        else:
            errors.append(f"Dependabot PRs cannot change {path}.")
            continue

        before = subprocess.check_output(["git", "show", f"{base}:{path}"], text=True)
        after = subprocess.check_output(["git", "show", f"HEAD:{path}"], text=True)
        try:
            versions_only = normalize(before) == normalize(after)
        except (ValueError, TypeError, AttributeError):
            versions_only = False
        if not versions_only:
            errors.append(f"Dependabot may only change existing dependency versions in {path}.")
    return errors


def check_requirements(body, changed_paths, base_changelog, candidate_changelog, *,
                       release_version=None, base=None, added_notes=False):
    errors = []
    content = sections(body)
    change_type = content.get("change type", "").casefold()
    if change_type not in CHANGE_DETAILS:
        errors.append("In Change type, choose Bug fix, Feature, Documentation, Maintenance, or Release.")
    elif VERSION_FILE in changed_paths and change_type != "release":
        errors.append(f"Changes to {VERSION_FILE} require the Release change type.")

    for label in ("Problem", "Summary", "User impact", "Documentation"):
        if not has_description(content.get(label.lower(), "")):
            errors.append(f"Fill in the {label} section of the PR description.")

    issue = content.get("related issue", "")
    if issue.casefold().rstrip(".") not in {"none", "no existing issue"} and not ISSUE_REFERENCE.search(issue):
        errors.append("In Related issue, link a GitHub issue or PR, or write No existing issue.")

    details = sections(content.get("change details"), level=3)
    for label in CHANGE_DETAILS.get(change_type, ()):
        if not has_description(details.get(label.lower(), "")):
            errors.append(f"Add a '### {label}' answer under Change details for a {change_type} PR.")
    if change_type == "release" and release_version and details.get("release version") != release_version:
        errors.append(f"In Release version, enter {release_version} to match {VERSION_FILE}.")

    testing = sections(content.get("testing"), level=3)
    for label in ("Checks", "Results"):
        if not has_description(testing.get(label.lower(), "")):
            errors.append(f"Add a '### {label}' answer under Testing.")
    if change_type == "bug fix" and not has_regression_coverage(testing, changed_paths, base):
        errors.append(
            "Add or update a regression test for this bug fix, or add '### Regression coverage' "
            "under Testing with an existing test file path followed by what it checks."
        )

    changelog = fields(content.get("changelog", ""))
    status = changelog.get("status", "").lower()
    if status == "added":
        new_entries = (
            changelog_entries(candidate_changelog, "Unreleased")
            - changelog_entries(base_changelog, "Unreleased")
        )
        release_notes = False
        if release_version and VERSION_FILE in changed_paths:
            heading = f"[{release_version}]"
            release_notes = (
                not changelog_entries(base_changelog, heading)
                and bool(changelog_entries(candidate_changelog, heading))
            )
        if release_version:
            if CHANGELOG not in changed_paths or not release_notes:
                errors.append(f"Add release notes under [{release_version}] in {CHANGELOG}.")
        elif not added_notes and not (CHANGELOG in changed_paths and new_entries):
            errors.append("Add a new Markdown file with one bullet in changelog.d/.")
    elif status == "not needed":
        if added_notes or CHANGELOG in changed_paths:
            errors.append("Use Status: Added for changelog changes.")
        elif any(path.startswith("noweda/") or path in PACKAGE_FILES for path in changed_paths):
            errors.append("Package changes require a new entry in changelog.d/.")
        elif not has_description(changelog.get("reason", "")):
            errors.append("Explain why the changelog entry is not needed.")
    else:
        errors.append("Set Changelog status to Added or Not needed.")

    disclosure = content.get("ai assistance", "")
    ai = fields(disclosure)
    used_ai = ai.get("used ai", "").lower()
    if used_ai not in {"yes", "no"}:
        errors.append("Answer Yes or No in the Used AI field.")
    elif used_ai == "yes":
        blank_answers = {"", "none", "n/a", "na"}
        if ai.get("tools", "").lower() in blank_answers:
            errors.append("Name the AI tools used in the Tools field.")
        model_lines = re.findall(r"^Models:[ \t]*([^\n]*)$", disclosure, re.I | re.M)
        models = {
            label.strip().lower() for line in model_lines for label in re.split(r"[,;]", line)
        } - blank_answers
        if not models:
            errors.append("Name the AI models used. If a model was hidden, write model not disclosed.")
        elif "gpt-6" in models:
            errors.append("Use the full GPT-6 label, such as GPT-6 Sol, or write GPT-6 (variant not shown).")
        if ai.get("scope", "").lower() in blank_answers:
            errors.append("Describe what the AI tools helped with in the Scope field.")

    return errors


def check_notes(base, changed_paths, release_version, before, after):
    changed = {p for p in changed_paths if p == str(NOTES) or p.startswith(f"{NOTES}/")}
    if CHANGELOG in changed_paths and not release_version:
        # PRs that predate the new policy can finish with their inline entry.
        # The second parent of GitHub's test merge is the contributor's branch.
        new_policy = subprocess.check_output(
            ["git", "ls-tree", "--name-only", "HEAD^2", "--", "scripts/changelog.py"], text=True,
        )
        if new_policy or changed or "scripts/changelog.py" in changed_paths:
            return ["Leave docs/changelog.md for releases. Add a new file in changelog.d/ instead."]
    if not changed and not release_version:
        return []

    previous = set(subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", "--name-only", base, "--", str(NOTES)], text=True,
    ).split("\0")) - {""}
    notes = pending_notes()
    if not release_version:
        if changed & previous or not changed.issubset({p.as_posix() for p in notes}):
            return ["Add a new changelog.d/ file. Leave existing notes in place for release."]
        inline = changelog_entries(before, "Unreleased")
        if any(note in inline for note in notes.values()):
            return ["A pending note duplicates an existing Unreleased entry."]
        return []

    released = changelog_entries(after, f"[{release_version}]")
    expected = changelog_entries(before, "Unreleased")
    for path in previous:
        note = subprocess.check_output(["git", "show", f"{base}:{path}"], text=True)
        expected[note.strip()[2:].strip()] += 1
    if (notes or changelog_entries(after, "Unreleased")
            or any(released[note] != count for note, count in expected.items())):
        return ["Collect every pending note once under the new version with python scripts/changelog.py --release."]
    return []


def check_contributor_pr(pull_request, base, changed_paths):
    base_changelog = subprocess.check_output(["git", "show", f"{base}:{CHANGELOG}"], text=True)
    changelog = Path(CHANGELOG)
    candidate_changelog = changelog.read_text(encoding="utf-8") if changelog.is_file() else ""
    release_version = None
    if VERSION_FILE in changed_paths:
        previous = _release_version(subprocess.check_output(["git", "show", f"{base}:{VERSION_FILE}"], text=True))
        path = Path(VERSION_FILE)
        candidate = _release_version(path.read_text(encoding="utf-8")) if path.is_file() and not path.is_symlink() else None
        if not previous or not candidate:
            return [f"Keep one literal __version__ assignment in {VERSION_FILE} using major.minor.patch."]
        if candidate <= previous:
            return [f"The release version in {VERSION_FILE} must increase."]
        release_version = ".".join(map(str, candidate))
    try:
        errors = check_notes(base, changed_paths, release_version, base_changelog, candidate_changelog)
    except (OSError, ValueError) as error:
        return [str(error)]
    added_notes = not release_version and any(p.startswith(f"{NOTES}/") for p in changed_paths)
    return errors + check_requirements(
        pull_request["body"], changed_paths, base_changelog, candidate_changelog,
        release_version=release_version, base=base, added_notes=added_notes,
    )


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    pull_request = event["pull_request"]
    # On pull_request, checkout uses GitHub's merge commit. Its first parent is the base.
    base = "HEAD^1"
    raw_diff = subprocess.check_output(
        ["git", "diff", "--raw", "--no-renames", "-z", base, "HEAD"], text=True
    ).split("\0")[:-1]
    # With rename detection disabled, raw diff records alternate metadata and path.
    changed_paths = raw_diff[1::2]
    errors = check_release_ownership(pull_request, changed_paths)
    if is_dependabot_update(pull_request):
        errors.extend(check_dependabot_changes(base, changed_paths))
        success = "Verified Dependabot author and dependency-only changes."
    else:
        errors.extend(check_contributor_pr(pull_request, base, changed_paths))
        success = "PR review details, changelog, AI disclosure, and release ownership checks passed."
    for error in errors:
        print(f"::error::{error}")
    if not errors:
        print(success)
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
