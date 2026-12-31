# Changelog

All notable changes to NowEDA are documented here.

---

## Unreleased

- Exclude missing durations from correlations and count only valid pairs when highlighting strong relationships.

---

## [0.3.9]

- Flag infinite values in column reviews and insights without treating them as missing.
- Show True and False counts and observed-value percentages when profiling boolean columns.
- Keep numeric column names such as years out of the data rows when reading delimited files in large mode.
- Base supervised model rankings and predictor preparation on labeled rows while reporting full target coverage.
- Check regression coverage on bug fixes, run documentation examples, and verify both package formats before publishing.
- Skip K-Means preview candidates when the silhouette sample has an invalid number of distinct cluster labels.
- Preserve exact integer minima and maxima in statistics and reports, even above 2⁵³.
- Group repository health advisories into one issue per dependency and refresh it when findings change.
- Label new issues and backfill labels on open repository health issues while respecting manual removals.
- Refresh beginner issue labels when maintainers finish triage or linked pull requests open and close.
- Keep hidden availability labels off when a maintainer sends an issue back to triage during a linked PR.
- Pin PyPI README images and downloads to the release commit so they survive later asset cleanups.
- Require fontTools 4.60.2 and scikit-learn 1.5 or later on Python 3.9 and later to pick up upstream security fixes.
- Welcome contributors once on each open PR, including drafts, until their first merge. Retry missed welcomes daily.
- Use one downloadable CSV across the README quick start and link the changelog in PyPI package metadata.

---

## [0.3.8]

- Handle Arrow and sparse numeric statistics one column at a time.
- Show intervals such as 90 minutes and 6 hours correctly, ignoring duplicate timestamps.
- Score exact duplicate rates, exclude 0/1 indicators from continuous penalties and show consistent percentages.
- Ignore unused categories, explain mixed target labels and skip predictors with no variation on labeled rows.
- Explain malformed XML and reject JSON arrays in chunked reads. Empty JSON Lines files now yield no rows.
- Reject CLI output aliases and require reopening a changed large-mode source.
- Improve light and dark theme switching, contrast, and mobile chart access in the documentation.
- Require testing details specific to each PR's change type. Automatically label contributions and preserve manual label removals.
- Run PR smoke tests on Intel macOS and keep Apple Silicon coverage for nightly and release builds.
- Test the oldest supported installation and stop automatic publishing if a PyPI release has missing distribution files.

---

## [0.3.7]
- Keep PyArrow below 26 while NowEDA supports NumPy 1, and add CI coverage for
  pandas 2.1 with NumPy 1 and for pandas 3.0.6.
- Preserve row pairing in categorical diagnostics when index labels repeat.
  Draw class shares with Matplotlib so these charts also work without the
  legacy pandas plotting backend.
- Repository health issues link to failed jobs and steps, include recognized
  GitHub error details, and identify the NowEDA version in dependency audits.
- The README shows total PyPI downloads beside the package version. CI checks
  all four badges, and the daily repository health check verifies their images.
- Separate PR checklist edits from code tests, cache pip downloads, and
  defer macOS checks for selected documentation, analysis, and test changes.
  Run all platforms nightly and before publishing a new version to PyPI.
- Dependabot proposes weekly Python and GitHub Actions updates for review and
  runs them through the required PR checks.
- Codecov shows coverage of changed Python lines on contributor PRs using the
  existing CI coverage report.
- The daily repository health workflow welcomes contributors on open PRs until
  their first merge. A replacement PR can receive its own welcome.

---

## [0.3.6]

- The README opens with a responsive customer report preview and includes
  terminal and Jupyter installation instructions in Quick start.

---

## [0.3.5]

- HTML reports use a document layout with priority findings, compact tables,
  and direct access to each detailed check in light and dark mode.
- The README makes the browser demo and sample report easier to find and
  walks through the three main analysis methods with real example output.
- PR CI builds the wheel early so the Windows and macOS checks can start while
  other checks run. The macOS check uses GitHub's standard macOS 26 runner.
- Theme-asset CI checks use local files so external requests cannot stall the check.
- PR CI requires a related issue or `None`, a description of user impact, and
  an explanation of documentation changes on every pull request.
- GitHub Actions welcomes first-time contributors with links to the project
  guides. The contributor guide includes a completed PR description.

---

## [0.3.4]

- Added Try NowEDA, an editable Python example that runs in the browser. The
  editor sits above the output on desktop and mobile.
- Fixed a column-profile crash when a text column has more than 50 distinct values.
- Generated the README badges from package metadata and removed their
  dependency on external badge services.
