"""Check the pull request checklist against the change GitHub is testing."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess


CHANGELOG = "docs/changelog.md"
PACKAGE_FILES = {"pyproject.toml", "setup.py", "MANIFEST.in"}


def sections(body):
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    parts = re.split(r"^##[ \t]+([^\n]+)$", body, flags=re.M)
    return {title.strip().lower(): content.strip()
            for title, content in zip(parts[1::2], parts[2::2])}


def fields(section):
    return {
        key.strip().lower(): value.strip()
        for key, value in re.findall(r"^([A-Za-z][A-Za-z ]*):([^\n]*)$", section, flags=re.M)
    }


def unreleased_entries(changelog):
    match = re.search(r"^## Unreleased[ \t]*\n(.*?)(?=^##[ \t]|\Z)", changelog, re.M | re.S)
    entries = re.findall(r"^-[ \t]+(\S.*)$", match[1], re.M) if match else []
    return Counter(entry.strip() for entry in entries)


def check_requirements(body, changed_paths, base_changelog, candidate_changelog):
    errors = []
    content = sections(body)
    for label in ("Summary", "Testing"):
        if not content.get(label.lower()):
            errors.append(f"Fill in the {label} section of the PR description.")

    changelog = fields(content.get("changelog", ""))
    status = changelog.get("status", "").lower()
    if status == "added":
        new_entries = unreleased_entries(candidate_changelog) - unreleased_entries(base_changelog)
        if CHANGELOG not in changed_paths or not new_entries:
            errors.append(f"Add a bullet under Unreleased in {CHANGELOG} for Changelog status Added.")
    elif status == "not needed":
        if any(path.startswith("noweda/") or path in PACKAGE_FILES for path in changed_paths):
            errors.append(f"Package changes require a new Unreleased entry in {CHANGELOG}.")
        elif not changelog.get("reason"):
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


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    # On pull_request, checkout uses GitHub's merge commit. Its first parent is the base.
    base = "HEAD^1"
    changed_paths = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"], text=True
    ).split("\0")
    base_changelog = subprocess.check_output(["git", "show", f"{base}:{CHANGELOG}"], text=True)
    changelog = Path(CHANGELOG)
    candidate_changelog = changelog.read_text(encoding="utf-8") if changelog.is_file() else ""
    errors = check_requirements(
        event["pull_request"]["body"], changed_paths, base_changelog, candidate_changelog,
    )
    for error in errors:
        print(f"::error::{error}")
    if not errors:
        print("PR description, changelog, and AI disclosure checks passed.")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
