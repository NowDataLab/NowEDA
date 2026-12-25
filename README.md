<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/noweda-wordmark-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/noweda-wordmark-light.svg" />
  <img src="./docs/assets/noweda-wordmark-fallback.svg" alt="NowEDA" width="480" />
</picture>

[![PyPI version](https://img.shields.io/pypi/v/noweda?cacheSeconds=300)](https://pypi.org/project/noweda/)

# NowEDA — Automated Exploratory Data Analysis for Python and pandas

NowEDA automates the first review of a pandas DataFrame. In one call you can
find missing values, repeated rows, and unusual columns, then see which
findings need a closer look. Use it when you receive a new export, want to
verify a cleanup, or need to understand a dataset before building a model.

[Documentation](https://nowdatalab.github.io/NowEDA/) ·
[Tutorials](https://nowdatalab.github.io/NowEDA/tutorials/) ·
[Beginner playground](https://github.com/NowDataLab/NowEDA/blob/main/playground.ipynb) ·
[Advanced playground](https://github.com/NowDataLab/NowEDA/blob/main/playground_advanced.ipynb) ·
[API reference](https://nowdatalab.github.io/NowEDA/api-reference/) ·
[Changelog](https://nowdatalab.github.io/NowEDA/changelog/)

## What NowEDA does

| When you need to | What NowEDA gives you |
| --- | --- |
| **Understand a new dataset** | Prioritized findings, column types, descriptive statistics, and checks for missing values, duplicates, outliers, and possible personal information. |
| **Check what changed** | Before-and-after values for missingness, duplicate counts, data types, numeric summaries, and category shares. |
| **Explore a prediction question** | Charts for the target you choose, with model diagnostics where the data supports them and guidance on what to validate next. |
| **Share or automate the review** | A self-contained HTML report, JSON for scripts, and pandas tables for notebooks. |
| **Work with a large file** | A disk-backed workflow for CSV, gzip-compressed CSV, TSV, TAB, TXT, and Parquet, with analyzed rows shown alongside sampled results. |

Import NowEDA and call its methods directly on the DataFrames you already work
with. Start with a data check and add charts or modeling guidance when you need
them.

## Quick start

Requires Python 3.8 or later.

```bash
pip install noweda
```

Download [customers.csv](https://raw.githubusercontent.com/NowDataLab/NowEDA/main/examples/customers.csv)
and save it beside your notebook or script. It contains the same 5,000
synthetic customer records as the beginner playground. If you're using an
earlier release, run `pip install --upgrade noweda` to use the direct methods.

| Record ID | Transactions | Satisfaction | Last login | Churned |
| --- | ---: | ---: | --- | --- |
| REC-1000000 | 40 | 2.7 | Missing | yes |
| REC-1000001 | 43 | 3.4 | 2025-12-17 01:11 | yes |
| REC-1000002 | 109 | 4.1 | 2025-12-30 04:22 | no |

### 1. `stats_eda()` — Check the data

```python
from noweda import read_eda

df = read_eda("customers.csv")
df.stats_eda()
```

**Findings to review** appears near the top of the report.

```text
• 25 repeated rows (0.5% of rows). Confirm they are duplicate records before removing them.
• 'last_login_timestamp' is missing in 264 of 5,000 rows (5.3%). Check why the values are missing before filling or dropping them.
```

In this synthetic export, the repeated rows are known copies. On your own data,
check for duplicate imports before deleting rows and investigate missing
timestamps before filling them in.

**Use your own CSV** by passing its path to `read_eda()`. If you already have
a pandas DataFrame, run `import noweda` and call `df.stats_eda()` directly.

### 2. `viz_eda()` — Explore the data visually

The standard NowEDA install includes charts and fitted visual diagnostics.

```python
cleaned_df = df.drop_duplicates()
model_data = cleaned_df[["transaction_count", "satisfaction_score", "churned"]]
chart_data = model_data[["transaction_count", "churned"]]
chart_data.viz_eda(target="churned", max_plots=2)
```

The charts show how many customers stayed or left and how the estimated
probability of leaving falls as transaction count increases.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/churn-chart-dark.png" />
  <img src="./docs/assets/churn-chart-light.png" alt="NowEDA logistic chart showing estimated churn probability falling as transaction count increases" />
</picture>

### 3. `ml_eda()` — Get model guidance

```python
model_data.ml_eda(target="churned")
```

Example output excerpt

```text
Problem type: classification
Subtype: binary
Target: 'churned'
Usable labels: 4,975 of 4,975

Review before modeling:
  • Class counts differ by more than 2:1; use stratified splits and class-aware metrics.

What the selected features suggest
  • Approximately linear target structure appears in transaction_count, satisfaction_score.
    Start by validating logistic regression or a linear SVM.

Candidate methods (ranked by estimated fit)

  Logistic Regression
    Estimated fit: 7.2/10
```

Here, the target is whether a customer left. Since fewer customers left than
stayed, keep both groups represented when you split the data for validation.
The observed relationships support testing a simple logistic baseline first.
When the feature evidence is limited, NowEDA suggests a baseline without
assigning it a score.
[Walk through the pre-modeling checks](https://nowdatalab.github.io/NowEDA/examples/before-modeling/).

## What else you can do

- **Inspect one column** with `df.profile_column_eda("transaction_count")`.
- **Compare before and after cleaning** with `df.compare_eda(cleaned_df)`.
- **Check for possible personal information** with `df.pii_eda()`.
- **Use findings in your own code** with `df.report_eda()`.
- **Save a shareable HTML report** with `noweda customers.csv --html report.html` in your terminal.
- **Profile a sample of a file on disk** with [large mode](https://nowdatalab.github.io/NowEDA/user-guide/reading-data/).

## Choosing the right output

Use [the HTML report](https://nowdatalab.github.io/NowEDA/html-reports/) to
share findings and summary charts. Use `report_eda()` or JSON when you want to
track findings across runs or use them in other code. The
[advanced playground](https://github.com/NowDataLab/NowEDA/blob/main/playground_advanced.ipynb)
walks through these workflows with the full synthetic customer export.

Quality and readiness scores summarize the data checks that ran. Estimated
model fit helps shortlist candidates for validation. Pattern-based privacy
checks can miss sensitive values, so review reports before sharing them.

NowEDA is alpha software licensed under MIT. Use
[GitHub Issues](https://github.com/NowDataLab/NowEDA/issues) to report a
problem or suggest an improvement.
