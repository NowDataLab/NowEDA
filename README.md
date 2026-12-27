<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/noweda-wordmark-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/noweda-wordmark-light.svg" />
  <img src="./docs/assets/noweda-wordmark-fallback.svg" alt="NowEDA" width="480" />
</picture>

<a href="https://pypi.org/project/noweda/"><img src="./docs/assets/pypi-version.svg" alt="NowEDA version on PyPI" /></a>
<a href="https://nowdatalab.github.io/NowEDA/installation/"><img src="./docs/assets/python-versions.svg" alt="Supported Python versions" /></a>
<a href="https://github.com/NowDataLab/NowEDA/blob/main/LICENSE"><img src="./docs/assets/package-license.svg" alt="Package license" /></a>

# NowEDA — Automated Exploratory Data Analysis for Python and pandas

NowEDA automates the first review of a pandas DataFrame and puts the findings
that need your attention at the top.

**[Run NowEDA in your browser](https://nowdatalab.github.io/NowEDA/try-noweda/)** ·
[Preview a customer churn data review](https://nowdatalab.github.io/NowEDA/tutorials/assets/customers-report.html) ·
[Beginner playground](https://github.com/NowDataLab/NowEDA/blob/main/playground.ipynb) ·
[Tutorials](https://nowdatalab.github.io/NowEDA/tutorials/) ·
[Documentation](https://nowdatalab.github.io/NowEDA/)

## What NowEDA does

| When you need to | What NowEDA gives you |
| --- | --- |
| **Understand a new dataset** | Column types, summary statistics, and prioritized checks for missing values, duplicates, outliers, and possible personal information. |
| **Check a cleanup** | A before-and-after comparison of missing values, duplicate counts, column types, and distributions with `df.compare_eda(cleaned_df)`. |
| **Explore a prediction question** | Charts for your chosen target, model diagnostics where the data supports them, and guidance on which models to test. |
| **Share or automate a review** | A self-contained HTML report to share, JSON for scripts, and pandas tables for notebooks. |
| **Work with a large file** | [Large mode](https://nowdatalab.github.io/NowEDA/user-guide/reading-data/) analyzes a sample while keeping the source file on disk and shows how many rows were used. |

## Quick start

Requires Python 3.8 or later.

```bash
pip install noweda
```

In Jupyter, run `%pip install noweda` in a cell to install it for the active kernel.
[See installation commands for macOS, Linux, and Windows](https://nowdatalab.github.io/NowEDA/installation/#standard-install).

### 1. `stats_eda()` — Check the data

Run this four-row orders example in a notebook cell or Python script.

```python
import pandas as pd
import noweda

df = pd.DataFrame({
    "order_id": [101, 102, 102, 103],
    "total": [18.0, 25.0, 25.0, None],
    "channel": ["web", "store", "store", "web"],
})
df.stats_eda()
```

Start with **Findings to review** near the top of the report.

```text
• 1 repeated row (25.0% of rows). Confirm they are duplicate records before removing them.
• 'total' is missing in 1 of 4 rows (25.0%). Check why the values are missing before filling or dropping them.
```

If you were calculating revenue, first check whether order 102 was included
twice. Then look up order 103's missing total in the source.

### 2. `viz_eda()` — Explore the data visually

To explore which customer behaviors are associated with churn, download
[customers.csv](https://raw.githubusercontent.com/NowDataLab/NowEDA/main/examples/customers.csv)
and save it beside your notebook or script. It contains 5,000 synthetic
customer records from the beginner playground. The `churned` column records
whether a customer left. Charts are included with NowEDA.

```python
from noweda import read_eda

df = read_eda("customers.csv")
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

Continue with `model_data` from step 2. Pass `churned` as the target because
it is the outcome you want to predict.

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

Since fewer customers left than stayed, keep both groups represented in your
validation split. The fit score makes logistic regression a starting point.
Compare it with another candidate on held-out data before choosing a model.
[Walk through the pre-modeling checks](https://nowdatalab.github.io/NowEDA/examples/before-modeling/).

## Work with your own data

If you already have a pandas DataFrame, run `import noweda` and call
`df.stats_eda()` in the same Python session.

**Use your own CSV** by replacing `your-file.csv` with the path to your file.

```python
from noweda import read_eda

df = read_eda("your-file.csv")
df.stats_eda()
```

You can also pass an Excel (`.xlsx`) or Parquet (`.parquet`) file to
`read_eda()`. [See supported formats and reader options](https://nowdatalab.github.io/NowEDA/user-guide/reading-data/).

To save a report directly from a file, run this in your terminal. Open the
HTML report in a browser or use the JSON in a script.

```bash
noweda your-file.csv --html report.html --json report.json
```

[Follow a dataset from cleanup to a shareable report](https://nowdatalab.github.io/NowEDA/examples/basic-eda/).

## What else you can do

| Task | How | What you get |
| --- | --- | --- |
| Inspect one column | `df.profile_column_eda("transaction_count")` | A closer look at missing values and the column’s distribution. |
| Review possible personal information | `df.pii_eda()` | Pattern matches to review before sharing results. |
| Use findings in Python | `df.report_eda()` | A dictionary for tracking findings across runs or using them in your own code. |

Review exported reports for sensitive information before sharing them.

## Learn more

[Advanced playground](https://github.com/NowDataLab/NowEDA/blob/main/playground_advanced.ipynb) ·
[API reference](https://nowdatalab.github.io/NowEDA/api-reference/) ·
[CLI reference](https://nowdatalab.github.io/NowEDA/cli/) ·
[FAQ](https://nowdatalab.github.io/NowEDA/faq/) ·
[Code of Conduct](https://github.com/NowDataLab/NowEDA/blob/main/CODE_OF_CONDUCT.md) ·
[Changelog](https://nowdatalab.github.io/NowEDA/changelog/)

NowEDA is alpha software licensed under MIT. Use
[GitHub Issues](https://github.com/NowDataLab/NowEDA/issues) to report a
problem or suggest an improvement.
