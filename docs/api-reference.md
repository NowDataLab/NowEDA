# API Reference

This reference lists the NowEDA loaders, all 20 pandas DataFrame methods,
the six analysis methods available in large mode, report exporters, the
command-line interface, and the plugin extension API. For a first run, see
the [Quick Start](quickstart.md).

## Loading data

Import either loader directly from `noweda`. This also enables the DataFrame methods.

| Package export | Returns |
|---|---|
| `read_eda(file_path, mode="small", chunksize=10_000, **kwargs)` | A pandas DataFrame in small mode or a disk-backed `LargeDataset` in large mode |
| `read_chunked_eda(file_path, chunksize=10_000, concat=True, **kwargs)` | One pandas DataFrame with `concat=True`, or an iterator yielding one DataFrame per chunk with `concat=False` |
| `noweda.LargeDataset` | The class returned by `read_eda(mode="large")` |
| `noweda.__version__` | The installed NowEDA version as a string |

### `read_eda()`

Pass a file path as a string or path-like object. Small mode loads the input
into memory and forwards reader options such as `nrows`, `sep`, or
`sheet_name` to the underlying format reader. Its `chunksize` argument
controls large-mode analysis. For streaming delimited text or line-delimited
JSON in batches, use `read_chunked_eda()`. The [Reading Data
guide](user-guide/reading-data.md) lists every supported extension and its
dependencies.

Large mode supports CSV, gzip-compressed CSV, TSV, TAB, TXT, and Parquet.
Delimited files in large mode use the first row as column names. For a
headerless file, pass `header=None` in small mode or to `read_chunked_eda()`.
Pass a positive integer for `chunksize` to set the default analysis sample limit.
Extra reader options raise `ValueError`. Missing files raise
`FileNotFoundError`, and unsupported extensions or modes raise `ValueError`.

```python
from noweda import read_eda

df = read_eda("customers.csv")
df.stats_eda()
```

### `read_chunked_eda()`

Specify the number of rows per chunk as a positive integer. This loader
supports delimited text (`.csv`, `.csv.gz`, `.tsv`, `.tab`, `.txt`) and line-delimited
JSON (`.json`, `.jsonl`). Additional reader options go to pandas. With
`concat=True`, the combined DataFrame must fit in memory. Wrap a
`concat=False` iterator in `contextlib.closing()` if the loop may stop early.

For chunked JSON, put one object on each line. For a top-level array,
use `read_eda("data.json")` or `read_eda("data.jsonl", lines=False)`.
An empty JSON Lines file yields no chunks or an empty DataFrame with `concat=True`.

```python
from contextlib import closing
from noweda import read_chunked_eda

with closing(read_chunked_eda("customers.csv", concat=False)) as chunks:
    for chunk in chunks:
        print(len(chunk))
```

## DataFrame methods

Top-value frequencies in the overview and column profile use nonmissing
values. Missing and outlier percentages use all rows. An empty table shows
`N/A` when there is no denominator.

Import NowEDA once to make these methods available on pandas DataFrames
from any source, including frames already loaded in that session. If a method
name is already registered, NowEDA preserves it and warns at import. Access
a column with the same name using brackets, for example `df["score_eda"]`.

### Explore and compare

| Signature | Result |
|---|---|
| `df.stats_eda(sample=None)` | Prints the dataset review and returns `None` |
| `df.viz_eda(sample=None, target=None, max_plots=15, *, problem_type=None)` | Renders charts and returns a dictionary-like `VizResult` |
| `df.ml_eda(target=None, problem_type=None, features=None, plan=False, sample=None)` | Prints guidance and returns `None` by default or a dictionary with `plan=True` |
| `df.profile_column_eda(column_name)` | Prints a profile of one column and returns `None` |
| `df.compare_eda(other_df)` | Prints how two DataFrames differ and returns `None` |

For `stats_eda()`, `viz_eda()`, and `ml_eda()`, `sample=None` uses all
loaded rows. A positive integer caps the number of rows analyzed. When
sampling is needed, NowEDA selects rows reproducibly and prints the sample
size and total.

#### `df.stats_eda()`

