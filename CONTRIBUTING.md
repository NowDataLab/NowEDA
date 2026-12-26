# Contributing to NowEDA

Use a pull request for changes to `main`. Keep each PR focused and describe
the change and why it matters. For a bug fix, include a small regression test
that exercises the normal entry point when the existing tests miss the bug.
For a new feature or behavior change, update the relevant example and docs.

## Before requesting review

- **Summary** describes the change and links any related issue.
- **Testing** lists the commands, manual checks, or CI checks you used. Explain
  any checks you could not run.
- **Changelog** uses `Status: Added` for a new bullet under `Unreleased` in
  [docs/changelog.md](docs/changelog.md). Changes to `noweda/` or package
  configuration require an entry. For maintenance-only changes outside the
  package, use `Status: Not needed` and explain why in `Reason:`.
- **AI assistance** records the highest level that applies. If you used AI,
  name the tools and models, and explain their role. Write `model not disclosed`
  when the tool does not provide a model name. Review and verify the changes
  you submit.

| AI assistance level | When to select it |
| --- | --- |
| `None` | You used no AI assistance for the PR. |
| `Review only` | You used AI for feedback or suggestions and wrote the changes yourself. |
| `Assisted` | You kept some AI-generated code, tests, or text. |
| `Substantial` | AI drafted or implemented most of the change. |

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

PR CI starts when a PR opens, receives new commits or edits, reopens, or changes
its draft status, labels, assignees, or review requests. A newer run cancels
the older run for that PR. The required checks cover the Linux test matrix,
the package and documentation build, dependency review, and the installed
wheel on Windows and macOS. Both wheel checks execute the beginner playground
notebook and the full tutorial.
