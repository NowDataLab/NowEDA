---
title: Explore Customer Churn with NowEDA
description: Use NowEDA charts and model guidance to explore a binary outcome before training a model.
---

<div class="ndl-tutorial" markdown>

<div class="ndl-hero ndl-lesson-hero" markdown>

[All tutorials](index.md){ .ndl-back }

# Explore customer churn

Churn means a customer leaves. In this walkthrough, you’ll look at how two
customer measurements relate to churn and choose a baseline to validate.

</div>

## 1. Choose the outcome and candidate inputs

Download [customers.csv](https://raw.githubusercontent.com/NowDataLab/NowEDA/main/examples/customers.csv)
and save it next to your notebook or script. After removing the known duplicates
in this synthetic sample, keep the two candidate inputs and the outcome.

```python
from noweda import read_eda

customers = read_eda("customers.csv")
cleaned = customers.drop_duplicates()
fields = [
    "transaction_count",
    "satisfaction_score",
    "churned",
]
model_data = cleaned[fields]
```

Think about when each input would be available. A satisfaction score recorded
after someone leaves would leak information from the outcome.

## 2. Read the charts

```python
chart_data = model_data[["transaction_count", "churned"]]
chart_data.viz_eda(target="churned", max_plots=2)
```

The first chart counts how many customers stayed (3,769) or left (1,206).
Follow the fitted logistic curve to see how estimated churn
probability falls as transaction count rises in this sample.

![Fitted churn probability falls as transaction count rises in the synthetic customer dataset.](../assets/churn-chart-light.png#only-light){ .ndl-chart }
![Fitted churn probability falls as transaction count rises in the synthetic customer dataset.](../assets/churn-chart-dark.png#only-dark){ .ndl-chart }

## 3. Choose a baseline to test

```python
model_data.ml_eda(target="churned")
```

```text
Problem type: classification
Subtype: binary
Target: 'churned'
Usable labels: 4,975 of 4,975
```

The fitted relationship suggests trying logistic regression first. For a
random train and validation split, use stratification to preserve the share
of both groups. Evaluate your baseline on held-out data.

[Next tutorial · Share an HTML report](share-an-html-report.md){ .ndl-next }

</div>
