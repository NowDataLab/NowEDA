# Task-Aware ML Guidance

Import NowEDA before running the examples.

```python
import noweda
```

`df.ml_eda()` is NowEDA's single ML guidance method. It prints an
explainable assessment and never fits a model or reports estimated accuracy.
Set `plan=True` when code needs the same structured result.

```python
plan = df.ml_eda(target="fraud_flag", plan=True)
print(plan["recommendations"])
```

An estimated fit of `7.2/10` summarizes which candidate is worth testing based
on the data. Measure performance separately using a validation split and an
appropriate metric.

For supervised tasks, the feature evidence appears before the shortlist.
Supported straight or curved patterns favor the corresponding model families.
Weaker patterns lower the ratings. If the usable features lack convincing
shape evidence or the labels are too limited, the plan gives an unscored
baseline. Unsupervised fit estimates continue to use dataset characteristics.

The shared screen considers up to ten ranked numeric features and ten ranked
categorical features. It compares target behavior across numeric quantile
bins or category groups and checks effect size and available observations.
Suspected leakage and excluded fields do not contribute to the ranking. If
no usable features remain, NowEDA suggests a reference based on training
labels alone.

### When features matter together

`ml_eda()` checks pairs among up to eight individually weak features using
at most 5,000 labeled rows. It looks for a strong target association in their
joint groups and checks that both individual relationships are weak on the
same rows. A supported pair favors methods that can represent interactions.
Check that both features are available at prediction time, then compare the
candidates on a validation set.

```python
import pandas as pd

orders = pd.DataFrame({
    "new_customer": [False, False, True, True] * 30,
    "used_coupon": [False, True, False, True] * 30,
})
orders["outcome"] = orders["new_customer"] ^ orders["used_coupon"]
plan = orders.ml_eda(target="outcome", plan=True)
print(plan["visual_diagnostics"]["pairwise_signals"])
```

In this synthetic example, the outcome depends on the combination. Each
returned finding identifies the two features, the association strength on
a 0–1 scale, and the number of complete rows screened. The check focuses on
well-populated groups. It uses categories directly when there are up to four
values and bins higher-cardinality numeric features into quartiles.

Use `viz_eda(target=...)` to inspect the visual evidence behind model-family
signals and optional fitted visual baselines before a full modeling workflow:

```python
visuals = df.viz_eda(target="fraud_flag", max_plots=15)
print(visuals["model_signals"])
```

When a target is supplied, `ml_eda()` shares the single-feature evidence with
`viz_eda()` and adds its pairwise screen. `ml_eda()` remains model-free.
`viz_eda()` fits the disposable chart overlays. See
[Visual ML Diagnostics](visual-diagnostics.md) for chart selection, sampling,
returned fields, and interpretation limits.

## Start with the dataset

Call `ml_eda()` without arguments when you have a dataset but do not yet know the
right objective:

```python
df.ml_eda()
```

NowEDA reports usable features, likely identifiers, possible target candidates,
supervised readiness, unsupervised readiness, and ranked directions for clustering,
anomaly detection, and dimensionality reduction. Potential targets are name- and
value-based hints only. NowEDA does not select one for you.

Automatic unsupervised guidance excludes likely identifiers and possible targets.
Each remaining feature needs at least two distinct observed values. Only finite
numeric values count. If fewer than two features qualify, NowEDA reports low
readiness, explains the exclusions, and skips the rankings.

## Supported problem types

| `problem_type` | Target required? | What NowEDA provides |
|---|---:|---|
| `classification` | Yes | Binary or multiclass candidates, label checks, stratified validation and classification metrics |
| `regression` | Yes | Continuous-outcome candidates, label checks, regression validation and metrics |
| `clustering` | No | Clustering candidates, scaling and cluster-stability guidance |
| `anomaly_detection` | No | Unsupervised anomaly candidates and operational evaluation guidance |
| `dimensionality_reduction` | No | Linear and exploratory reduction candidates with stability cautions |

