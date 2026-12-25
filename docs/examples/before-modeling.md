---
title: Check a pandas Dataset Before Training a Model
description: Check duplicate records, choose features, and explore a classification target in pandas with NowEDA.
---

# Check a pandas dataset before training a model

Suppose you want to predict whether a customer will leave. The
[beginner playground](https://github.com/codewithdaniel1/NowEDA/blob/main/playground.ipynb)
walks through this question on a synthetic customer export. Download
[`customers.csv`](https://raw.githubusercontent.com/codewithdaniel1/NowEDA/main/examples/customers.csv)
and save it beside your notebook or script. The sample contains 5,000 rows.

```bash
pip install noweda
```

```python
import pandas as pd
import noweda

customers = pd.read_csv("customers.csv")
customers.stats_eda()
```

**Findings to review** shows 25 repeated rows in this preview. Repeated
records can put the same information in both training and validation data.
This synthetic export contains exact copies. On your own data, check what a
row represents before removing duplicates. A customer can legitimately have
several different orders or events.

```python
cleaned = customers.drop_duplicates()
model_data = cleaned[["transaction_count", "satisfaction_score", "churned"]]
model_data.ml_eda(target="churned")
```

The cleaned sample has 4,975 labeled records. NowEDA identifies a binary
classification task and flags the imbalance between 3,769 customers who stayed
and 1,206 who left.

`churned` is the outcome you want to predict. Transaction count and satisfaction
are candidate features if you know them at prediction time. The record ID
helped with review and can stay out of the model inputs. Read the recommendations
as a shortlist, then validate your candidate models on data held out from training.

## Explore how the features relate to the outcome

Use the same NowEDA install to draw the chart.

```python
model_data.viz_eda(target="churned", max_plots=5)
```

Look at the colors where the outcome groups overlap. Crosses in the boundary
charts mark mistakes on the held-out rows shown there. If the straight and
curved boundaries miss similar cases, a simple model is a reasonable starting
point to validate on your full feature set.

[Read the visual diagnostics guide](../visual-diagnostics.md) ·
[Understand the model guidance](../ml-guidance.md) ·
[Try the advanced playground](https://github.com/codewithdaniel1/NowEDA/blob/main/playground_advanced.ipynb)
