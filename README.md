<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/noweda-wordmark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/noweda-wordmark-light.svg" />
    <img src="./docs/assets/noweda-wordmark-fallback.svg" alt="NowEDA" width="220" />
  </picture>
</p>

<h1 align="center">Automated EDA for Python</h1>

<p align="center">
  See what needs attention in a new dataset.<br />
  NowEDA automates exploratory data analysis, from quality checks to charts and model guidance.
</p>

<p align="center">
  <strong><a href="https://nowdatalab.github.io/NowEDA/try-noweda/">Try NowEDA in your browser</a></strong> ·
  <a href="https://nowdatalab.github.io/NowEDA/tutorials/assets/customers-report.html">View a sample report</a> ·
  <a href="https://nowdatalab.github.io/NowEDA/">Documentation</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/noweda/"><img src="https://nowdatalab.github.io/NowEDA/assets/pypi-version.svg" alt="NowEDA version on PyPI" /></a>
  <a href="https://pepy.tech/projects/noweda"><img src="https://img.shields.io/pepy/dt/noweda?color=7858b2" alt="Total NowEDA downloads from PyPI" /></a>
  <a href="https://nowdatalab.github.io/NowEDA/installation/"><img src="./docs/assets/python-versions.svg" alt="Supported Python versions" /></a>
  <a href="https://github.com/NowDataLab/NowEDA/blob/main/LICENSE"><img src="./docs/assets/package-license.svg" alt="Package license" /></a>
</p>

<p align="center">
  <a href="https://nowdatalab.github.io/NowEDA/tutorials/assets/customers-report.html">
    <picture>
      <source media="(max-width: 560px) and (prefers-color-scheme: dark)" srcset="./docs/assets/readme-report-preview-mobile-dark.png" />
      <source media="(max-width: 560px) and (prefers-color-scheme: light)" srcset="./docs/assets/readme-report-preview-mobile-light.png" />
      <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-report-preview-dark.png" />
      <img src="./docs/assets/readme-report-preview-light.png" width="880" alt="Open the synthetic customer report. It shows 5,000 rows, 264 missing login times, 25 repeated rows, and a satisfaction score chart with 25 flagged scores." />
    </picture>
  </a>
</p>

## What NowEDA does

| When you need to | What NowEDA gives you |
| --- | --- |
| **Understand a new dataset** | `stats_eda()` puts missing values, duplicate rows, outliers, and possible personal information first. |
| **Explore patterns visually** | `viz_eda()` picks charts for your data. Choose a target to see how other columns relate to it. |
| **Pick a model to test** | `ml_eda()` ranks candidate models and flags class imbalance or possible data leakage. |
| **Verify a cleanup** | `compare_eda()` highlights changes in missingness, duplicates, data types, and distributions. |
| **Share or automate a review** | Export HTML and JSON, or work with the findings as pandas tables. |

## Quick start

### Install & Update NowEDA

Install NowEDA from a terminal.

```bash
pip install noweda
```

If you already have NowEDA, update it in the same environment.

```bash
pip install --upgrade noweda
```

