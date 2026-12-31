"""Exercise the same pending notes in PR validation, docs and release preparation."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.changelog import collect_release, on_page_markdown, pending_notes
from scripts.check_pr_requirements import check_notes


UNRELEASED = "# Changelog\n\n## Unreleased\n\n- Older inline note.\n\n---\n\n"
PUBLISHED = "## [1.0.0]\n\n- Original release.\n"
BEFORE = UNRELEASED + PUBLISHED


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("docs").mkdir()
    Path("docs/changelog.md").write_text(BEFORE, encoding="utf-8")
    notes = Path("changelog.d")
    notes.mkdir()
    return notes


def test_docs_and_release_preserve_older_entries(project):
    page = SimpleNamespace(src_uri="changelog.md")
    config = {"docs_dir": str(Path("docs").resolve())}
    changelog = Path("docs/changelog.md")
    (project / "issue-3.md").write_text("- Add charts.\n", encoding="utf-8")
    (project / "fix-csv.md").write_text("- Read CSV files.\n", encoding="utf-8")
    preview = on_page_markdown(BEFORE, SimpleNamespace(file=page), config)
    assert preview.index("Read CSV") < preview.index("Add charts") < preview.index("Older inline")
    assert changelog.read_text(encoding="utf-8") == BEFORE
    assert len(pending_notes()) == 2

    collect_release("1.0.1")
    released = changelog.read_text(encoding="utf-8")
    assert released == preview.replace("## Unreleased\n", "## Unreleased\n\n---\n\n## [1.0.1]\n")
    assert released.endswith(PUBLISHED)
    assert pending_notes() == {}
    with pytest.raises(ValueError, match="new package version"):
        collect_release("1.0.1")


@pytest.mark.parametrize("name, content", [
    ("entry.md", ""), ("entry.md", "  -  "), ("entry.md", "No bullet"),
    ("entry.md", "- One\n- Two"), ("wrong.txt", "- Note."), ("Bad Name.md", "- Note."),
])
def test_invalid_note_is_never_consumed(project, name, content):
    entry = project / name
    entry.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        collect_release("1.0.1")
    assert entry.read_text(encoding="utf-8") == content
    assert Path("docs/changelog.md").read_text(encoding="utf-8") == BEFORE


def test_symlink_cannot_supply_a_note(project):
    try:
        (project / "entry.md").symlink_to(Path("../docs/changelog.md"))
    except OSError:
        pytest.skip("Creating symlinks requires permission on some Windows installations")
    with pytest.raises(ValueError, match="regular Markdown file"):
        pending_notes()


def test_only_fresh_distinct_notes_count(project, monkeypatch):
    monkeypatch.setattr("subprocess.check_output", lambda *a, **k: "changelog.d/existing.md\0")
    existing = project / "existing.md"
    new = project / "new.md"
    existing.write_text("- Existing file.\n", encoding="utf-8")
    new.write_text("- New feature.\n", encoding="utf-8")

    def check(path):
        return check_notes("HEAD^1", [path.as_posix()], None, BEFORE, BEFORE)

    assert check(new) == []
    assert check(existing)
    new.write_text("- Older inline note.\n", encoding="utf-8")
    assert check(new)
    new.write_text("- Existing file.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        check(new)
    existing.unlink()
    assert check(existing)


def test_only_pre_transition_branches_can_add_inline_notes(monkeypatch):
    def inline(paths):
        return check_notes("HEAD^1", paths, None, BEFORE, BEFORE)

    monkeypatch.setattr("subprocess.check_output", lambda *a, **k: "")
    assert inline(["docs/changelog.md"]) == []
    assert inline(["docs/changelog.md", "changelog.d/other.md"])
    assert inline(["docs/changelog.md", "scripts/changelog.py"])
    monkeypatch.setattr("subprocess.check_output", lambda *a, **k: "scripts/changelog.py\n")
    assert inline(["docs/changelog.md"])


def test_release_requires_all_pending_and_inline_notes_exactly_once(project, monkeypatch):
    def git(args, **kwargs):
        if args[1] == "ls-tree":
            return "changelog.d/entry.md\0"
        assert args[-1] == "HEAD^1:changelog.d/entry.md"
        return "- Read CSV files.\n"

    monkeypatch.setattr("subprocess.check_output", git)
    entry = project / "entry.md"
    entry.write_text("- Read CSV files.\n", encoding="utf-8")
    changes = ["docs/changelog.md", "noweda/_version.py", "changelog.d/entry.md"]

    def check(after):
        return check_notes("HEAD^1", changes, "1.0.1", BEFORE, after)

    collect_release("1.0.1")
    after = Path("docs/changelog.md").read_text(encoding="utf-8")
    assert check(after) == []
    assert check(after.replace("- Older inline note.", ""))
    assert check(after.replace("- Read CSV files.", ""))
    assert check(after.replace("- Read CSV files.", "- Read CSV files.\n- Read CSV files."))
    entry.write_text("- Read CSV files.\n", encoding="utf-8")
    assert check(after)
