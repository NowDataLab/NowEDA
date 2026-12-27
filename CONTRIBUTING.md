# Contributing to NowEDA

The [Code of Conduct](CODE_OF_CONDUCT.md) applies to all project spaces.

Use a pull request for changes to `main`. Keep each PR focused and describe
the change and why it matters. For a bug fix, include a small regression test
that exercises the normal entry point when the existing tests miss the bug.
For a new feature or behavior change, update the relevant example and docs.

Maintainers handle version bumps in separate release PRs and publish to PyPI.
PR CI checks that version changes come from the release maintainer.

## Before requesting review

- **Summary** describes the change and links any related issue.
- **Testing** lists the commands, manual checks, or CI checks you used. Explain
  any checks you could not run.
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

CI checks the form and its required fields. Maintainers review the accuracy
of the changelog, testing summary, and AI disclosure.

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
wheel on Windows and macOS. Both wheel checks execute the beginner playground
notebook and the full tutorial. The browser demo runs in Chromium, Firefox,
and WebKit on PRs, releases, and the weekly main-branch check. One Linux job
publishes the Python coverage report in its Actions summary.

## Repository health issues

The [Repository health workflow](.github/workflows/repository-health.yml)
runs daily. It checks the published docs, tutorials, charts, and sample data,
and installs the PyPI package in a fresh environment to test HTML and JSON
exports. It audits the installed dependencies for published advisories. The
Monday run also tests and builds `main` and checks the installed quick starts
and tutorial on Python 3.9, 3.10, and 3.12.

The workflow opens a `[Repo health]` issue for each failed check or public
advisory. An open issue covers repeat findings until it is closed. Issues link
to the run and, when available, the public advisory and fixed versions. To run
the checks manually, open **Actions → Repository health → Run workflow**.