NowEDA requires Python 3.8 or later and includes plotting. In a Jupyter notebook,
run `%pip install noweda` to install or `%pip install --upgrade noweda` to update
for the active kernel.
[Installation guide](https://nowdatalab.github.io/NowEDA/installation/)
· [Tested dependency versions](https://nowdatalab.github.io/NowEDA/dependency-compatibility/)

### 1. Analyze a CSV with `stats_eda()`

[Download the synthetic customers.csv](https://raw.githubusercontent.com/NowDataLab/NowEDA/main/examples/customers.csv)
and save it beside your notebook or script to follow all three examples.
**Use your own CSV** for this step by replacing `customers.csv` with your file path.

**Input**

```python
import noweda

df = noweda.read_eda("customers.csv")
df.stats_eda()
```

**Output** · **Findings to review**

| Finding | Result |
| --- | --- |
| Repeated rows | 25 of 5,000 (0.5%) |
| Missing `last_login_timestamp` values | 264 of 5,000 (5.3%) |

### 2. `viz_eda()` shows how a feature relates to churn

Remove the repeated rows in the sample before plotting. The `churned` column
records whether a customer left.

**Input**

```python
df = df.drop_duplicates()
df[["transaction_count", "churned"]].viz_eda(target="churned", max_plots=2)
```

**Output**

The class-count chart shows 3,769 customers stayed and 1,206 left. The fitted
curve below estimates a higher chance of churn among customers with fewer
transactions.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/churn-chart-dark.png" />
  <img src="./docs/assets/churn-chart-light.png" alt="NowEDA logistic chart showing a higher estimated chance of churn for customers with fewer transactions" />
</picture>

View the full-size chart in [light mode](https://nowdatalab.github.io/NowEDA/assets/churn-chart-light.png) or [dark mode](https://nowdatalab.github.io/NowEDA/assets/churn-chart-dark.png).

### 3. `ml_eda()` suggests a first model to test

Use the cleaned `df` from step 2. Give NowEDA the outcome and the two features
you want to evaluate.

**Input**

```python
columns = ["transaction_count", "satisfaction_score", "churned"]
model_data = df[columns]
model_data.ml_eda(target="churned")
```

**Output**

| Model check | Result |
| --- | --- |
| Problem type | Binary classification |
| Target | `churned` |
| Usable labels | 4,975 of 4,975 |
| Top candidate | Logistic Regression |
| Estimated fit | 7.2/10 |

Logistic regression gives you a baseline to measure. The class counts differ
by more than 2:1. Use a stratified split to keep both outcomes represented in
your training and test sets, then compare models using a metric such as
balanced accuracy.
[Walk through the pre-modeling checks](https://nowdatalab.github.io/NowEDA/examples/before-modeling/)

## Export a report from your terminal

To generate an HTML report and JSON results directly from a file, run this
in your terminal. Review exported reports for sensitive information before
sharing them.

```bash
noweda your-file.csv --html report.html --json report.json
```

## Go further

- **Inspect one column** with `df.profile_column_eda("amount")`.
- **Check the impact of a cleanup** with `df.compare_eda(cleaned_df)`.
- **Review possible personal information** with `df.pii_eda()`.
- **Reuse findings** with `df.report_eda()` for a dictionary or
  `df.insights_table_eda()` for a pandas table.
- **Analyze a large file** with `noweda.read_eda("data.csv", mode="large")`.
  The file stays on disk, and NowEDA tells you how many rows it analyzed.
  [Supported formats and sampling](https://nowdatalab.github.io/NowEDA/user-guide/reading-data/)

**Follow an example.** [Full beginner tutorial](https://nowdatalab.github.io/NowEDA/examples/basic-eda/) ·
[All tutorials](https://nowdatalab.github.io/NowEDA/tutorials/) ·
[Beginner playground](https://github.com/NowDataLab/NowEDA/blob/main/playground.ipynb) ·
[Advanced playground](https://github.com/NowDataLab/NowEDA/blob/main/playground_advanced.ipynb)

**Look up a command.** [API reference](https://nowdatalab.github.io/NowEDA/api-reference/) ·
[CLI reference](https://nowdatalab.github.io/NowEDA/cli/) ·
[FAQ](https://nowdatalab.github.io/NowEDA/faq/) ·
[Changelog](https://nowdatalab.github.io/NowEDA/changelog/)

NowEDA is alpha software released under the MIT license.
[Report an issue](https://github.com/NowDataLab/NowEDA/issues) ·
[Contributing guide](https://github.com/NowDataLab/NowEDA/blob/main/CONTRIBUTING.md) ·
[Code of Conduct](https://github.com/NowDataLab/NowEDA/blob/main/CODE_OF_CONDUCT.md)
