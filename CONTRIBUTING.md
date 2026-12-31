# Contributing to NowEDA

The [Code of Conduct](CODE_OF_CONDUCT.md) applies to all project spaces.

Use a pull request for changes to `main`. Keep each PR focused and describe
the change and why it matters. For a bug fix, include a small regression test
that exercises the normal entry point when the existing tests miss the bug.
For a new feature or behavior change, update the relevant example and docs.

Maintainers handle version bumps in separate release PRs and publish to PyPI.
PR CI checks that the release maintainer increased the version and that the
PR description matches the version in `noweda/_version.py`.

## Your first pull request

Read the [Code of Conduct](CODE_OF_CONDUCT.md), then use the
[Quick Start](https://nowdatalab.github.io/NowEDA/quickstart/) to try the
package. Open a focused PR against `main` and complete the PR template.

Until your first PR is merged, the bot welcomes you once on each PR you
open against `main`, including drafts. It checks when GitHub requests CI.
The daily Repository Health check catches missed welcomes.

The comment links to this guide, the Code of Conduct, the PR checklist, and the
Quick Start. Reply with a short introduction if you’d like.

⭐ **Enjoying NowEDA?** Consider starring [the repository on GitHub](https://github.com/NowDataLab/NowEDA)
to help others discover it.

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
- **Changelog** requires [a release note](#add-a-release-note) for changes to
  `noweda/` or package configuration. For docs, tests, or maintenance alone,
  use `Status: Not needed` and explain why in `Reason:`.
- **AI assistance** answers `Used AI: Yes` or `Used AI: No`. If you used AI,
  name the tools and explain their role. Include the variant in the model
  label, as in `Models: GPT-6 Sol`. When several variants share a family,
  name the family once, as in `Models: GPT-6 Luna, Sol`. You can list other
  model families on separate `Models:` lines. If the tool only displays a
  base label, write that label followed by `(variant not shown)`. If the tool
  displays no model at all, write `model not disclosed`. Review and verify
  the changes you submit.

### Add a release note

Create a new file in `changelog.d/` at the project root. Name it after the
issue, such as `issue-99999.md`, or use a short name like `missing-percentages.md`.
Use lowercase letters, numbers and hyphens. Put one bullet on one line.

```markdown
- Show one decimal place in `missing_eda()` percentages.
```

Set `Status: Added` in the PR. Each PR gets its own file so contributors can
merge in any order. Leave existing notes and `docs/changelog.md` alone.
The docs show pending notes under **Unreleased**. Maintainers collect them
when preparing a release.

### Change details by type

| Change type | Required headings under Change details |
| --- | --- |
| Bug fix | **Reproduction** with inputs or steps, **Before** with the observed behavior, and **Expected behavior** after the fix. Use these even without a filed issue. |
| Feature | **Use case** with the task it helps users complete and **Usage example** with a small example and its expected output. |
| Documentation | **Review notes** naming what to review. For visual changes, include screenshots where useful and mention tested themes and screen sizes. |
| Maintenance | **Affected workflow** identifying the job, dependency, build, or internal process and what changes. |
| Release | **Release version** and **Release highlights**. Use the version from `noweda/_version.py` when bumping the package. |

For a **Bug fix**, add or update a test in `tests/test_*.py` or
`browser_tests/test_*.py`. Reproduce the failure before the fix, rerun
the test afterward, and report what happened under **Results**.

If an existing test already covers the bug, include **### Regression coverage**
under **Testing** instead. Start with the existing test file path and explain
what it verifies. For example, “`tests/test_data_consistency.py` checks that
numeric CSV headers stay out of the row count and mean.” CI checks the path
and explanation. Reviewers check whether the test actually covers the bug.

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

Looking for a first contribution? Start with the
[open beginner issues](https://github.com/NowDataLab/NowEDA/issues?q=is%3Aopen+is%3Aissue+label%3A%22good+first+issue%22).
Check for an assignee or an existing PR before you start.

- New reports get `needs-triage` while a maintainer reviews them. Marking
  one `good first issue` clears triage and adds `help wanted`.
- Link your PR with `Fixes #123` or the Development sidebar. While a linked
  NowEDA PR is open, even as a draft, the bot hides both availability labels.
  A mention such as `Related to #123` leaves the issue available.
- If the last linked PR closes without a merge and the issue stays open,
  the bot restores the labels it hid. If a maintainer adds `needs-triage`
  while the labels are hidden, the bot waits for triage to end or for a new
  `good first issue` approval. Labels a person removed stay off until someone
  adds them back. Other labels stay in place.

The [label workflow](.github/workflows/label-issues-and-pull-requests.yml)
responds to issue and PR activity. It also checks open items twice an hour
to catch missed events and links added later. Maintainers can refresh them
anytime from **Actions → Label issues and pull requests → Run workflow** on `main`.

Bug reports get an area from the form, such as `area: charts`. PRs use
[changed-file rules](.github/pr-labels.json). Repository health advisories
get `dependencies` and `security`, docs failures get `documentation`, and
other health failures get `ci`.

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

Added a test in `tests/test_dataframe_methods.py` for one missing email in three rows. Ran `python -m pytest tests/test_dataframe_methods.py -k missing` before and after the fix. Checked the sample CSV in a notebook with both percentage and count output.

### Results

The new test failed on `33%` before the fix and passed afterward. The table showed `33.3%` for the blank email and `0.0%` for a complete column. With `format="number"`, the email count was `1`.

## Documentation

Updated the missing-values guide to show the same CSV and explain when to use percentage or count output.

## Changelog

Status: Added

Added `changelog.d/issue-99999.md` to explain the percentage display change.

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
CLI, notebook, and tutorial checks against the built wheel. The docs check
runs the installation example, six plugin examples and the CSV tutorial,
then compares their results with the published examples. Browser binaries
download on first use. On Linux, run `python -m playwright install --with-deps`
if system libraries are missing. Failed browser checks retain screenshots and
traces under `build/browser-check-results/`.

CI starts automatically for most fork contributions. GitHub may ask a maintainer
to approve the run when someone is new to both GitHub and NowEDA. You can
leave the PR open while you wait.

Two required checks protect `main`.

- **PR requirements** validates the checklist on every PR update, including
  changes to the description, labels, assignees, draft status, or reviewers.
  Fixing a missing field leaves the code tests running.
- **PR CI** tests the proposed code when a PR opens, reopens, receives commits,
  or changes its base branch. A new code run cancels the previous code run
  for that PR. Checks cover Ruff, the Linux test matrix, dependency review,
  documentation, browser tests, packaging, and the installed wheel on Windows.
  Each build checks both archives against the package version and validates
  the README in each one without contacting PyPI.

Editing only the title or description reruns **PR requirements**. **PR CI**
waits for any active tests and checks the previous result for the same PR,
commit and target branch revision. If it can verify a pass, **Code checks**
is skipped and the **PR CI** summary links to that run. Otherwise the full
suite runs again. If a job fails, open that run and retry the failed job.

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
releases, and nightly checks. Each browser job has 20 minutes. If browser
installation fails or takes longer than seven minutes, CI retries setup
once. Test failures still fail the check. One Linux job
publishes the Python coverage report in its Actions summary and saves it as an
artifact. Codecov uses that same report for an informational check on changed
lines in contributor PRs. Pushes to `main` supply the coverage baseline. The
Codecov upload runs separately from the required `PR CI` check.

## Daily quality review

The [daily review](.github/workflows/daily-review.yml) runs on `main` at
11:17 UTC. It tries small synthetic tables with missing values, repeats
and integer limits. Some inputs change each day. It checks missing and
duplicate counts, reports after an edit, large-mode CSV previews, scaling
advice and chart labels. Run `python -m scripts.review_probes` locally to
see differences without contacting GitHub.

Use **Actions → Daily quality review → Run workflow** on `main` for a
preview. The summary lists matches and proposed issues. Leave **Open new
issues** unchecked unless you want the workflow to file them. Scheduled
runs can file issues automatically.

The reviewer repeats each difference on fresh data and checks the current
commit, open and closed issues, and pull requests before filing. It checks
for existing markers and related wording. It files at most two issues per
Eastern calendar day, counting previous reports with the same review marker
format. A skipped match may still need human review. A failed setup or
inconsistent result fails the run without filing a bug.

The built-in cases run without an OpenAI key. Maintainers can optionally
set the Actions secret `OPENAI_API_KEY` and repository variable
`NOWEDA_CODEX_REVIEW=true` to enable [Codex](https://github.com/openai/codex-action).
This uses separately billed API calls, including on manual previews.
Codex can suggest up to five additional lists of small integers and missing
values. Only the checked-in Python checks run on those inputs. The Codex
job has read-only access and cannot file issues. Remove the variable to
turn it off.

## Repository health issues

The [Repository health workflow](.github/workflows/repository-health.yml)
runs daily. It checks the published docs, tutorials, charts, sample data, and
the four README badges. It installs the PyPI package in a fresh environment to
test HTML and JSON exports. It audits the same release on Python 3.11 and
3.8 and groups the advisory matches from both installs by dependency.
Each night at 07:23 UTC it also builds `main`, tests the wheel on
Linux, Windows, and macOS, and checks the installed quick starts and tutorial
on Python 3.9, 3.10, and 3.12. Python 3.10 also checks pandas 1.5 with NumPy
1.x. Python 3.12 reads real HDF5 and SPSS fixtures and measures a large-mode
report on one million synthetic rows. The job summary shows elapsed time
and peak memory growth. The check flags runs over 45 seconds or 256 MiB
of additional peak memory. These measurements run outside PR checks.
A macOS failure gets its own issue when GitHub makes job details available.

To repeat the large-file check on Linux or macOS, run
`python -m scripts.check_large_data` from the repo root. To run all optional
reader tests locally, install `python -m pip install -e ".[test,hdf,spss]"`
and run `python -m pytest tests/test_optional_readers.py -q`.

Manual documentation and package runs validate any selected branch.
Only `main` can deploy the docs or publish a package. When PyPI already
lists both expected distribution filenames, the release workflow skips
Windows, macOS and upload. A new release must pass all three platform checks.
Before upload, CI installs the wheel and source archive in separate clean
environments, runs `pip check`, and verifies that both import the intended version.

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
