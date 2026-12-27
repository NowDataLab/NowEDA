# Contributing to NowEDA

The [Code of Conduct](CODE_OF_CONDUCT.md) applies to all project spaces.

Use a pull request for changes to `main`. Keep each PR focused and describe
the change and why it matters. For a bug fix, include a small regression test
that exercises the normal entry point when the existing tests miss the bug.
For a new feature or behavior change, update the relevant example and docs.

## Before requesting review

- **Summary** describes the change and links any related issue.
- **Testing** lists the commands, manual checks, or CI checks you used. Explain
  any checks you could not run.
- **Changelog** uses `Status: Added` for a new bullet under `Unreleased` in
  [docs/changelog.md](docs/changelog.md). For a release, put the notes under
  the new package version. Changes to `noweda/` or package configuration
  require an entry. For maintenance-only changes outside the package, use
  `Status: Not needed` and explain why in `Reason:`.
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

In a virtual environment, install the project and test dependencies.

```bash
python -m pip install -e ".[test]"
python -m pytest tests/ -q
```

To check changes to the docs, install the docs tools and build the site.

```bash
python -m pip install "mkdocs<2" mkdocs-material mkdocs-autorefs
python -m mkdocs build --strict
```

To run the browser demo tests against the built docs, install Playwright’s
test dependencies and browsers. Use `--with-deps` on Linux if the browsers
need system libraries.

```bash
python -m pip install -r browser_tests/requirements.txt
python -m playwright install chromium firefox webkit
python -m pytest browser_tests/ --browser chromium --browser firefox --browser webkit
```

PR CI starts when a PR opens, receives new commits or edits, reopens, or changes
its draft status, labels, assignees, or review requests. A newer run cancels
the older run for that PR. The required checks cover the Linux test matrix,
the package and documentation build, dependency review, and the installed
wheel on Windows and macOS. Both wheel checks execute the beginner playground
notebook and the full tutorial. The browser demo runs in Chromium, Firefox,
and WebKit on PRs, releases, and the weekly main-branch check.

## Repository health issues

The [Repository health workflow](.github/workflows/repository-health.yml)
runs daily. It checks the published docs, tutorials, charts, and sample data,
and installs the PyPI package in a fresh environment to test HTML and JSON
exports. It audits the installed dependencies for published advisories. The
Monday run also tests and builds `main`.

The workflow opens a `[Repo health]` issue for each failed check or public
advisory. An open issue covers repeat findings until it is closed. Issues link
to the run and, when available, the public advisory and fixed versions. To run
the checks manually, open **Actions → Repository health → Run workflow**.
