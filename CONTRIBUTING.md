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

- **Change type** is one of Bug fix, Feature, Documentation, Maintenance, or
  Release. Choose the primary purpose of the PR.
- **Problem** explains why the change is needed. **Summary** describes what
  changed and any deliberate limits.
- **Related issue** links issues or PRs and explains how they relate. Write
  `No existing issue` when the PR stands on its own.
- **Change details** uses the headings for the selected type from the table below.
- **User impact** describes what users will notice. Include changes to APIs,
  defaults, output, or supported versions and give migration steps where needed.
  For an internal change, explain why user behavior stays the same.
- **Testing** includes **Checks** you ran and **Results** that say what they
  confirmed. If a check could not run, include the reason and any other evidence.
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

| Change type | Required headings under Change details |
| --- | --- |
| Bug fix | **Reproduction** with inputs or steps, **Before** with the observed behavior, and **Expected behavior** after the fix. Use these even without a filed issue. |
| Feature | **Use case** with the task it helps users complete and **Usage example** with a small example and its expected output. |
| Documentation | **Review notes** naming what to review. For visual changes, include screenshots where useful and mention tested themes and screen sizes. |
| Maintenance | **Affected workflow** identifying the job, dependency, build, or internal process and what changes. |
| Release | **Release version** and **Release highlights**. Use the version from `noweda/_version.py` when bumping the package. |

Use `Fixes #123` when merging the PR should close the issue. Use `Related to #123`
for context or partial work, `Builds on PR #123` for related changes, and
`Depends on PR #123` when another PR must merge first. Use a closing keyword for
each issue the PR fully resolves. GitHub interprets closing keywords in the PR
description when the PR targets the repository's default branch.

CI requires these sections for every human author, including maintainers.
Reviewers check that the description and evidence explain the actual change.

If a field is missing, open the PR’s **Checks** tab and read the
**PR requirements** output. Edit and save the PR description to rerun the check.

## Automated dependency updates

Dependabot checks for Python and GitHub Actions updates weekly and opens focused
PRs with upstream release information when available. CI verifies that these
PRs come from GitHub's Dependabot account and only update existing dependency
versions. Dependency review and the full test matrix still run. A maintainer
reviews and merges each update.

## Automatic labels

New issues get `needs-triage`. The bug report form adds `bug`, and its
area dropdown can add a label such as `area: io` or `area: charts`.
The [Label issues and pull requests workflow](.github/workflows/label-issues-and-pull-requests.yml)
checks open PRs twice an hour against [the changed-file rules](.github/pr-labels.json).
It also labels open repository health issues during that refresh. Dependency
advisories get `dependencies` and `security`, docs failures get
`documentation`, and other health failures get `ci`.
If a person removes a label from an issue or PR, the bot leaves that label off
future automatic updates for that item. Maintainers can run **Actions → Label
issues and pull requests → Run workflow** on `main` for an immediate refresh.

## Example PR description

This fictional example shows how to write a PR that closes an issue. Use your
own issue number, reproduction steps, test results, and AI disclosure.

