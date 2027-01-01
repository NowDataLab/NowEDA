# Contributing to NowEDA

## Your first pull request

1. Read the [Code of Conduct](CODE_OF_CONDUCT.md) and try the
   [Quick Start](https://nowdatalab.github.io/NowEDA/quickstart/).
2. Pick one change or browse [good first issues](https://github.com/NowDataLab/NowEDA/issues?q=is%3Aopen+is%3Aissue+label%3A%22good+first+issue%22).
   Check for an assignee or an existing PR before you begin.
3. Fork the repository, clone your fork and create a branch from `main`.
   Leave version bumps to the maintainers.
4. [Test your change](#run-checks-locally) and update any affected examples or docs.
5. Open a PR against `main` and fill in the template. See the
   [checklist](#before-requesting-review) and [example PR](#example-pr-description).

⭐ If NowEDA helps you, consider starring [the repository](https://github.com/NowDataLab/NowEDA)
to help others find it.

## Run checks locally

Use Python 3.11 or later for the local checks. From the repository root,
install the dependencies once in your virtual environment.

```bash
python -m pip install -r requirements-checks.txt
```

Run the tests closest to your change. For example, this command checks the
DataFrame methods.

```bash
python -m pytest tests/test_dataframe_methods.py -q
```

The full local checks also cover the docs, browser demo and built package.

```bash
python scripts/check_all.py
```

The full check refreshes the badges and downloads browsers on first use.
On Linux, run `python -m playwright install --with-deps` if system libraries
are missing. Failed browser tests save screenshots and traces in
`build/browser-check-results/`.

## Before requesting review

- **Change type** — Choose the main purpose of the PR from the table below.
- **Problem and Summary** — Explain what prompted the change, what you changed
  and any limits. Keep both headings in the template.
- **Related issue** — Use `Fixes #123` for each issue the PR fully resolves.
  Use `Related to #123` for context or partial work, `Builds on PR #123` for
  related changes or `Depends on PR #123` for a prerequisite.
  Write `No existing issue` if there is no related work.
- **Change details** — Keep the headings for your change type.
- **User impact** — Describe what users will notice and any migration steps.
  For internal changes, explain why user behavior stays the same.
- **Testing** — List the **Checks** you ran and what the **Results** confirmed.
  If you could not run a check, explain why and include any other evidence.
- **Documentation** — Name the docs or examples you updated, or explain why
  no update is needed.
- **Changelog** — [Add a release note](#add-a-release-note) for changes to
  `noweda/` or package configuration. For docs, tests or maintenance alone,
  write `Status: Not needed` and explain why in `Reason:`.
- **AI assistance** — Answer `Used AI: Yes` or `Used AI: No`. If yes, list the
  tools, models and what they helped with. Include the model variant when
  shown, such as `Models: GPT-6 Sol` or `Models: GPT-6 Luna, Sol`. If only the
  base model is visible, use `Models: GPT-6 (variant not shown)`. If no name
  is visible, use `Models: model not disclosed`. Review and verify your changes.

### Change details by type

| Change type | Required headings under Change details |
| --- | --- |
| Bug fix | **Reproduction** with inputs or steps, **Before** with the observed behavior and **Expected behavior** after the fix. |
| Feature | **Use case** describing the task and **Usage example** showing the expected output. |
| Documentation | **Review notes** explaining what to check. For visual changes, include screenshots where helpful and mention the themes and screen sizes tested. |
| Maintenance | **Affected workflow** naming the process, job, dependency or build and what changes. |

For a **bug fix**, add or update a test in `tests/test_*.py` or
`browser_tests/test_*.py`. Run it before and after the fix and report both
results. If an existing test already covers the bug, add `### Regression coverage`
under **Testing** instead. Start with the test file path and explain what it verifies.

### Add a release note

Create one new Markdown file in `changelog.d/`. Use a name like `issue-123.md`
or `missing-percentages.md` with lowercase letters, numbers and hyphens.
Write one bullet on one line describing the change for users.

```markdown
- Show one decimal place in `missing_eda()` percentages.
```

Set `Status: Added` in your PR. Leave other notes and `docs/changelog.md` unchanged.
After merge, GitHub Actions adds your note to the [published changelog](https://nowdatalab.github.io/NowEDA/changelog/).
The file stays in Git to preserve release history.

### If a check fails

Open the PR’s **Checks** tab. For **PR requirements**, correct the missing
fields and save the description. For **PR CI**, open the failing job,
reproduce the failure locally and push your fix to the same branch.

If GitHub asks for approval before running checks on your first contribution,
leave the PR open while a maintainer reviews it.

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
