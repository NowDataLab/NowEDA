---
title: Generate an EDA Report from a CSV in Python
description: Profile a CSV, check missing values and duplicate rows, and export an HTML report with NowEDA.
---

# Generate an EDA report from a CSV in Python

You've received an order export and want to check it before sharing a summary.
Save these sample rows as `orders.csv`.

```csv
order_id,total,channel
101,18,web
102,25,store
102,25,store
103,,web
```

Install NowEDA, then run the second command in the same folder as the file.

```bash
pip install noweda
noweda orders.csv --html report.html
```

Open `report.html` in your browser. The **Duplicates & Constants** section
reports one repeated row. The **Missing Values** section shows that `total`
is missing in 25% of rows. Check whether order 102 was imported twice and look
up the missing total for order 103 in the source system.

## Run the same checks in a notebook

```python
import pandas as pd
import noweda

orders = pd.read_csv("orders.csv")
orders.stats_eda()
```

Once you've confirmed the duplicate came from an import, remove the exact
repeat and compare the result.

```python
cleaned_orders = orders.drop_duplicates()
orders.compare_eda(cleaned_orders)
```

The comparison shows four rows before cleaning and three afterward. The missing
total still needs a decision. Run `cleaned_orders.stats_eda()` to see it in
the follow-up review.

[Export reports from Python](../html-reports.md) · [Read the quick start](../quickstart.md)
