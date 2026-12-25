---
title: Review and Clean Your Own File with NowEDA
description: Open a CSV or Excel export, investigate repeated rows, compare the cleanup, and save an HTML report.
---

<div class="ndl-tutorial" markdown>

<div class="ndl-hero ndl-lesson-hero" markdown>

[All tutorials](../tutorials/index.md){ .ndl-back }

# Review and clean your own file

You’ve received an export and want to use it for analysis. Check whether any
records were copied twice, decide what to remove, and save a summary of what
still needs attention.

</div>

## 1. Open the file and run the first check

Use your own CSV or download
[`customers.csv`](https://raw.githubusercontent.com/NowDataLab/NowEDA/main/examples/customers.csv),
which has 5,000 synthetic customer records. If you’re new to NowEDA, start with
the [installation and first example](../quickstart.md).

```python
from noweda import read_eda

data = read_eda("customers.csv")
data.stats_eda()
```

Replace `customers.csv` with the path to your file. If Python reports that the
file is missing, use its full path. For an Excel workbook, pass the `.xlsx`
file to `read_eda()`. If the table is on another sheet, pass its name, as in
`read_eda("customers.xlsx", sheet_name="Export")`.

## 2. Check why the same rows appear twice

In the sample, **Findings to review** reports 25 repeated rows and 264 missing
last-login timestamps. Start with the repeated rows. `keep=False` marks every
copy. Sorting by record ID puts matches next to each other.

```python
repeated = data[data.duplicated(keep=False)]
print(repeated.sort_values("record_id").head(4))
```

The first two record IDs each appear twice with identical values in the
sample. These rows were copied to simulate a duplicate import. On your own
data, replace `record_id` with the relevant column name, or use
`print(repeated.head())` to see the rows in their original order. Check what one
row represents and compare repeats against the source. A customer ID can
appear on several transactions, for example. If you can’t confirm that the
rows are copies, keep them and document the finding.

## 3. Verify what changed

Once you’ve confirmed that the exact repeats are copies, create a cleaned
table. The original file stays on disk so you can review it again.

```python
cleaned = data.drop_duplicates()
data.compare_eda(cleaned)
```

In the sample, **Dataset Dimensions** goes from 5,000 to 4,975 rows. The
duplicate count goes from 25 to zero. There are still 262 missing last-login
timestamps. Check the source for missing events or ask whether those customers
ever logged in before deciding how to handle the blanks.

## 4. Save the findings

Save an HTML report from the cleaned table. If you kept the original rows,
use `data.report_eda()` in place of `cleaned.report_eda()`.

```python
from noweda.report.html import generate_html_report

generate_html_report(cleaned.report_eda(), "customer-review.html")
```

Open `customer-review.html` in your browser and review it for sensitive
information before sharing. For the sample, you can tell a teammate that you
removed 25 confirmed copies and that the missing login timestamps still need
investigation.

[Next tutorial · Share an HTML report from the terminal](../tutorials/share-an-html-report.md){ .ndl-next }

</div>
