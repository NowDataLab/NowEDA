"""Rebuild the public changelog from release commits and their note files.

A change to noweda/_version.py on the first-parent history of main freezes the
notes present at that commit. All later additions remain under Unreleased.
The checkout is read-only, so repeated deployments produce the same history.
"""

import ast
import os
from pathlib import Path
import re
import subprocess


NOTES = Path("changelog.d")
CHANGELOG = Path("docs/changelog.md")
VERSION_FILE = "noweda/_version.py"
HEADING = "## Unreleased\n"
UNRELEASED = re.compile("^" + re.escape(HEADING), re.MULTILINE)
SECTION = re.compile(r"^##[ \t]+(.*)$", re.MULTILINE)
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def _version_numbers(value):
    if isinstance(value, str) and re.fullmatch(VERSION, value):
        return tuple(map(int, value.split(".")))
    return None


def parse_release_version(source):
    """Read one literal version without executing code from the checkout."""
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
    return _version_numbers(assignment.value.value)


def _read_note(path):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.md", path.name):
        raise ValueError(f"Use a name like changelog.d/issue-123.md for {path.name!r}.")
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError(f"{path} must be a regular Markdown file.")
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) != 1 or not lines[0].startswith("- ") or not lines[0][2:].strip():
        raise ValueError(f"Write one bullet starting with '- ' in {path}.")
    return lines[0][2:].strip()


def pending_notes(directory=NOTES):
    """Read one short Markdown bullet per file in a stable order."""
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise ValueError("changelog.d must be a regular directory.")
    notes = {}
    seen = set()
    if directory.exists():
        for path in sorted(directory.iterdir()):
            note = _read_note(path)
            if note in seen:
                raise ValueError(f"Duplicate changelog entry in {path}.")
            seen.add(note)
            notes[path] = note
    return notes


def _unreleased(markdown):
    titles = list(SECTION.finditer(markdown))
    if (not titles or not UNRELEASED.match(markdown, titles[0].start())
            or any(title[1].strip().lower() == "unreleased" for title in titles[1:])):
        raise ValueError("Expected one Unreleased section in docs/changelog.md.")
    end = titles[1].start() if len(titles) > 1 else len(markdown)
    section = markdown[titles[0].end():end].strip("\n")
    return re.sub(r"(?m)^---\s*\Z", "", section).rstrip()


def render(markdown, notes):
    """Use the same validation and ordering for the website and release."""
    seen = set(notes.values())
    if len(seen) != len(notes):
        raise ValueError("Duplicate changelog entries in changelog.d/.")
    for line in _unreleased(markdown).splitlines():
        if not line.strip():
            continue
        if not line.startswith("- ") or not line[2:].strip():
            raise ValueError("Expected one bullet per line under Unreleased.")
        entry = line[2:].strip()
        if entry in seen:
            raise ValueError(f"Duplicate changelog entry under Unreleased: {entry}")
        seen.add(entry)
    if not notes:
        return markdown
    bullets = "\n".join(f"- {note}" for note in notes.values())
    return UNRELEASED.sub(lambda _: f"{HEADING}\n{bullets}\n", markdown, count=1)


def release_text(original, notes, version):
    """Build the release in memory for publication and PR validation."""
    markdown = original.replace("\r\n", "\n")
    if "\r" in markdown or ("\r\n" in original and "\n" in original.replace("\r\n", "")):
        raise ValueError("Use consistent LF or CRLF line endings in docs/changelog.md.")
    combined = render(markdown, notes)
    candidate = _version_numbers(version)
    if not candidate:
        raise ValueError("Set a new package version using major.minor.patch.")
    for title in SECTION.findall(markdown)[1:]:
        match = re.fullmatch(rf"\[({VERSION})\](?:[ \t]+.*)?", title)
        if not match:
            raise ValueError(f"Invalid version heading in docs/changelog.md: {title}")
        if candidate <= _version_numbers(match[1]):
            raise ValueError("Set a new package version higher than every published version.")
    if not _unreleased(combined):
        raise ValueError("No pending release notes found.")
    released = UNRELEASED.sub(f"{HEADING}\n---\n\n## [{version}]\n", combined, count=1)
    return released.replace("\n", "\r\n") if "\r\n" in original else released


