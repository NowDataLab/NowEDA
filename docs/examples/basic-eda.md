---
title: Review and Compare a Customer Export with pandas
description: Use NowEDA to find duplicate customer records, inspect missing timestamps, and compare the export before and after cleaning.
---

# Review and compare a customer export

Download [`customers.csv`](https://raw.githubusercontent.com/codewithdaniel1/NowEDA/main/examples/customers.csv)
and save it beside your notebook or script. The file contains 5,000 synthetic
customer records from the beginner playground.

```bash
pip install noweda
```

## Find what needs review

```python
import pandas as pd
import noweda

customers = pd.read_csv("customers.csv")
customers.stats_eda()
```

**Findings to review** reports 25 repeated rows and 264 missing last-login
timestamps. Check the repeated rows before choosing what to remove.

```python
repeated = customers.duplicated(keep=False)
print(customers.loc[repeated].sort_values("record_id").head(4))
```

Each of the first two record IDs appears twice with the same values. These
repeats were added to the synthetic file to simulate duplicate imports. Check
the source when you see repeated records in your own data.

## Compare the cleaned export

```python
cleaned = customers.drop_duplicates()
customers.compare_eda(cleaned)
```

**Dataset Dimensions** shows a change from 5,000 to 4,975 rows. Both tables
have five columns. The 25 removed rows account for 0.5% of the original table.

```python
print(cleaned["last_login_timestamp"].isna().sum())
```

```text
262
```

Most missing timestamps remain after cleaning. Look for missing events in the
source or ask whether those customers ever logged in before deciding how to
handle the gaps.

[Open the beginner playground](https://github.com/codewithdaniel1/NowEDA/blob/main/playground.ipynb) ·
[Check a dataset before modeling](before-modeling.md)