Shows findings to review, quality and readiness scores, column roles,
descriptive statistics, temporal signals, plugin findings, and preprocessing
suggestions.

Positive and negative infinity trigger a column warning. The `infinite`
count appears in the column's statistics when present. Infinite values
remain in the data and are counted separately from missing values.

#### `df.viz_eda()`

With `target=None`, NowEDA chooses general plots such as distributions,
missingness, correlations, and unsupervised diagnostics. Choose a target
column to add supervised diagnostic plots. With a target, set
`problem_type="classification"` or `problem_type="regression"` to override
inference. Fitted diagnostics keep exact duplicate records together when
splitting training and validation. `max_plots` is a positive limit on
individual panels, including subplots. The normal NowEDA installation includes
the plotting dependencies.

The result provides `figures`, `plot_titles`, `plots_generated`,
`selected_features`, `associations`, `model_signals`, `diagnostic_models`,
and `scope`. See [Visual ML Diagnostics](visual-diagnostics.md) for the
complete result schema and guidance on reading the plots and diagnostic fits.

#### `df.ml_eda()`

Convert mixed class labels to one consistent type before requesting a
classification chart or plan. Unused categories are ignored. Predictors
must vary on rows with an observed target.

With no objective, NowEDA suggests targets for review and summarizes
unsupervised options. Choose `target` explicitly for supervised guidance.
If you leave `problem_type` unset with a target, NowEDA infers classification
or regression from the target values.

| `problem_type` | Target |
|---|---|
| `"classification"` | Required. `"binary_classification"` and `"multiclass_classification"` also request a particular subtype. |
| `"regression"` | Required |
| `"clustering"` | Omit |
| `"anomaly_detection"` | Omit |
| `"dimensionality_reduction"` | Omit |

Use `features` to pass a sequence of input column labels excluding the
target. For example, `df.ml_eda(target="churned", features=["tenure", "plan"], plan=True)`
prints the guidance and returns it for reuse. The plan contains
`problem_type`, `problem_subtype`, `target`, `target_summary`, `features`,
`inferred`, `inference_reason`, `recommendations`, `preprocessing`,
`evaluation`, `warnings`, `assessment`, `supervised_unavailable`, and
`supported_problem_types`. `visual_diagnostics` is included when diagnostics
can be built for the supplied target. Each recommendation has `name`,
`score`, `why`, and `caution`. A numeric `score` is an estimate from 0 to 10.
Limited supervised evidence produces an unscored baseline with `score=None`.
See [Task-Aware ML Guidance](ml-guidance.md) for inference rules, accepted
aliases, and examples.

#### `df.profile_column_eda(column_name)`

Shows the inferred role, missingness, numeric summaries and skewness, or
categorical value counts. Transformation suggestions depend on the observed
values. Values are hidden for columns with personal data signals. An unknown,
empty, or all-missing column prints a message.

#### `df.compare_eda(other_df)`

Pass the second pandas DataFrame as `other_df`. The comparison covers changes
in dimensions, schema, duplicates, missingness, scores, numeric summaries,
category shares, and possible personal data. Pandas' built-in `df.compare()`
is also available for comparing aligned cells.

### Get structured results

| Signature | Result |
|---|---|
| `df.report_eda()` | Complete report dictionary |
| `df.summary_eda()` | Raw plugin results dictionary, equivalent to the report's `results` |
| `df.insights_eda()` | List of readable finding strings, equivalent to `insights` |
| `df.score_eda()` | Score dictionary with `data_quality`, `model_readiness`, and `risk` |
| `df.refresh_eda()` | Reruns analysis and returns the new complete report dictionary |

The report contains `dimensions`, `results`, `scores`, `insights`,
`score_breakdown`, and `encoding_details`. NowEDA calculates a data and
schema fingerprint to detect changes before reusing cached results. The
returned dictionaries and lists are copies you can edit independently.
[Understanding Reports](user-guide/reports.md) describes each field, and
[Scoring](scoring.md) explains the score ranges and rules.

### Get pandas tables

Each method below returns a pandas DataFrame. Use the table methods when you
want to filter findings, display them in a notebook, or export them to CSV.

