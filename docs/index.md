---
title: Automated Exploratory Data Analysis for Python and pandas
description: Use NowEDA to profile a pandas DataFrame, find missing values and duplicates, and decide what to check before modeling.
---

![](assets/noweda-wordmark-light.svg#only-light){ width="380" }
![](assets/noweda-wordmark-dark.svg#only-dark){ width="380" }

# NowEDA — Automated Exploratory Data Analysis for Python and pandas

[![PyPI version](https://img.shields.io/pypi/v/noweda?label=PyPI)](https://pypi.org/project/noweda/)

Find missing values, duplicate rows, and unusual columns in your pandas
DataFrame. NowEDA shows which checks to review first and gives you detailed
statistics when you want to investigate.

```bash
pip install noweda
```

Run this on an existing pandas DataFrame called `df`.

```python
import noweda

df.stats_eda()
```

[Run a complete example](quickstart.md){ .md-button .md-button--primary }
[Follow the full beginner tutorial](examples/basic-eda.md){ .md-button }
[Look up a method](api-reference.md){ .md-button }

## What you can do with the findings

- **Review a new dataset.** Check missing values, repeated rows, and unusual
  columns before you decide what to clean.
- **Compare two versions.** See how the dimensions, columns, scores, and detected
  risk signals changed after cleaning or between exports.
- **Prepare for machine learning.** Choose a target column and get guidance on
  the data checks, charts, and models to try. Follow the
  [pre-model data checks tutorial](examples/before-modeling.md).

NowEDA can also [export HTML and JSON reports](user-guide/reports.md) and
[profile a sample of a large file on disk](user-guide/reading-data.md). See the
[installation guide](installation.md) for supported formats and optional extras.
