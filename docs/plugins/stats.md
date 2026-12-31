# Descriptive Stats Plugin

Import NowEDA before running the examples.

```python
import noweda
```

**Class:** `StatsPlugin`  
**Result key:** `stats`  
**Import:** `from noweda.plugins.stats import StatsPlugin`

---

## What It Does

The Stats plugin computes descriptive statistics for every column. Numeric columns get full distribution metrics including skewness. Categorical/string columns get frequency information.

---

## Output Format

### Numeric columns

For integer columns, the report and JSON export preserve the exact minimum
and maximum. Quartiles use floating-point estimates. The HTML report omits
the range plot when rounding makes those positions unreliable.

```python
{
    "salary": {
        "dtype":   "float64",
        "count":   23,         # number of non-null values
        "missing": 2,          # number of nulls
        "unique":  23,         # distinct value count
        "mean":    97826.09,
        "median":  92000.0,
        "std":     40521.32,   # standard deviation
        "min":     32000.0,
        "max":     200000.0,
        "q25":     62000.0,    # 25th percentile
        "q75":     130000.0,   # 75th percentile
        "skewness":0.52        # Fisher skewness
    }
}
```

### String / categorical columns

```python
{
    "department": {
        "dtype":     "object",
        "count":     25,
        "missing":   0,
        "unique":    4,
        "top_value": "Marketing",   # most frequent value
        "top_freq":  8              # count of most frequent value
    }
}
```

---

## Understanding Skewness

Skewness measures how asymmetric a distribution is.

| Skewness value | Meaning |
|---|---|
| Close to `0` | Roughly symmetric (normal-like) |
| `> 1` | Moderately right-skewed (long tail on the right) |
| `> 2` | Heavily right-skewed |
| `< -1` | Moderately left-skewed (long tail on the left) |
| `< -2` | Heavily left-skewed |

**Right-skewed example (salary data):**
```
Most employees earn $50k–$90k
A few executives earn $500k+
→ Skewness ≈ 2.3 (right-skewed)
→ Insight: "Column 'salary' is heavily right-skewed — log transform may help"
```

### Skewness for 0/1 indicators

A rare `1` can give a yes/no flag a high skewness. NowEDA reports the statistic
and skips the skew insight and model-readiness penalty for a column whose two
observed values are `0` and `1`. Check the balance of the two values for these
flags. A two-valued measurement with other values still follows the usual
[scoring rule](../scoring.md#model_readiness-how-its-calculated).

```python
import pandas as pd
import noweda

for name, values in {"flag": [0] * 19 + [1], "amount": [2] * 19 + [9]}.items():
    report = pd.DataFrame({name: values}).report_eda()
    skew = report["results"]["stats"][name]["skewness"]
    rule = next(row for row in report["score_breakdown"] if row["rule"] == "stats")
    penalty = rule["contributions"]["model_readiness"]
    print(f"{name}: skewness={skew:.2f}, readiness change from skew={penalty}")

# flag: skewness=4.47, readiness change from skew=0
# amount: skewness=4.47, readiness change from skew=-5
```

Only `amount` gets the heavily right-skewed insight.

---

## How to Use the Results

```python
summary = df.summary_eda()
stats = summary["stats"]

# Print mean and std for all numeric columns
for col, s in stats.items():
    if "mean" in s:
        print(f"{col}: mean={s['mean']:.2f}, std={s['std']:.2f}")

# List raw statistics above the absolute skewness threshold
skewed = [(col, s["skewness"]) for col, s in stats.items()
          if "skewness" in s and abs(s["skewness"]) > 2]
print("Absolute skewness above 2:", skewed)

# Check top values for categorical columns
for col, s in stats.items():
    if "top_value" in s:
        print(f"{col}: most common = '{s['top_value']}' ({s['top_freq']} times)")
```

---

## Using This Plugin Standalone

```python
import pandas as pd
import numpy as np
from noweda.plugins.stats import StatsPlugin

df = pd.DataFrame({
    "amount":   np.random.exponential(scale=100, size=500),
    "category": np.random.choice(["A", "B", "C"], size=500),
})

plugin = StatsPlugin()
result = plugin.run(df)

print(result["amount"]["skewness"])   # ~2.0+ (exponential is right-skewed)
print(result["category"]["top_value"])
```

---

## Relationship to Other Plugins

- **StatsPlugin → InsightGenerator**: Non-indicator columns with `abs(skewness) > 2` trigger a "heavily skewed" insight.
- **StatsPlugin → Scorer**: Each of those columns reduces `model_readiness` by 5 points.