def _git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True, encoding="utf-8")


def current_version(root):
    path = root / VERSION_FILE
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular {VERSION_FILE} file.")
    version = parse_release_version(path.read_text(encoding="utf-8"))
    if not version:
        raise ValueError("Expected one literal major.minor.patch version.")
    return version


def version_increased(root):
    """Compare both ends of the push, even on a rebase merge or a rerun."""
    before = os.environ.get("NOWEDA_BEFORE")
    if before is None:
        before = "HEAD^1"  # Local, single-commit check.
    else:
        if not re.fullmatch(r"[0-9a-f]{40}", before) or before == "0" * 40:
            raise ValueError("Missing or invalid pre-push commit.")
        # A two-commit checkout normally has the base. Fetch only the missing
        # commit for a multi-commit push, never the moving tip of main.
        if subprocess.run(["git", "-C", str(root), "cat-file", "-e", before]).returncode:
            _git(root, "fetch", "--no-tags", "--depth=1", "--filter=blob:none", "origin", before)
    previous = parse_release_version(_git(root, "show", f"{before}:{VERSION_FILE}"))
    if not previous:
        raise ValueError("Expected one literal major.minor.patch version in each revision.")
    return current_version(root) > previous


def _releases(root, baseline):
    """Walk only version changes on the target branch, ignoring side-branch bumps."""
    commits = _git(root, "log", "--first-parent", "--format=%H", "--", VERSION_FILE)
    releases = []
    found_baseline = False
    for commit in commits.splitlines():
        version = parse_release_version(_git(root, "show", f"{commit}:{VERSION_FILE}"))
        if not version:
            raise ValueError(f"Invalid version in {commit}.")
        if version == baseline:
            found_baseline = True
            continue
        if found_baseline:
            if version > baseline:
                raise ValueError("A downgrade cannot reset the published changelog.")
            break
        number = ".".join(map(str, version))
        if releases and releases[-1][1] == number:
            # A comment edit must not move a release boundary past later notes.
            releases.pop()
        releases.append((commit, number))
    if not found_baseline:
        raise ValueError("Incomplete release history. A full Git checkout is required to build the changelog.")
    return reversed(releases)


def build_changelog(root, markdown):
    """Reconstruct every release newer than the checked-in historical changelog."""
    version = current_version(root)
    latest = re.search(rf"^## \[({VERSION})\](?:[ \t].*)?$", markdown, re.MULTILINE)
    if not latest:
        raise ValueError("Expected a literal package version and a published changelog heading.")
    baseline = _version_numbers(latest[1])
    notes = {path.name: entry for path, entry in pending_notes(root / NOTES).items()}
    last = baseline
    for commit, number in _releases(root, baseline):
        if last == baseline and _git(root, "diff", "--name-only", commit, "--", str(CHANGELOG)):
            raise ValueError("The historical changelog changed after release. Add a new file in changelog.d/.")
        # Never rewrite a published note from a later edit or deletion.
        changed = _git(root, "diff", "--no-renames", "--name-only", "--diff-filter=MDT",
                       commit, "--", str(NOTES))
        if changed:
            raise ValueError(f"Published changelog notes changed since {number}: {changed.strip()}")
        files = _git(root, "ls-tree", "-r", "-z", "--name-only", commit, "--", str(NOTES))
        names = {Path(path).name for path in files.split("\0") if path}
        entries = {name: notes.pop(name) for name in sorted(names.intersection(notes))}
        markdown = release_text(markdown, entries, number)
        last = _version_numbers(number)
    if last != version:
        raise ValueError("The working version does not match the latest release commit.")
    return render(markdown, notes)


def on_page_markdown(markdown, page, config, **kwargs):
    """Render the changelog directly in MkDocs, with no checkout writes."""
    if page.file.src_uri == "changelog.md":
        return build_changelog(Path(config["docs_dir"]).parent, markdown)
    return markdown
