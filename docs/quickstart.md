---
title: Quick Start with NowEDA
description: Run automated EDA on a small pandas DataFrame and interpret your first findings with NowEDA.
---

# Quick Start with NowEDA

## Install

```bash
pip install noweda
```

For the direct methods in the current checkout, see the [installation guide](installation.md).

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

```text
• 1 repeated row (25.0% of rows). Confirm they are duplicate records before removing them.
• 'total' is missing in 1 of 4 rows (25.0%). Check why the values are missing before filling or dropping them.
```

- Order 102 appears twice. Check whether both rows came from the same import
  before calling `drop_duplicates()`.
- Order 103 has no total. Check the source before deciding how to handle it.
  A missing value might come from an incomplete export or from an order that
  has yet to be billed.

Look below the findings for column types, statistics, and details. NowEDA
prints findings for you to review. Your rows and values stay as they were.

## Use your own data

Replace the example DataFrame with `pd.read_csv("orders.csv")` and call
`df.stats_eda()` again. You can also load data with
[`read_eda()`](user-guide/reading-data.md).

- [Generate an HTML report from a CSV](examples/csv-report.md)
- [Check a DataFrame before training a model](examples/before-modeling.md)
- [Explore the DataFrame methods and advanced options](user-guide/accessor.md)
- [Look up any NowEDA method in the API reference](api-reference.md)

## Practice in a notebook

- [Beginner playground](https://github.com/codewithdaniel1/NowEDA/blob/main/playground.ipynb) uses a 5,000-row customer sample to practice the first three commands.
- [Advanced playground](https://github.com/codewithdaniel1/NowEDA/blob/main/playground_advanced.ipynb) covers model boundaries, regression, clustering, target leakage, and large files.