| Signature | Returned table |
|---|---|
| `df.schema_eda()` | One row per column with `Column`, `dtype`, `role`, `confidence`, `unique`, and `uniqueness_ratio` |
| `df.stats_table_eda()` | One row per column with `Column`, `dtype`, `count`, `missing`, `unique`, and type-specific statistics |
| `df.missing_eda(format="percentage")` | `Column` and `Missing_Data`. Use `format="number"` for counts. |
| `df.duplicates_eda()` | `Metric` and `Value` rows for total rows, duplicate rows, and the names of constant columns |
| `df.correlation_eda()` | Pearson correlation matrix with numeric column names as its index and columns |
| `df.outliers_eda(format="number")` | `Column` and `Outliers` for numeric columns. Use `format="percentage"` for percentages of all rows. |
| `df.pii_eda()` | `Column`, `PII_Type`, and `Count` for matching [personal data patterns](plugins/pii.md) |
| `df.encoding_eda(include_confidence=False)` | `Column` and `Encoding_Type`. Set `include_confidence=True` to add `Sample_Size`, `Matches`, and `Confidence`. |
| `df.scores_table_eda()` | One `Value` column with score names as the index |
| `df.insights_table_eda(full_line=True)` | One `Insight` column. Set `full_line=False` to shorten entries longer than 50 characters. |

If the input has no columns, `schema_eda()` and `stats_table_eda()` return
zero rows with the base columns listed above. An input with column names but
no rows still produces one row per input column.

Numeric summary fields include `mean`, `median`, `std`, `min`, `max`,
`q25`, `q75`, `skewness`, and `kurtosis`. Text summaries can include
`top_value` and `top_freq`. Fields depend on the available data and any
personal data signals.

Missingness and outlier percentages are returned as formatted text. For both
tables, any `format` other than `"number"` or `"percentage"` raises a `ValueError`.
Encoding confidence is the fraction of sampled values that matched a
[Base64 signal](plugins/encoding.md). An empty PII or encoding table means
the corresponding check produced no findings.

## Large-mode datasets

Use `data = read_eda("customers.csv", mode="large")` to create a disk-backed
dataset. The exported class also accepts
`noweda.LargeDataset(file_path, *, chunksize=10_000, **read_kwargs)` directly.
Extra reader options raise `ValueError` here as well.

| Preview or metadata | Result |
|---|---|
| `data.head(n=5)` | The first `n` source rows as a pandas DataFrame. A negative `n` omits the last `abs(n)` rows. |
| `data.columns` | List of source column names |
| `data.row_count` or `len(data)` | Exact source row count |
| `data.shape` | Exact `(rows, columns)` tuple |

| Supported analysis method | What it does |
|---|---|
| `data.stats_eda(sample=None)` | Prints the statistical review |
| `data.viz_eda(sample=None, target=None, max_plots=15, *, problem_type=None)` | Draws charts and returns their scope |
| `data.ml_eda(target=None, problem_type=None, features=None, plan=False, sample=None)` | Prints modeling guidance |
| `data.profile_column_eda(column_name, sample=None)` | Profiles one column |
| `data.compare_eda(other, sample=None)` | Compares two large inputs or a large input and an in-memory DataFrame |
| `data.report_eda(sample=None)` | Returns structured findings with sample metadata |

All six methods use the loader's `chunksize` by default, which starts at
10,000 rows. A positive `sample` overrides the limit for that call and
applies to both large inputs in a comparison. An in-memory comparison input
uses its loaded rows. NowEDA uses all source rows when
they fit within the limit, and announces the scope whenever it runs an
analysis. The returned report's `dimensions` describe the analyzed rows.
Its `large_mode` dictionary contains the source path, exact source
`rows` and `columns`, `sample_rows`, and `result_scope`. In a comparison,
the displayed dimensions describe the data analyzed for each input.
Use the pandas DataFrame returned by `data.head()` to run a table method on
a preview.

## Sparse and Arrow columns

Numeric statistics may use a temporary array for one column. Sparse columns
are omitted from the report correlation matrix and VIF calculation to avoid
expanding the whole dataset in memory.

