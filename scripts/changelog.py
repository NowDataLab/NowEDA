"""Show pending notes in MkDocs and collect them for release.

Maintainers run `python scripts/changelog.py --release` from the project root
after updating noweda/_version.py. Review the resulting docs/changelog.md and
commit it together with the removal of the collected files in changelog.d/.
"""

import argparse
from pathlib import Path
import re
import runpy


NOTES = Path("changelog.d")
HEADING = "## Unreleased\n"


def pending_notes(directory=NOTES):
    """Read one short Markdown bullet per file in a stable order."""
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise ValueError("changelog.d must be a regular directory.")
    notes = {}
    if directory.exists():
        for path in sorted(directory.iterdir()):
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.md", path.name):
                raise ValueError(f"Use a name like changelog.d/issue-123.md for {path.name!r}.")
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"{path} must be a regular Markdown file.")
            lines = path.read_text(encoding="utf-8").strip().splitlines()
            if len(lines) != 1 or not lines[0].startswith("- ") or not lines[0][2:].strip():
                raise ValueError(f"Write one bullet starting with '- ' in {path}.")
            note = lines[0][2:].strip()
            if note in notes.values():
                raise ValueError(f"Duplicate changelog entry in {path}.")
            notes[path] = note
    return notes


def render(markdown, notes):
    if not notes:
        return markdown
    if markdown.count(HEADING) != 1:
        raise ValueError("Expected one Unreleased section in docs/changelog.md.")
    bullets = "\n".join(f"- {note}" for note in notes.values())
    return markdown.replace(HEADING, f"{HEADING}\n{bullets}\n")


def on_page_markdown(markdown, page, config, **kwargs):
    """Render pending notes without modifying the checkout during docs builds."""
    if page.file.src_uri == "changelog.md":
        directory = Path(config["docs_dir"]).parent / NOTES
        return render(markdown, pending_notes(directory))
    return markdown


def collect_release(version):
    path = Path("docs/changelog.md")
    if path.is_symlink():
        raise ValueError("Refusing to overwrite a changelog symlink.")
    markdown = path.read_text(encoding="utf-8")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or f"## [{version}]" in markdown:
        raise ValueError("Set a new package version before collecting release notes.")
    notes = pending_notes()
    combined = render(markdown, notes)
    if combined.count(HEADING) != 1 or not combined.split(HEADING)[1].lstrip().startswith("- "):
        raise ValueError("No pending release notes found.")
    # Keep older PRs' inline bullets together with the new files.
    released = combined.replace(HEADING, f"{HEADING}\n---\n\n## [{version}]\n")
    path.write_text(released, encoding="utf-8")
    for note in notes:
        note.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true", required=True,
                        help="Move pending notes into the version in noweda/_version.py.")
    parser.parse_args()
    collect_release(runpy.run_path("noweda/_version.py")["__version__"])