- Added a project Code of Conduct with a private reporting channel.
- Added one local command to refresh badges and run Python, browser, docs,
  packaging, CLI, and notebook checks.
- Added a required Ruff check, a coverage report, and scheduled smoke tests on
  Python 3.9, 3.10, and 3.12.
- CI runs the demo in Chromium, Firefox, and WebKit, including error recovery,
  cancellation, and reruns.
- The PR check reserves version-file changes for maintainer release branches.

---

## [0.3.3]

- Reports highlight strong correlations only when both columns have at least
  10 usable paired observations and neither looks like an identifier.
- Statistical reports exclude likely identifiers from multicollinearity,
  scaling, and transformation recommendations.
- The CLI can generate reports when redirected output uses a legacy encoding.
- The README quick start runs without a data download. A full beginner tutorial
  follows one customer export through the first check, cleanup, charts, model
  guidance, and an HTML report.
- Pull request CI checks the installed wheel on Windows, including the CLI,
  the beginner notebook workflow, and the exported HTML in Chrome.
- Pull request CI checks the description, changelog, and AI disclosure, and
  reruns when the PR changes. Windows and macOS CI also run the beginner
  playground using the installed wheel.
- The GitHub bug report form guides users through sharing a reproducible example.
- The repository health bot checks public docs, package installs and exports,
  and published dependency advisories daily. It opens issues for new findings.
- HTML reports use softer light and dark palettes, keep priority findings in
  view, and put tables, insights, and score details in expandable sections.
- The customer sample report charts flagged satisfaction scores and compares
  the data before and after removing duplicates.
- The README adds a workflow overview, clearer navigation, and Python and
  license badges.

---

## [0.3.2]

- Updated the NowEDA logo with a folded-ribbon N and yellow and pink corner
  brackets. The docs, README, and favicon use the new mark.
- Simplified the full wordmark in light and dark mode by removing the underline
  and dot below the lettering.

---

## [0.3.1]

- Added three browser-based tutorials for checking a CSV, exploring customer
  churn, and sharing an HTML report. The docs homepage and README link to them.
- Added light and dark versions of the docs header logo, tutorial logo, and
  churn chart. The tutorial and README examples explicitly chart transaction count.
- Standalone HTML reports follow the device’s light or dark appearance.
- CI checks that the README’s Tutorials link resolves in the docs build and that
  logos and charts reference both theme variants.

---

## [0.3.0]

- Call `df.stats_eda()`, `df.viz_eda()`, and `df.ml_eda()` directly on pandas
  DataFrames after importing NowEDA. Import `read_eda()` and
  `read_chunked_eda()` to load files. Existing accessor and loader names
  continue to work.
- Direct table methods use names such as `df.missing_eda()` and
  `df.schema_eda()`. Table versions of stats, insights, and scores use
  `_table_eda()` to distinguish their output.

- `missing_eda()` computes missing values directly. `viz_eda()` keeps chart
  styling inside its own rendering call.
- The CLI explains file errors and supports `--mode large` and `--sample`.
  Gzip-compressed CSV works in the CLI and with the Python readers.
- All large-mode methods share a default limit of 10,000 rows. This lowers
  the former 100,000-row default for reports, column profiles, and comparisons.
  Set `chunksize` for the dataset or `sample` for one call.
- CI runs the README and docs quick starts against the built wheel.
- `viz_eda()` accepts an explicit classification or regression task and keeps
  exact duplicate rows together in fitted diagnostic splits.
- Column profiles explain missing observations and skewness, and suggest
  transformations only when the observed values support them.
- `ml_eda()` displays numeric fit estimates on a 10-point scale, up from the
  previous five-point scale. Supervised guidance
  shows feature evidence before scoring candidates and offers an unscored
  baseline when that evidence is limited. With `plan=True`, `score` is on
  the new scale or `None` for an unscored baseline.
- Supervised ML guidance can surface joint target associations between
  individually weak features using a bounded pairwise screen.
- Structured DataFrame results are safe to edit independently of NowEDA's
  cached report.
- Analysis of nested data names the affected columns and suggests how to
  prepare them for analysis.
- The standard installation includes charts and fitted visual diagnostics.
  Existing `noweda[viz]` requirements still install successfully.
- Missing-value tables use exact row counts when you pass `format="number"`.
- `compare_eda()` explains changes in duplicates, missing values, data types,
  numeric summaries, category shares, and personal information match counts.
- HTML and terminal reports put priority findings first. HTML adds section
  links and numeric distribution summaries.
- Documented every public DataFrame method and the large-mode, export,
  CLI, and extension interfaces in the API reference. Updated both
  playgrounds and refreshed their saved outputs.
