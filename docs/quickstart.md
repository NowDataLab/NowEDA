---
title: Quick Start with NowEDA
description: Run automated EDA on a small pandas DataFrame and interpret your first findings with NowEDA.
---

# Quick Start with NowEDA

## Install

```bash
pip install noweda
```

If you installed an earlier release, run `pip install --upgrade noweda`
to use the direct DataFrame methods.
See [installation](installation.md#standard-install) for PowerShell and
Jupyter commands.

## Run your first data check

Paste this into a notebook cell or Python script. The four rows are a small
order export you can use immediately.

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

The import makes NowEDA's methods available on pandas DataFrames, including
tables you have already loaded.

## Read the first findings

Look for **Findings to review** near the top of the output.

- Order 102 appears twice. Check whether both rows came from the same import
  before calling `drop_duplicates()`.
- Order 103 has no total. Check the source before deciding how to handle it.
  A missing value might come from an incomplete export or from an order that
  has yet to be billed.

Look below the findings for column types, statistics, and details. NowEDA
prints findings for you to review. Your rows and values stay as they were.

## Follow the full workflow

Use one customer export to review the data, check a cleanup, read the charts,
pick a model to test, and share a report. Then try the workflow on your own CSV
or Excel file.

[Next tutorial · From raw data to a report](examples/basic-eda.md){ .md-button .md-button--primary }

## Practice in a notebook

- [Beginner playground](https://github.com/NowDataLab/NowEDA/blob/main/playground.ipynb) uses a 5,000-row customer sample to practice the first three commands.
- [Advanced playground](https://github.com/NowDataLab/NowEDA/blob/main/playground_advanced.ipynb) covers model boundaries, regression, clustering, target leakage, and large files.
