# Contributing to NowEDA

The [Code of Conduct](CODE_OF_CONDUCT.md) applies to all project spaces.

Use a pull request for changes to `main`. Keep each PR focused and describe
the change and why it matters. For a bug fix, include a small regression test
that exercises the normal entry point when the existing tests miss the bug.
For a new feature or behavior change, update the relevant example and docs.

Maintainers handle version bumps in separate release PRs and publish to PyPI.
PR CI checks that version changes come from the release maintainer.

## Your first pull request

Read the [Code of Conduct](CODE_OF_CONDUCT.md), then use the
[Quick Start](https://nowdatalab.github.io/NowEDA/quickstart/) to try the
package. Open a focused PR against `main` and complete the PR template.

Until your first PR merges, the daily Repository Health workflow welcomes you
once on your earliest open PR targeting `main`, including drafts. If you close
that PR without merging it, a new PR can receive its own welcome. The comment
links to this guide, the Code of Conduct, the PR checklist, and the Quick Start.
Reply with a short introduction if you’d like.

## Before requesting review

- **Summary** describes the change and why it matters.
- **Related issue** links a GitHub issue or says `None`. Use `Fixes #123` when
  the PR resolves that issue.
- **User impact** describes what users will notice, including any compatibility
  changes. Use `None` for an internal change.
- **Testing** lists the commands, manual checks, or CI checks you used. Explain
  any checks you could not run.
- **Documentation** names updated docs, examples, or notebooks, or explains why
  updates are unnecessary.
- **Changelog** uses `Status: Added` for a new bullet under `Unreleased` in
  [docs/changelog.md](docs/changelog.md). Changes to `noweda/` or package
  configuration require an entry. For maintenance-only changes outside the
  package, use `Status: Not needed` and explain why in `Reason:`.
- **AI assistance** answers `Used AI: Yes` or `Used AI: No`. If you used AI,
  name the tools and explain their role. Include the variant in the model
  label, as in `Models: GPT-6 Sol`. When several variants share a family,
  name the family once, as in `Models: GPT-6 Luna, Sol`. You can list other
  model families on separate `Models:` lines. If the tool only displays a
  base label, write that label followed by `(variant not shown)`. If the tool
  displays no model at all, write `model not disclosed`. Review and verify
  the changes you submit.

CI checks these fields on contributor pull requests, including release and
maintenance PRs. Maintainers review the accuracy of the descriptions,
changelog, testing summary, and AI disclosure.

If a field is missing, open the PR’s **Checks** tab and read the
**PR requirements** output. Edit the PR description and save it to run
PR CI again.

## Automated dependency updates

Dependabot checks for Python and GitHub Actions updates weekly and opens focused
PRs with upstream release information when available. CI verifies that these
PRs come from GitHub's Dependabot account and only update existing dependency
versions. Dependency review and the full test matrix still run. A maintainer
reviews and merges each update.

## Example PR description

This example is for a documentation change without an associated issue. Use
your own testing results and AI disclosure in your PR.

```markdown
## Summary

Clarify where to put the CSV file used in the Quick Start.

## Related issue

None

## User impact

First-time users can see where to put their CSV before running the example.

## Testing

Ran `python -m mkdocs build --strict` and reviewed the Quick Start page.

## Documentation

Updated the CSV loading instructions in `docs/quickstart.md`.

## Changelog

Status: Not needed
Reason: Clarifies an existing example without changing the package.

## AI assistance

Used AI: No
```

## Run checks locally

Once per virtual environment, install the check dependencies with Python 3.11
or later.

```bash
python -m pip install -r requirements-checks.txt
```

From the repository root, run the local checks with one command.

```bash
python scripts/check_all.py
```

The command refreshes the badges, runs Ruff and the Python suite with coverage, builds the docs in
strict mode, and checks the demo in Chromium, Firefox, and WebKit. It also
checks the PyPI README, builds and validates the distributions, and runs the
CLI, notebook, and tutorial checks against the built wheel. Browser binaries
download on first use. On Linux, run `python -m playwright install --with-deps`
if system libraries are missing. Failed browser checks retain screenshots and
traces under `build/browser-check-results/`.

PR CI starts when a PR opens, receives new commits or edits, reopens, or changes
its draft status, labels, assignees, or review requests. A newer run cancels
the older run for that PR. The required checks cover Ruff, the Linux test matrix,
the package and documentation build, dependency review, and the installed
wheel on Windows and macOS. CI builds the distributions once at the start.
The Windows and macOS jobs test the built wheel, the beginner playground
notebook, and the full tutorial. CI skips the macOS job for changes limited to
regular documentation files. The allowed files are `README.md`,
`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and Markdown or image files under
`docs/`. Changes to symbolic links or other files keep macOS required. The
browser demo runs in Chromium, Firefox, and WebKit on PRs, releases, and the
weekly main-branch check. One Linux job
publishes the Python coverage report in its Actions summary and saves it as an
artifact. Codecov uses that same report for an informational check on changed
lines in contributor PRs. Pushes to `main` supply the coverage baseline. The
Codecov upload runs separately from the required `PR CI` check.

## Repository health issues

The [Repository health workflow](.github/workflows/repository-health.yml)
runs daily. It checks the published docs, tutorials, charts, sample data, and
the four README badges. It installs the PyPI package in a fresh environment to
test HTML and JSON exports and audits its dependencies for published
advisories. The Monday run also tests and builds `main` and checks the
installed quick starts and tutorial on Python 3.9, 3.10, and 3.12.

The workflow opens a `[Repo health]` issue for each failed check or public
advisory. An open issue covers repeat findings until it is closed. Failure
reports link to the exact job and list the runner labels and failed steps.
Recognized GitHub annotations add details such as a missing Python build or
the URL that failed a docs check. Advisory reports include the installed
NowEDA and dependency versions, the advisory link, and any fixed versions
listed by the audit. To run the checks manually, open
**Actions → Repository health → Run workflow**.