- Start with a plain pandas example in the README and quick start, with tutorials
  for making an HTML report from a CSV and checking a dataset before modeling.
- Show up to three findings to review at the top of `stats_eda()`, ahead of
  the detailed report.
- Split the playground into a beginner notebook for the core workflow and an
  advanced notebook for model diagnostics, structured reports, and larger files.
- Share a 5,000-row synthetic customer sample between the README and the
  beginner notebook.

### Compatibility with earlier releases

`noweda.read()` and `noweda.read_chunked()` remain aliases for the new loader
names. Existing `df.eda` and `df.noweda` calls continue to work. If another
library owns the direct `stats_eda()` name, `df.eda.statsall()` still
runs NowEDA's review.

| Legacy accessor methods | Direct methods in the same order |
|---|---|
| `statsall()`, `vizall()`, `mlall()`, `profile_column()`, `compare()` | `stats_eda()`, `viz_eda()`, `ml_eda()`, `profile_column_eda()`, `compare_eda()` |
| `report()`, `summary()`, `insights()`, `score()`, `refresh()` | `report_eda()`, `summary_eda()`, `insights_eda()`, `score_eda()`, `refresh_eda()` |
| `schema_df()`, `stats_df()`, `missing_df()`, `duplicates_df()`, `correlation_df()` | `schema_eda()`, `stats_table_eda()`, `missing_eda()`, `duplicates_eda()`, `correlation_eda()` |
| `outliers_df()`, `pii_df()`, `encoding_df()`, `scores_df()`, `insights_df()` | `outliers_eda()`, `pii_eda()`, `encoding_eda()`, `scores_table_eda()`, `insights_table_eda()` |

---

## [0.2.5]

- Added a beginner-friendly graph lesson to the playground with deterministic
  examples of linear, curved, step-like, and overlapping classification patterns.
- Improved the `compare()` and `report()` playground examples to demonstrate
  reviewing a prepared dataset and summarizing its findings.

---

## [0.2.4]

- The playground follows one beginner-friendly customer churn example, with
  optional examples for regression, fraud, clustering, and large files.
- Classifier charts show observed classes, straight and curved boundaries, and
  mistakes on the same held-out rows. Fitted charts select features using the training rows.
- Yes/no features show class shares and group sizes. Visual evidence in
  `mlall()` follows the requested features and prediction task.
- Large-mode samples draw from across the file. HTML reports show the sample
  size and handle tables with zero rows.
- Numeric phone, SSN and card columns with identifying names are checked for
  personal data signals. Built-in reports hide example values for flagged columns.
- Visual diagnostics handle mixed column labels and nullable boolean features
  on pandas 1.3.

---

## [0.2.3]

### Added

- `vizall()` can fit bounded diagnostic baselines for linear regression,
  logistic probability curves, linear and nonlinear SVM boundaries, and
  PCA-projected K-Means previews.
- Returned visual results include the fitted diagnostic type, selected
  features, sample size, validation metric, and score under
  `diagnostic_models`.

### Changed

- The deterministic playground dataset now contains clearer regression,
  classification, nonlinear interaction, clustering, and leakage examples
  while retaining 100,000 rows and 32 columns.
- The `viz` and `test` dependency groups include scikit-learn for fitted visual
  diagnostics.

---

## [0.2.2] — 2026-09-21

### Added

- `vizall(target=..., max_plots=15)` adds ranked classification and regression
  diagnostics while keeping target selection explicit.
- `vizall()` returns reusable figures, ranked associations, selected features,
  sample scope, and cautious model-family signals in a concise result.
- A Visual ML Diagnostics guide documents target-aware charts, returned
  evidence, sampling behavior, and interpretation limits.

### Changed

- General visualization now uses an individual-panel budget instead of plotting
  every eligible column, and excludes likely identifiers and detected PII.
- `mlall(target=...)` reuses the same visual diagnostic evidence so its guidance
  stays aligned with `vizall()`.

---

## [0.2.1] — 2026-09-12

### Fixed

- Restored Python 3.8-compatible build metadata so the supported legacy CI
  environment can install NowEDA's build requirements.
- `statsall()` now shows identifier, PII, and temporal-field guidance even on
  small datasets where high cardinality alone would not trigger a warning.
- ML guidance uses plain-language separators in terminal and notebook output,
  such as `K-Modes or K-Prototypes` and `5,000 of 5,000` labels.
- ML guidance now uses inferred datetime roles for time-aware validation advice,
  avoiding false positives from names such as `monthly_income`.

### Changed