```markdown
## Change type

Bug fix

## Problem

NowEDA’s `missing_eda()` table rounds missing-value percentages to whole numbers. Users can lose detail when comparing columns with similar rates.

## Summary

Show missing-value percentages to one decimal place, matching the format in the NowEDA guide.

## Related issue

Fixes #99999

## Change details

### Reproduction

Save `customers.csv` with three rows and two columns, `name` and `email`. Fill in all three names and leave one email blank. Import `read_eda` from `noweda` and run `read_eda("customers.csv").missing_eda()`.

### Before

The `email` row shows `33%` missing.

### Expected behavior

The `email` row shows `33.3%` missing, since one out of three emails is blank.

## User impact

Notebook users get a more precise view of missing data. Scripts that read the percentage as text should expect the decimal place.

## Testing

### Checks

Ran `python -m pytest tests/test_dataframe_methods.py -k missing`. Checked the sample CSV in a notebook with both percentage and count output.

### Results

The tests passed. The table showed `33.3%` for the blank email and `0.0%` for a complete column. With `format="number"`, the email count was `1`.

## Documentation

Updated the missing-values guide to show the same CSV and explain when to use percentage or count output.

## Changelog

Status: Added

The Unreleased entry reads “Show one decimal place in `missing_eda()` percentages.”

## AI assistance

Used AI: Yes
Tools: OpenAI Codex
Models: GPT-6 Sol
Scope: Helped draft the regression test. I ran it and verified both output formats in a notebook.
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

Two required checks protect `main`.

- **PR requirements** validates the checklist on every PR update, including
  changes to the description, labels, assignees, draft status, or reviewers.
  Fixing a missing field leaves the code tests running.
- **PR CI** tests the proposed code when a PR opens, reopens, receives commits,
  or changes its base branch. A new code run cancels the previous code run
  for that PR. Checks cover Ruff, the Linux test matrix, dependency review,
  documentation, browser tests, packaging, and the installed wheel on Windows.

The Windows and macOS jobs run the CLI, beginner playground and full tutorial
against the same built wheel. The Windows installation measurement stays
uncached. For changes limited to guides, images, Python tests, or selected
analysis modules, macOS runs in the nightly checks. Changes to dependencies,
packaging, versions, file handling, notebooks, or the executable beginner
tutorial still require macOS before merge. Unrecognized paths also require
macOS. The [file list](scripts/macos_scope.py) comes from the PR's base branch.
PRs, manual workflow runs, and new-release checks use the GitHub-hosted
`macos-26-intel` runner. Scheduled repository health checks use Apple Silicon
on `macos-26`.

The browser demo runs in Chromium, Firefox, and WebKit on code runs,
releases, and nightly checks. One Linux job
publishes the Python coverage report in its Actions summary and saves it as an
artifact. Codecov uses that same report for an informational check on changed
lines in contributor PRs. Pushes to `main` supply the coverage baseline. The
Codecov upload runs separately from the required `PR CI` check.

## Repository health issues

The [Repository health workflow](.github/workflows/repository-health.yml)
runs daily. It checks the published docs, tutorials, charts, sample data, and
the four README badges. It installs the PyPI package in a fresh environment to
test HTML and JSON exports. It audits the same release on Python 3.11 and
3.8 and groups the advisory matches from both installs by dependency.
Each night at 07:23 UTC it also builds `main`, tests the wheel on
Linux, Windows, and macOS, and checks the installed quick starts and tutorial
on Python 3.9, 3.10, and 3.12. A macOS failure gets its own issue when GitHub
makes job details available.

Manual documentation and package runs validate any selected branch.
Only `main` can deploy the docs or publish a package. When PyPI already
lists both expected distribution filenames, the release workflow skips
Windows, macOS and upload. A new release must pass all three platform checks.

Only the commit that raises the version relative to its first parent can publish.
Later commits with the same version cannot upload their builds, even if they
finish first. Uploads for a version run one at a time and check PyPI again
before sending files. To retry a failed upload when neither file is on PyPI,
rerun the original release workflow on the version-changing commit.

The release build pins the PyPI README's images and repository downloads to
the exact commit being built. CI checks that those files exist in that commit
and verifies the links in the wheel and source distribution before publishing.
The downloads badge uses its live count.

If a release is incomplete, the workflow stops and lists missing files.
Verify the original build and its checks, upload only the missing artifacts
from that build, then rerun the workflow to confirm both files are present.

The workflow opens a `[Repo health]` issue for each failed check and maintains
one advisory issue per dependency. For a tracked dependency, the bot comments
on the same issue with only newly reported advisories, affected installations,
or fixed versions. Earlier findings and maintainer notes stay in the issue. Failure
reports link to the exact job and list the runner labels and failed steps.
Recognized GitHub annotations add details such as a missing Python build or
the URL that failed a docs check. Advisory reports include the installed
NowEDA and dependency versions, affected Python versions, all advisory links,
and any fixed versions listed by the audit. To run the checks manually, open
**Actions → Repository health → Run workflow**.
