---
title: From Raw Data to a Report with NowEDA
description: Follow one customer dataset from a first data check through cleanup, charts, model guidance, and an HTML report.
---

<div class="ndl-tutorial" markdown>

<div class="ndl-hero ndl-lesson-hero" markdown>

[All tutorials](../tutorials/index.md){ .ndl-back }

# From raw data to a report

You’ve received a customer export and want to understand which customers are
more likely to leave. Check the data, verify a cleanup, read the charts, choose
a model to test, and share what you found. Run the examples in order using the
same file throughout.

</div>

## 1. Open the file and run the first check

Download
[`customers.csv`](https://raw.githubusercontent.com/NowDataLab/NowEDA/main/examples/customers.csv),
which has 5,000 synthetic customer records. Save it beside your notebook or
script. If you’re new to NowEDA, start with the
[installation and first example](../quickstart.md).

```python
from noweda import read_eda

data = read_eda("customers.csv")
data.stats_eda()
```

If Python reports that the file is missing, pass its full path to `read_eda()`.

## 2. Check why the same rows appear twice

In the sample, **Findings to review** reports 25 repeated rows and 264 missing
last-login timestamps. Start with the repeated rows. `keep=False` marks every
copy. Sorting by record ID puts matches next to each other.

```python
repeated = data[data.duplicated(keep=False)]
print(repeated.sort_values("record_id").head(4))
```

The first two record IDs each appear twice with identical values in the
sample. These rows were copied to simulate a duplicate import. With real data,
check what one row represents and compare repeats against the source. One
customer ID can appear on several valid transactions. If you can’t confirm
that rows are copies, keep them and document the finding.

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

## 4. Ask a question and read the charts

Start with one question. Do customers who make fewer transactions leave more
often? The outcome is `churned`, where `yes` means the customer left. Pass the
transaction count and the outcome to `viz_eda()`.

```python
chart_data = cleaned[["transaction_count", "churned"]]
charts = chart_data.viz_eda(target="churned", max_plots=2)
```

The first chart shows 3,769 customers who stayed and 1,206 who left. In the
second chart, the fitted curve slopes down as transaction count rises. That
gives you a relationship to investigate. For a closer look at the transaction
counts, try `cleaned.profile_column_eda("transaction_count")`.

![Fitted churn probability falls as transaction count rises in the synthetic customer dataset.](../assets/churn-chart-light.png#only-light){ .ndl-chart }
![Fitted churn probability falls as transaction count rises in the synthetic customer dataset.](../assets/churn-chart-dark.png#only-dark){ .ndl-chart }

## 5. Pick a first model to test

Use transaction count and satisfaction score as inputs. Before using either
one in a real prediction, check that it would be available before the customer
leaves.

```python
model_data = cleaned[["transaction_count", "satisfaction_score", "churned"]]
model_data.ml_eda(target="churned")
```

The output identifies binary classification, meaning there are two possible
answers. It suggests logistic regression as a first model to try. When you
test it, keep both groups represented in your training and test data and
check how well it identifies the customers who left.

## 6. Save the report and share your conclusion

Save an HTML report from the cleaned table.

```python
from noweda.report.html import generate_html_report

generate_html_report(cleaned.report_eda(), "customer-review.html")
```

Open `customer-review.html` in your browser and review it for sensitive
information before sharing. Send it with a short note about the cleanup and
what you’d do next.

> I removed 25 confirmed copies. The 262 missing login timestamps still need
> investigation. Customers with fewer transactions tended to leave more often
> in this sample, so I’d test logistic regression first.

## Try the same workflow on your file

Replace `customers.csv` with the path to your CSV or Excel workbook. To open a
specific Excel sheet, use `read_eda("customers.xlsx", sheet_name="Export")`.
Replace `record_id` with your record identifier, or use `print(repeated.head())`
to review the rows in their original order. If you keep the original rows, use
`data` in place of `cleaned` in the remaining steps. Choose the outcome and
inputs that match your question, or go straight to the report for a data
quality review.

[Practice in the beginner playground](https://github.com/NowDataLab/NowEDA/blob/main/playground.ipynb){ .ndl-next }

</div>