- `eda.read(..., mode="large")` now provides a disk-backed CSV, TSV, TXT, and
  Parquet workflow with `head()`, `statsall()`, `vizall()`, `mlall()`,
  `profile_column()`, `compare()`, and `report()`. Large-mode analysis defaults
  to `sample=10_000` and clearly labels sample-based findings; small mode keeps
  full-input analysis by default and accepts an optional `sample=` override.
- Documentation now leads with the core `read()`, `statsall()`, `vizall()`,
  `mlall()`, `profile_column()`, `compare()`, and `report()` workflow; table
  extracts, plugins, scoring internals, and extension points are grouped as
  advanced material.
- Generic `statsall()` preprocessing guidance now excludes binary indicators
  and likely identifiers, avoiding recommendations to scale probable targets
  such as `fraud_flag`.
- Documentation distinguishes standard readers from formats that need an
  optional dependency extra.
- Score summaries now use plain-language labels such as `79 out of 100`.
- `statsall()` now keeps its temporal, plugin, and ML-preparation sections
  visible in a fixed order, using concise summaries and explicit empty states.
- `statsall()` now lists every scaling recommendation instead of shortening the
  list, and the playground renders `insights_df()` as a left-aligned table.
- Replaced the playground dataset with a deterministic 100,000-row, 32-column
  synthetic dataset that demonstrates the current profiling, quality, privacy,
  encoding, and ML-guidance capabilities without using real personal data.
- Updated package license metadata to the current PyPA format.

---

## [0.2.0] — 2026-09-12

### Added

- `mlall()` with no arguments now assesses possible target candidates, supervised
  and unsupervised readiness, likely identifiers, usable features, and ranked
  unsupervised directions without selecting a target automatically.
- Named targets now report label coverage and readiness. Targets with no observed
  labels explain why supervised training cannot begin and show unsupervised
  directions instead.
- Added temporal-feature warnings for supervised guidance and explicit cautions
  that anomalies are not automatically business or security outcomes.

### Changed

- `mlall(..., plan=True)` now returns the structured guidance after printing it.
- Removed the public `ml_plan()` accessor; `mlall()` is the single public ML
  guidance method.
- `statsall()` now gives high-uniqueness guidance based on each field's inferred
  role, so continuous measures, dates, PII, and free text are not presented as
  ordinary categorical features.

### Fixed

- Automatic `mlall()` assessment supports mixed column labels, including tuple
  labels, on pandas 1.3.

---

## [0.1.5] — 2026-09-12

### Added

- Added `ml_plan(target=None, problem_type=None, features=None)` for structured,
  task-aware ML guidance and expanded `mlall()` to accept the same arguments.
- Added classification, regression, clustering, anomaly-detection, and
  dimensionality-reduction plans with task-specific preprocessing, validation,
  metrics, and cautions.
- Added target validation, binary/multiclass subtype detection, transparent
  classification/regression inference, explicit feature selection, and warnings
  for missing labels, small samples or classes, class imbalance, likely
  identifiers, possible target leakage, and ambiguous targets.

### Changed

- `mlall()` without an objective now lists the supported problem types instead of
  presenting a mixed ranking of supervised and unsupervised algorithms.
- ML stars and `/5` scores now represent estimated dataset fit within the selected
  task and are clearly separated from measured model performance. NowEDA does not
  fit models in this workflow.
- Documented the ML objective contract throughout the README, website, API reference,
  FAQ, examples, and playground. Forecasting remains separate until NowEDA can accept
  time columns, horizons, series identifiers, and time-aware validation.

---

## [0.1.4] — 2026-09-08

### Fixed

- Chunk readers close on exhaustion, explicit closure and errors. Loading indicators stop on generator closure or keyboard interruption; running tasks show elapsed time instead of an artificial percentage, and only completed operations show 100%.
- Updated the playground for pandas chunking, full-stream memory comparisons, measured DataFrame sizes, 0.1.4 evidence fields and strict JSON export. Removed obsolete saved outputs.
- PII detection recognizes supported card numbers with spaces or hyphens and checks their Luhn checksum. Counts represent matching cells, even with duplicate row indices; separate phone numbers in a card-containing cell remain detectable.
- VIF uses NumPy multivariate least squares with an intercept in every installation. Constant columns and insufficient complete observations return NaN; exact estimable collinearity returns infinity. Large finite VIF values are no longer rounded to infinity.
- Statistical reports support integer and tuple column labels and explain empty inputs. Duplicate column labels fail with a clear error instead of silently losing results.
- Base64 detection rejects short ordinary words such as `John`, validates encoding strictly, and requires additional evidence plus at least six matches and an 80% match rate in the first 20 nonmissing values.
- CLI JSON exports map undefined/nonfinite numbers to `null` and enforce strict JSON. The new `generate_json_report()` helper provides the same behavior in Python without changing the in-memory report.

