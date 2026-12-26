# NowEDA DataFrame Methods

Import NowEDA to use its methods on any pandas DataFrame.

---

## Start with these methods

Most analysts only need this small workflow:

| Need | Method |
|---|---|
| Complete data assessment | `df.stats_eda()` |
| Charts | `df.viz_eda()` |
| ML guidance after choosing an outcome | `df.ml_eda(target="outcome")` |
| Investigate one field | `df.profile_column_eda("column")` |
| Compare two dataset versions | `df.compare_eda(other_df)` |
| Use results in code or exports | `df.report_eda()` |

The table methods, raw results, cache controls, and custom engines are also
available for dashboards, tests, and platform work. See the
[API reference](../api-reference.md#dataframe-methods) for all DataFrame
methods, arguments, and return values.

---

## How It Works

After `import noweda`, the methods are available on all pandas DataFrames in
the current session. The data can come from pandas or NowEDA.

```python
from noweda import read_eda
import pandas as pd

# Works on DataFrames from any source
df = pd.read_csv("data.csv")     # regular pandas load
df.insights_eda()              # NowEDA is available

df2 = read_eda("data.xlsx")      # NowEDA load
df2.insights_eda()             # also works
```

---

## Lazy Evaluation

Analysis runs the first time you call a NowEDA method. NowEDA caches the result
on the DataFrame and checks whether its values or schema changed before reusing it.

```python
from noweda import read_eda

df = read_eda("data.csv")         # no analysis runs here

df.score_eda()                  # analysis runs here (first call)
df.insights_eda()               # checks for changes, then reuses the cache
df.summary_eda()                # checks for changes, then reuses the cache
df.report_eda()                 # checks for changes, then reuses the cache
```

!!! note "Cache lifetime"
    A new DataFrame created by filtering or copying gets its own report the
    first time you call a NowEDA method.

    ```python
    df_filtered = df[df["amount"] > 1000]
    df_filtered.score_eda()   # re-runs analysis on the filtered data
    ```

---

## Methods

### `df.stats_eda()`

Start with **Findings to review**, then look at the column details for any
issue you want to investigate. The preprocessing section checks numeric
features for overlap and suggests when scaling or transformations might be
useful. It skips likely identifiers, such as `order_id`, for those checks.
The report still shows the column type and statistics for those fields.

### `df.insights_eda()`

Returns a list of human-readable, actionable insight strings derived from all plugin results and scores.

```python
insights = df.insights_eda()
# Returns: List[str]

for insight in insights:
    print(insight)
```

**Example output:**

```
Likely identifier column(s) detected: id. Consider excluding from modelling.
Datetime column(s) detected: join_date. Temporal features may be valuable.
Column 'encoded_field' is 72% missing — consider dropping it.
Column 'email' has high missing rate (32%) — imputation recommended.
Minor missing values in: 'name', 'salary', 'join_date', 'score'.
Very strong correlation (0.99) between 'age' and 'salary'.
PII detected in column 'email': 17 email address(es) found. Mask before sharing.
Column 'encoded_field' may contain encoded data (possible_base64).
Data quality score is acceptable (77). Minor issues present.
Moderate risk level (25). Review PII and encoded columns before sharing.
```

Insights cover: schema roles, missing values, duplicate rows, high skewness, outliers, correlations, PII findings, encoding signals, and overall quality/risk assessment.

→ See [Insights Engine](../insights.md) for the full rule list.

---

### `df.score_eda()`

Returns a dictionary of three scores.

```python
scores = df.score_eda()
# Returns: Dict[str, int | float]
```

| Key | Range | Description |
|---|---|---|
| `data_quality` | 0 – 100 | Penalised for missing values, duplicates, constant columns, outliers |
| `risk` | 0+ | Increased per PII column (+15) and encoded column (+10) |
| `model_readiness` | 0 – 100 | Penalised for high skew, untyped columns, high missingness |

**Example output:**

```python
{'data_quality': 77, 'risk': 25, 'model_readiness': 53}
```

→ See [Scoring System](../scoring.md) for full scoring logic.

---

### `df.summary_eda()`

Returns the raw output from every plugin as a nested dictionary. Use this when you need the numbers, not just the text.

```python
summary = df.summary_eda()
# Returns: Dict[str, Any]
```

**Keys:**

| Key | Type | Content |
|---|---|---|
| `schema` | `dict` | Column roles and uniqueness info |
| `stats` | `dict` | Descriptive statistics per column |
| `missing` | `dict` | Per-column missing rate (0.0 – 1.0) |
| `duplicates` | `dict` | Duplicate rows count, constant columns list |
| `correlation` | `dict` | Pearson correlation matrix (numeric cols only) |
| `outliers` | `dict` | IQR outlier count per numeric column |
| `pii` | `dict` | PII findings per column |
| `encoding` | `dict` | Encoding detection results per column |

**Example:**

```python
summary = df.summary_eda()

# Missing rates
print(summary["missing"])
# {'id': 0.0, 'name': 0.08, 'email': 0.32, 'salary': 0.04}

# Schema roles
print(summary["schema"])
# {'id': {'dtype': 'int64', 'role': 'id_candidate', 'unique': 25, ...},
#  'department': {'dtype': 'object', 'role': 'categorical', ...}}

# Outlier counts
print(summary["outliers"])
# {'age': 1, 'salary': 3, 'score': 0}

# Correlation (numeric columns only)
print(summary["correlation"]["salary"]["score"])
# 0.712
```

---

### `df.report_eda()`

Returns everything in one structured dictionary. This is the canonical full output of NowEDA.

```python
report = df.report_eda()
# Returns: Dict[str, Any]
```

**Structure:**

```python
{
    "dimensions": {"rows": 25, "columns": 10},
    "results": {          # raw plugin outputs (same as summary_eda())
        "schema":     {...},
        "stats":      {...},
        "missing":    {...},
        "duplicates": {...},
        "correlation":{...},
        "outliers":   {...},
        "pii":        {...},
        "encoding":   {...},
    },
    "scores": {           # quality, risk, model_readiness
        "data_quality":    77,
        "risk":            25,
        "model_readiness": 53,
    },
    "insights": [         # human-readable list
        "Likely identifier...",
        "Column 'email' has high...",
        ...
    ],
    "score_breakdown": [...],
    "encoding_details": {...}
}
```

Use `report_eda()` when passing data to the HTML generator, serializing to JSON, or integrating NowEDA into a pipeline.

---

### `df.ml_eda()`

Build guidance for a specific ML objective, or assess a dataset when no objective
is supplied. `ml_eda()` prints feature evidence before candidate methods for
supervised tasks. It displays estimated fit out of 10 when the evidence supports
a ranking. If the evidence is limited, it suggests an unscored baseline.
Set `plan=True` to return the structured result.

```python
# Assess likely targets and unsupervised directions without selecting a target.
df.ml_eda()

# The named target lets NowEDA infer classification or regression.
plan = df.ml_eda(target="churned", plan=True)

# Explicit tasks are authoritative.
df.ml_eda(target="churned", problem_type="classification")
df.ml_eda(
    problem_type="anomaly_detection",
    features=["amount", "velocity", "account_age_days"],
)
```

Supervised tasks require a target and automatically exclude it from features.
Unsupervised tasks do not accept a target. Calling `ml_eda()` without an objective
assesses possible targets and unsupervised directions without guessing the target.
See [Task-Aware ML Guidance](../ml-guidance.md) for the full contract.

---

### `df.stats_eda()`

Prints a rich, colour-coded full-analysis report to the terminal or Jupyter notebook. Combines everything in one call — no assembly required.

```python
df.stats_eda()
```

Output sections:

| Section | What you see |
|---|---|
| **Findings to review** | Up to three findings to inspect first |
| **Scores** | data_quality, model_readiness, risk — colour-coded green/yellow/red |
| **Column overview** | dtype, inferred role, unique count, missing count |
| **Numeric stats** | count, mean, std, min, 25%, median, 75%, max, skewness |
| **Categorical stats** | count, unique values, top value, top frequency |
| **Insights** | full human-readable bullet list |
| **Plugin summary** | raw results from outliers, duplicates, PII, encoding |
| **Feature review** | role-aware guidance for identifiers, PII, dates, text, and high-cardinality categories |

Pass `sample=10_000` to cap how many rows the report analyzes. By default
an in-memory DataFrame uses every loaded row.

---

### `df.viz_eda()`

Ranks and renders the most useful visual diagnostics within a panel budget.

```python
df.viz_eda()

visuals = df.viz_eda(
    target="fraud_flag",
    max_plots=15,
)
```

| Mode | Diagnostics |
|---|---|
| No target | Selected distributions, missingness, correlations, scales, outliers, associations, temporal structure, and a PCA/K-Means preview |
| Classification target | Class balance, ranked relationships, a logistic curve for binary targets, and two-feature linear/RBF-SVM boundaries |
| Regression target | Target distribution, ranked relationships, a fitted linear baseline, and validation residuals |

Likely identifiers and detected PII are excluded from feature diagnostics.
`max_plots` counts individual chart panels, including subplots. The default is
15. Use `sample=` to bound both the chart data and supporting analysis.

```python
visuals["figures"]
visuals["selected_features"]
visuals["associations"]
visuals["model_signals"]
visuals["diagnostic_models"]
visuals["scope"]
```

Model signals describe visible linear, nonlinear, overlap, imbalance, and
scaling evidence. Fitted overlays are bounded, disposable diagnostics whose
scores apply only to the displayed projection. Final estimator choice still
requires a complete leakage-safe validation design. The standard installation
includes the visualization dependencies.

See [Visual ML Diagnostics](../visual-diagnostics.md) for the complete result
schema, classification and regression behavior, sampling, and interpretation
limits.

---

### Compare two versions with `compare_eda()`

```python
df.compare_eda(df.drop_duplicates())
```

Start with the row count, then check which columns changed. The comparison
shows repeated rows, dtype changes, missing counts and rates, and changes in
numeric summaries. For small categorical columns, it shows the category
with the largest change in share among nonmissing values. It also shows PII
match count changes. These descriptive checks help decide which differences
to investigate.

## Accessing Individual Plugin Results

You can drill into any plugin's output directly via `summary_eda()`:

```python
summary = df.summary_eda()

# Schema
for col, info in summary["schema"].items():
    print(f"{col}: {info['role']}")

# Stats — skewness for numeric columns
for col, stats in summary["stats"].items():
    if "skewness" in stats:
        print(f"{col} skewness: {stats['skewness']:.2f}")

# PII
for col, findings in summary["pii"].items():
    print(f"PII in '{col}': {findings}")

# Correlations above 0.7
corr = summary["correlation"]
for col1 in corr:
    for col2, val in corr[col1].items():
        if col1 < col2 and abs(val) > 0.7:
            print(f"{col1} ↔ {col2}: {val:.3f}")
```

---

## Using NowEDA Without `read_eda()`

The same methods work on DataFrames you load elsewhere.

```python
import noweda
import pandas as pd

df = pd.read_sql("SELECT * FROM transactions", conn)
df.insights_eda()   # works

df2 = pd.read_feather("cached_data.feather")
df2.score_eda()     # works
```

---

## Running a Subset of Plugins

The standard report uses all eight plugins. You can also run a smaller set.

```python
from noweda.core.engine import AutoEDAEngine
from noweda.plugins.missing import MissingDataPlugin
from noweda.plugins.pii import PIIDetectorPlugin
from noweda.scoring.scorer import Scorer
from noweda.insights.generator import InsightGenerator

engine = AutoEDAEngine([MissingDataPlugin(), PIIDetectorPlugin()])
report = engine.run_df(df)

print(report["results"]["missing"])
print(report["results"]["pii"])
```

This is useful when you only care about specific checks (e.g. a quick PII scan before sharing data externally).

### Force a fresh report

`df.refresh_eda()` reruns analysis explicitly. In-place DataFrame changes are
also detected automatically by subsequent analysis calls.