## Report exports

Both functions accept a report dictionary and an output path. They write
the file and return `None`.

| Import location | Signature | File written |
|---|---|---|
| `noweda.report.html` | `generate_html_report(report, output_path)` | Self-contained HTML |
| `noweda.report.json` | `generate_json_report(report, output_path)` | UTF-8 JSON |

```python
from noweda.report.html import generate_html_report
from noweda.report.json import generate_json_report

report = df.report_eda()
generate_html_report(report, "customers.html")
generate_json_report(report, "customers.json")
```

JSON exports convert nonfinite numeric values to `null` and column labels to
strings. Colliding labels or unsupported custom values raise before any
file is written. See [Understanding Reports](user-guide/reports.md) for
export examples and the report structure.

## CLI entry point

```text
noweda FILE [--mode {small,large}] [--sample ROWS] [--html PATH] [--json PATH]
noweda --help
```

| Argument | Behavior |
|---|---|
| `FILE` | Loads the dataset in small mode and prints its analysis |
| `--mode large` | Keeps CSV, gzip-compressed CSV, TSV, TAB, TXT, or Parquet on disk and analyzes a sample |
| `--sample ROWS` | Sets a positive sample limit for large mode. The default is 10,000 rows. |
| `--html PATH` | Also writes an HTML report |
| `--json PATH` | Also writes a JSON report |
| `-h`, `--help` | Shows usage and exits |

For Python entry-point integrations, `noweda.cli.main()` reads arguments
from `sys.argv`.

## Plugins and extension API

| Import location | Public interface | Result or contract |
|---|---|---|
| `noweda.core.engine` | `AutoEDAEngine(plugins)`, `engine.run_df(df)` | Runs the supplied plugins on a pandas DataFrame and returns a report dictionary |
| `noweda.plugins.base` | `BasePlugin`, `plugin.run(df)` | Implement `run(df)` to return a dictionary and give the plugin a unique `name` key |
| `noweda.plugins` | `default_plugins()` | Returns a fresh list of the eight built-in plugin instances |
| `noweda.scoring.scorer` | `Scorer()`, `scorer.compute(results, explain=False)` | Returns scores by default, or a `(scores, breakdown)` tuple with `explain=True` |
| `noweda.insights.generator` | `InsightGenerator()`, `generator.generate(results, scores)` | Returns a list of readable findings |
| `noweda.ml_utils` | `calculate_vif(df, numeric_cols=None)` | Returns variance inflation factors keyed by numeric column |

See [Writing Custom Plugins](plugins/custom.md) for a complete example.
Use JSON-compatible values in custom results you plan to export.

### Built-in plugin classes

Import any of these classes from `noweda.plugins` or from its module
below. Construct it without arguments and call `plugin.run(df)` for its
result, or let `AutoEDAEngine` store the result under its key.

| Class | Module | Result key |
|---|---|---|
| `SchemaPlugin` | `noweda.plugins.schema` | [`schema`](plugins/schema.md) |
| `StatsPlugin` | `noweda.plugins.stats` | [`stats`](plugins/stats.md) |
| `MissingDataPlugin` | `noweda.plugins.missing` | [`missing`](plugins/missing.md) |
| `DuplicatesPlugin` | `noweda.plugins.duplicates` | [`duplicates`](plugins/duplicates.md) |
| `CorrelationPlugin` | `noweda.plugins.correlation` | [`correlation`](plugins/correlation.md) |
| `OutlierPlugin` | `noweda.plugins.outliers` | [`outliers`](plugins/outliers.md) |
| `PIIDetectorPlugin` | `noweda.plugins.pii` | [`pii`](plugins/pii.md) |
| `EncodingDetectionPlugin` | `noweda.plugins.encoding` | [`encoding`](plugins/encoding.md) |

### `calculate_vif()`

Pass `numeric_cols` to restrict the calculation to specific columns. Rows
with missing or infinite values in selected columns are excluded. The
function returns an empty dictionary for fewer than two columns, `NaN` for
undefined fits, and infinity for exact collinearity with sufficient observations.
