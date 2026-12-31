"""Decide whether a PR can wait for the nightly macOS wheel check."""

import os
from pathlib import Path, PurePosixPath
import subprocess


# Keep this list narrow. New modules and unfamiliar paths get platform coverage.
PORTABLE_FILES = {
    "README.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
    "noweda/comparison.py", "noweda/dtypes.py", "noweda/ml_recommendations.py",
    "noweda/ml_tasks.py", "noweda/ml_utils.py", "noweda/temporal_utils.py",
}
DOC_EXTENSIONS = {".md", ".png", ".svg", ".jpg", ".jpeg", ".gif", ".webp"}
# These examples run as notebook cells in check_installed_workflow.py.
TUTORIAL = "docs/examples/basic-eda.md"


def portable(path):
    if path in PORTABLE_FILES:
        return True
    suffix = PurePosixPath(path).suffix.lower()
    if path.startswith("changelog.d/"):
        return suffix == ".md"
    if path.startswith("docs/"):
        return path != TUTORIAL and suffix in DOC_EXTENSIONS
    return suffix == ".py" and path.startswith((
        "tests/", "browser_tests/", "noweda/insights/", "noweda/plugins/", "noweda/scoring/",
    ))


def can_skip_macos(raw_diff):
    # --no-renames makes both sides of a move visible. Reject symlinks,
    # submodules, executable changes and unrecognized or incomplete diffs.
    records = raw_diff.split("\0")
    if len(records) < 3 or records[-1] or len(records) % 2 != 1:
        return False
    for metadata, path in zip(records[::2], records[1::2]):
        modes = metadata.split()[:2]
        if modes not in ([":100644", "100644"], [":000000", "100644"], [":100644", "000000"]):
            return False
        if not portable(path):
            return False
    return True


if __name__ == "__main__":
    diff = subprocess.check_output(
        ["git", "diff", "--raw", "--no-renames", "-z", "HEAD^1", "HEAD"], text=True
    )
    skip = can_skip_macos(diff)
    print("macOS smoke test:", "nightly only" if skip else "required on this PR")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        print(f"skip_macos={str(skip).lower()}", file=output)