### Changed

- Outlier penalties use the fraction of observed numeric cells flagged as IQR outliers: more than 1% deducts 5 points; more than 5% deducts 10 points from quality and readiness. Scores may differ from 0.1.3 for the same data.
- Reports add `score_breakdown` (including clamping adjustments) and `encoding_details` (sample size, matches and empirical confidence). Existing plugin output shapes remain unchanged.
- `encoding_df(include_confidence=True)` exposes sample evidence. HTML reports display score contributions and Base64 sample counts.
- JSON object keys use string column labels; ambiguous label conversions are rejected before writing.

---

## [0.1.3] — 2026-09-08

### Fixed

- PII, encoding, schema and categorical analysis support pandas string and categorical dtypes, including pandas 3 defaults.
- Cached reports refresh after DataFrame values or schema change; `refresh()` forces a new report.
- Cramér's V uses paired observations and the Pearson chi-square formula; undefined heatmap entries display N/A.
- Nullable numeric statistics no longer crash on undefined reductions; kurtosis is included.
- JSONL files default to line-delimited parsing.
- Restored `summary()` and exposed `__version__`.
- Corrected README bold labels, installation instructions, table schemas and image URLs.

### Changed

- `mlall(target="label")` checks the named classification target only. No target means no class-balance assessment. Imbalance means a largest/smallest observed class count ratio greater than 2.
- CSV/JSON and all chunked reads use pandas for consistent parsing. Automatic Spark routing is limited to large Parquet/ORC files without reader options.
- Added `excel`, `viz`, `ml`, and `test` extras; `full` includes every optional runtime feature.
- Release builds require tests and package checks before publication.

---

## [0.1.2] — 2026-04-20

### Changed

- Spark-backed loading is now part of the standard install, with automatic routing for large supported files
- `read_chunked()` now uses Spark automatically for large CSV/JSON files when appropriate
- Notebook, CLI, and accessor methods show a loading indicator while analysis is running
- GitHub Actions now publishes to PyPI automatically when the package version in `pyproject.toml` is new

---

## [0.1.0] — 2026-04-16

### Added

**Core**
- `noweda.read()` — unified file loading API supporting 28 file extensions
- `df.noweda` — pandas accessor for zero-boilerplate EDA
- `AutoEDAEngine` — modular engine orchestrating plugins → scorer → insights
- Lazy evaluation with per-accessor result caching

**Format support**
- `.csv`, `.tsv`, `.tab`, `.txt` — delimited text (auto-detects tab separator)
- `.xlsx`, `.xls`, `.xlsm`, `.xlsb`, `.ods`, `.odf`, `.odt` — spreadsheets
- `.json`, `.jsonl` — JSON and JSON Lines
- `.xml` — XML
- `.html`, `.htm` — HTML tables
- `.parquet`, `.feather`, `.orc` — columnar formats (optional: `pip install "noweda[parquet]"`)
- `.h5`, `.hdf`, `.hdf5` — HDF5 (optional: `pip install "noweda[hdf]"`)
- `.dta` — Stata
- `.sas7bdat`, `.xpt` — SAS
- `.sav`, `.zsav` — SPSS (optional: `pip install "noweda[spss]"`)
- `.pkl`, `.pickle` — Python pickle
- File extension detection is case-insensitive (`.CSV` works the same as `.csv`)

**Plugins (8 built-in)**
- `SchemaPlugin` — column role inference (id, categorical, numeric, datetime, text)
- `StatsPlugin` — descriptive statistics including skewness
- `MissingDataPlugin` — per-column missing rates
- `DuplicatesPlugin` — duplicate rows and constant columns
- `CorrelationPlugin` — Pearson correlation matrix
- `OutlierPlugin` — IQR-based outlier detection
- `PIIDetectorPlugin` — email address detection
- `EncodingDetectionPlugin` — Base64 encoding signal detection

**Scoring**
- `data_quality` score (0–100)
- `risk` score (0+)
- `model_readiness` score (0–100)

**Insights**
- 9 insight categories covering all plugin outputs and scores
- Human-readable, actionable text for every finding

**Reporting**
- Dark-themed, self-contained HTML report with score cards, tables, and visual bars
- JSON export
- CLI: `noweda <file> [--html OUTPUT] [--json OUTPUT]`

**Error handling**
- Extension check before file existence check — unsupported formats get a clear error listing valid options
- Missing optional dependency errors include the exact `pip install` command