Classification aliases `binary` and `binary_classification` request the
binary subtype. `multiclass` and `multiclass_classification` request the
multiclass subtype. `anomaly` and `outlier_detection` map to
`anomaly_detection`. `dimensionality` and `reduction` map to
`dimensionality_reduction`. `"auto"` behaves like leaving
`problem_type` unset. Hyphens and spaces are normalized to underscores.

Forecasting is not included yet. It needs a time column, forecast horizon,
optional series identifier, and time-aware validation, so treating it as ordinary
regression would give misleading guidance.

## Supervised objectives

Name the target when you know what you want to predict:

```python
# Let NowEDA infer classification or regression from the target.
df.ml_eda(target="fraud_flag")

# State the task explicitly when it is already known.
plan = df.ml_eda(
    target="fraud_flag",
    problem_type="classification",
    features=["amount", "channel", "account_age_days"],
    plan=True,
)
```

When `problem_type` is omitted, NowEDA uses these transparent rules:

| Target signal | Inferred task |
|---|---|
| Boolean, string, or categorical values | Classification |
| Exactly two distinct numeric values | Binary classification |
| Low-cardinality integer values | Classification |
| Continuous or high-cardinality numeric values | Regression |

It reports labeled rows, label coverage, and one of these readiness states:

| Readiness | Meaning |
|---|---|
| Ready | Enough observed labels for ordinary supervised guidance |
| Partial labels | Some rows are unlabeled; supervised training uses labeled rows only |
| Limited labels | Too few labeled rows or too few observations in a class for dependable validation |
| No labels | The selected target has no observed values, so supervised training cannot begin |

For classification and regression, NowEDA uses rows with observed targets
to estimate model fit and suggest how to prepare predictors. Label coverage
still refers to all analyzed rows. A blank row can lower coverage without
creating a reason to fill in missing predictors for training.

Partial labels can make semi-supervised learning worth investigating, but NowEDA
does not claim it is appropriate without a user objective and a separate validation
strategy. When no labels are available, `ml_eda()` presents unsupervised directions
instead of issuing supervised algorithm rankings.

NowEDA rejects missing target names, constant targets, nonnumeric regression
targets, and infinite regression values. It also flags class imbalance, likely
identifier targets, near-perfect target correlations, and temporal features that may
need time-aware validation.

## Unsupervised objectives

Choose an explicit unsupervised task when you already know the analysis you want:

```python
df.ml_eda(
    problem_type="clustering",
    features=["annual_spend", "visit_count", "account_age_days"],
)

anomaly_result = df.ml_eda(
    problem_type="anomaly_detection",
    features=["transaction_amount", "transactions_per_hour"],
    plan=True,
)
```

Review likely identifiers and fields unavailable when the analysis will run.
Distance-based, margin-based, and component-based methods usually require scaling,
categorical encoding, and a missing-data strategy. Anomalies are unusual observations;
they are not automatically fraud, security incidents, or other business outcomes.

## Structured results

With `plan=True`, `ml_eda()` returns these fields after printing the guidance:

| Field | Meaning |
|---|---|
| `problem_type` / `problem_subtype` | Resolved task and supervised subtype, when selected |
| `target` / `target_summary` | Selected target and label diagnostics |
| `features` | Input features used for focused guidance, or usable automatic-assessment features |
| `inferred` / `inference_reason` | Whether NowEDA inferred the task and its reason for doing so |
| `recommendations` | Candidates with a `name`, numeric 0–10 `score`, `why`, and `caution`. A baseline offered with limited supervised evidence has `score=None`. |
| `assessment` | No-argument readiness, possible targets, excluded IDs, and analytical directions |
| `preprocessing` / `evaluation` | Preparation, validation design, and suitable metrics |
| `warnings` | Conditions requiring review before modeling |
| `supervised_unavailable` | Whether a selected target with no observed labels fell back to an assessment, with or without an explicit supervised problem type |
| `supported_problem_types` | List of supported task names |
| `scope` | Source `rows`, `sample_rows` for a sample or a large-mode file, and whether the plan is `sample_based` |
| `visual_diagnostics` | Associations, feature shapes, `pairwise_signals`, and interpretations for the supplied target |

Use a leakage-safe train/validation design, fit preprocessing only on training data,
and compare metrics that match the actual decision objective.
