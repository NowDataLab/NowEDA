"""Exercise the same pending notes in PR validation, docs and release preparation."""

import io
import os
from pathlib import Path
import shutil
import subprocess
import textwrap
from types import SimpleNamespace

import pytest

from scripts import check_release
from scripts.changelog import CHANGELOG, build_changelog, on_page_markdown, pending_notes, release_text, render, version_increased
from scripts.generate_badges import on_post_page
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


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], text=True, cwd=cwd).strip()


def commit(message):
    git("add", "-A")
    git("commit", "-qm", message)


def bump(version):
    Path("noweda/_version.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    commit(f"Release {version}")


@pytest.fixture
def repo(project, monkeypatch):
    monkeypatch.delenv("NOWEDA_BEFORE", raising=False)
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git("init", "-q")
    git("config", "user.name", "Changelog tests")
    git("config", "user.email", "test@example.invalid")
    git("symbolic-ref", "HEAD", "refs/heads/main")
    Path("noweda").mkdir()
    Path(".gitignore").write_text("/site/\n", encoding="utf-8")
    bump("1.0.0")
    return project


def build():
    config = {"docs_dir": str(CHANGELOG.parent.resolve()), "site_dir": str(Path("site").resolve())}
    page = SimpleNamespace(file=SimpleNamespace(src_uri="changelog.md"))
    result = on_page_markdown(BEFORE, page, config)
    page.markdown = result
    Path("site/assets").mkdir(parents=True, exist_ok=True)
    on_post_page("", page, config)
    assert not Path("site/changelog.md").exists()
    assert not git("status", "--porcelain")
    return result


def test_merges_collect_only_notes_present_at_the_version_bump(repo):
    (repo / "issue-3.md").write_text("- Add charts.\n", encoding="utf-8")
    (repo / "fix-csv.md").write_text("- Read CSV files.\n", encoding="utf-8")
    commit("Merge two contributions")
    preview = build()
    assert preview.index("Read CSV") < preview.index("Add charts") < preview.index("Older inline")
    assert CHANGELOG.read_text(encoding="utf-8") == BEFORE
    assert len(pending_notes()) == 2
    bump("1.0.1")
    released = build()
    assert released == preview.replace("## Unreleased\n", "## Unreleased\n\n---\n\n## [1.0.1]\n")
    assert released.endswith(PUBLISHED)
    assert build() == released
    badge = Path("site/badges/1.0.1.svg").read_bytes()
    assert b"pypi version 1.0.1" in badge
    assert Path("site/assets/pypi-version.svg").read_bytes() == badge

    (repo / "new.md").write_text("- Second release.\n", encoding="utf-8")
    commit("Merge a later correction")
    pending = build()
    assert pending.index("Second release.") < pending.index("## [1.0.1]")
    assert pending.count("- Add charts.") == 1
    bump("1.0.2")
    second = build()
    assert second.index("## [1.0.2]") < second.index("Second release.") < second.index("## [1.0.1]")
    assert second.endswith(released.split("## Unreleased")[1])
    assert Path("site/badges/1.0.1.svg").read_bytes() == badge
    assert b"1.0.2" in Path("site/assets/pypi-version.svg").read_bytes()
    assert len(pending_notes()) == 3


def test_merge_uses_target_branch_and_includes_notes_merged_while_release_was_open(repo):
    git("checkout", "-qb", "release")
    bump("1.0.1")
    bump("1.0.2")
    git("checkout", "-q", "main")
    (repo / "late.md").write_text("- Merged during review.\n", encoding="utf-8")
    commit("Merge concurrent note")
    git("merge", "-q", "--no-ff", "release", "-m", "Merge release")
    result = build()
    assert "1.0.1" not in result
    assert result.index("## [1.0.2]") < result.index("Merged during review.") < result.index("## [1.0.0]")
    assert check_notes("HEAD^1", ["noweda/_version.py"], "1.0.2", BEFORE, BEFORE) == []


@pytest.mark.parametrize("name, content", [
    ("entry.md", ""), ("entry.md", "  -  "), ("entry.md", "No bullet"),
    ("entry.md", "- One\n- Two"), ("entry.md", "  - Indented."), ("wrong.txt", "- Note."), ("Bad Name.md", "- Note."),
])
def test_invalid_note_is_never_consumed(project, name, content):
    entry = project / name
    entry.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        release_text(BEFORE, pending_notes(), "1.0.1")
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
    for entry in ("- Older inline note.", "- Original release."):
        assert check_notes("HEAD^1", ["docs/changelog.md"], None, BEFORE, BEFORE.replace(entry, "- Replacement."))
    assert inline(["docs/changelog.md", "changelog.d/other.md"])
    assert inline(["docs/changelog.md", "scripts/changelog.py"])
    monkeypatch.setattr("subprocess.check_output", lambda *a, **k: "scripts/changelog.py\n")
    assert inline(["docs/changelog.md"])


@pytest.mark.parametrize("version", ["0.9.9", "1.0.0", "1.00.1", "1.0", "v1.1.0", "1.0.１"])
def test_reject_malformed_or_old_version(version):
    with pytest.raises(ValueError, match="new package version"):
        release_text(BEFORE, {}, version)


@pytest.mark.parametrize("source", [
    BEFORE.replace("## Unreleased", "### Unreleased"),
    BEFORE.replace("## Unreleased", "## Unreleased\n\n## Unreleased"),
    BEFORE.replace("## [1.0.0]", "## [1.0.0"),
    BEFORE.replace("- Older inline note.", "An unformatted entry."),
    BEFORE.replace("- Older inline note.", "- Same.\n- Same."),
    BEFORE.replace("- Older inline note.", ""),
    BEFORE.replace("## Unreleased\n", "## Unreleased\r\n"),
])
def test_reject_malformed_or_empty_release(source):
    with pytest.raises(ValueError):
        release_text(source, {}, "1.0.1")


def test_docs_reject_fragment_that_repeats_inline_note(project):
    note = project / "fix.md"
    note.write_text("- Older inline note.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        render(BEFORE, pending_notes())
    assert note.exists()


def test_inline_only_with_dates_and_windows_line_endings():
    source = BEFORE.replace("[1.0.0]", "[1.0.9] — 2026-09-10").replace("\n", "\r\n")
    expected = source.replace("## Unreleased", "## Unreleased\r\n\r\n---\r\n\r\n## [1.0.10]")
    assert release_text(source, {}, "1.0.10") == expected


@pytest.mark.parametrize("delete", [False, True])
def test_modified_or_deleted_history_blocks_deployment(repo, delete):
    entry = repo / "entry.md"
    entry.write_text("- New chart.\n", encoding="utf-8")
    bump("1.0.1")
    build()
    published = Path("site/assets/pypi-version.svg").read_bytes()
    if delete:
        entry.unlink()
    else:
        entry.write_text("- Rewritten history.\n", encoding="utf-8")
    commit("Tamper with released note")
    with pytest.raises(ValueError, match="Published changelog notes changed"):
        build()
    assert Path("site/assets/pypi-version.svg").read_bytes() == published


def test_new_release_without_new_notes_is_rejected(repo):
    bump("1.0.1")
    bump("1.0.2")
    with pytest.raises(ValueError, match="No pending"):
        build()


def test_reverting_the_version_cannot_erase_an_automatic_release(repo):
    bump("1.0.1")
    bump("1.0.0")
    with pytest.raises(ValueError, match="downgrade"):
        build()


def test_late_inline_note_cannot_change_a_published_release(repo):
    bump("1.0.1")
    changed = BEFORE.replace("- Older inline note.", "- Older inline note.\n- Later change.")
    CHANGELOG.write_text(changed, encoding="utf-8")
    commit("Old branch edits the inline section")
    with pytest.raises(ValueError, match="historical changelog"):
        build_changelog(Path.cwd(), changed)


def test_shallow_checkout_cannot_misclassify_released_notes(repo, tmp_path):
    bump("1.0.1")
    shallow = tmp_path / "shallow"
    git("clone", "-q", "--depth=1", tmp_path.as_uri(), str(shallow))
    with pytest.raises(ValueError, match="full Git checkout"):
        build_changelog(shallow, BEFORE)


def test_version_file_is_never_executed(repo):
    Path("noweda/_version.py").write_text(
        '__version__ = "1.0.1"\nopen("side-effect", "w").close()\n', encoding="utf-8",
    )
    commit("Malformed version file")
    with pytest.raises(ValueError, match="literal"):
        build()
    assert not Path("side-effect").exists()


def test_release_pr_cannot_overwrite_history_or_remove_fragments(repo):
    entry = repo / "entry.md"
    entry.write_text("- A fix.\n", encoding="utf-8")
    commit("Merge fix")
    assert check_notes("HEAD", ["docs/changelog.md"], "1.0.1", BEFORE, BEFORE.replace(PUBLISHED, ""))
    entry.unlink()
    assert check_notes("HEAD", [entry.as_posix()], "1.0.1", BEFORE, BEFORE)


@pytest.mark.parametrize(("version", "increased"), [
    ("1.0.10", True), ("1.1.0", True), ("2.0.0", True), ("1.0.0", False), ("0.9.9", False),
])
def test_release_gate_uses_version_numbers_not_file_changes(repo, version, increased):
    Path("noweda/_version.py").write_text(f'__version__ = "{version}"  # comment\n', encoding="utf-8")
    commit("Edit the version file")
    assert version_increased(Path.cwd()) is increased


def test_comment_on_version_does_not_consume_later_note(repo):
    bump("1.0.1")
    (repo / "other.md").write_text("- Still pending.\n", encoding="utf-8")
    commit("Add another note")
    Path("noweda/_version.py").write_text('__version__ = "1.0.1"  # current\n', encoding="utf-8")
    commit("Update a comment")
    assert not version_increased(Path.cwd())
    result = build()
    assert result.index("Still pending") < result.index("## [1.0.1]")


def test_shallow_rebase_push_checks_the_actual_push_base(repo, monkeypatch, tmp_path):
    before = git("rev-parse", "HEAD")
    bump("1.0.1")
    (repo / "later.md").write_text("- Next update.\n")
    commit("Follow-up in the same push")
    shallow = tmp_path / "checkout"
    git("config", "uploadpack.allowFilter", "true")
    git("clone", "-q", "--depth=2", tmp_path.as_uri(), str(shallow))
    assert not version_increased(shallow)
    monkeypatch.setenv("NOWEDA_BEFORE", before)
    monkeypatch.setattr(check_release, "ROOT", shallow)
    monkeypatch.setattr(check_release, "published_files", lambda version: None)
    assert version_increased(shallow)
    for _ in range(2):  # Build and final recheck.
        output = io.StringIO()
        check_release.publication_status(check_release.release_version(), set(), output)
        assert output.getvalue() == "published=false\nrelease_version=1.0.1\n"
    monkeypatch.setenv("NOWEDA_BEFORE", git("rev-parse", "HEAD^1"))
    assert not version_increased(shallow)


@pytest.mark.parametrize("before", ["", "0" * 40, "main", "HEAD^1", "--all"])
def test_invalid_push_base_cannot_publish(repo, monkeypatch, before):
    bump("1.0.1")
    monkeypatch.setenv("NOWEDA_BEFORE", before)
    with pytest.raises(ValueError, match="pre-push"):
        version_increased(Path.cwd())


def test_docs_wait_for_both_files_and_include_concurrent_merges(repo, monkeypatch):
    bump("1.0.1")
    release = git("rev-parse", "HEAD")
    (repo / "later.md").write_text("- After release.\n")
    commit("Another merge during the upload")
    monkeypatch.setattr(check_release, "ROOT", Path.cwd())
    pauses = []
    monkeypatch.setattr(check_release.time, "sleep", pauses.append)
    source = "noweda-1.0.1.tar.gz"
    wheel = "noweda-1.0.1-py3-none-any.whl"
    for partial in [None, {source}, {wheel}, {source, wheel.replace("1.0.1", "1.0.0")}]:
        monkeypatch.setattr(check_release, "published_files", lambda version: partial)
        assert not check_release.docs_revision("")
    assert not pauses
    with pytest.raises(RuntimeError, match="both distributions"):
        check_release.docs_revision(release)
    assert 0 < len(pauses) < 10
    states = iter([None, {wheel}, {source, wheel}])
    monkeypatch.setattr(check_release, "published_files", lambda version: next(states))
    assert check_release.docs_revision(release) == git("rev-parse", "HEAD")
    assert build().index("After release.") < build().index("## [1.0.1]")
    bump("1.0.2")
    monkeypatch.setattr(check_release, "published_files", lambda version: {source, wheel})
    assert not check_release.docs_revision(release)


@pytest.mark.skipif(not shutil.which("bash"), reason="The deploy job runs on Ubuntu.")
def test_retry_cannot_overwrite_a_newer_site(repo):
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/docs.yml"
    step = textwrap.dedent(workflow.read_text().split("      - name: Deploy to GitHub Pages\n        run: |\n")[1])
    # Exercise the real deployment guard, replacing the external command only.
    script = 'function mkdocs() { echo "would deploy"; }\n' + step

    def retry():
        git("update-ref", "refs/remotes/origin/main", "HEAD")
        previous = git("rev-parse", "HEAD")
        git("checkout", "-q", "--detach", "HEAD^")
        result = subprocess.check_output(
            ["bash", "-e", "-c", script], text=True, env=dict(os.environ, GITHUB_RUN_ATTEMPT="2"),
        )
        git("checkout", "-q", "main")
        assert git("rev-parse", "HEAD") == previous
        return result.strip()

    Path("unrelated.txt").write_text("No site changes")
    commit("Unrelated edit")
    assert retry() == "would deploy"
    (repo / "later.md").write_text("- Later fix.\n")
    commit("More release notes")
    assert not retry()
    bump("1.0.1")
    assert not retry()
