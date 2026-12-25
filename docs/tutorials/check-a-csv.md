---
title: Check a CSV with NowEDA
description: Run a first data check and interpret duplicate rows and missing values in a small order export.
---

<div class="ndl-tutorial" markdown>

<div class="ndl-hero ndl-lesson-hero" markdown>

[All tutorials](index.md){ .ndl-back }

# Check a CSV

You received an order export. Before calculating revenue, check whether the
file counts an order twice or leaves any amounts blank.

</div>

## 1. Save the sample and install NowEDA

Copy these four synthetic orders to a file named `orders.csv` next to your
notebook or script.

```csv
order_id,total,channel
101,18,web
102,25,store
102,25,store
103,,web
```

Run this in your terminal.

```bash
python -m pip install noweda
```

## 2. Inspect the data

```python
from noweda import read_eda

orders = read_eda("orders.csv")
orders.stats_eda()
```

Look for **Findings to review** near the top of the output. This sample shows
two findings.

```text
• 1 repeated row (25.0% of rows). Confirm they are duplicate records before removing them.
• 'total' is missing in 1 of 4 rows (25.0%). Check why the values are missing before filling or dropping them.
```

Compare both rows for order 102 with the original export. Look up the total for
order 103 before using it in a revenue calculation.

## 3. Verify a cleanup

In this example the repeated row is an exact copy. Drop it and rerun the check.

```python
cleaned_orders = orders.drop_duplicates()
cleaned_orders.stats_eda()
```

You should now see three rows and one missing total. The missing value still
needs a decision.

[Next tutorial · Review and clean your own file](../examples/basic-eda.md){ .ndl-next }

</div>
