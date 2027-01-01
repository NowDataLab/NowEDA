# Writing Custom Plugins

NowEDA is built on a plugin system. Any analysis logic you want — custom business rules, domain-specific checks, regulatory compliance detection — can be added as a plugin in minutes.

---

## The BasePlugin Contract

Every plugin must inherit from `BasePlugin` and implement `run()`:

```python
from noweda.plugins.base import BasePlugin

class MyPlugin(BasePlugin):
    name = "my_check"          # key in results["my_check"]

    def run(self, df):
        # df: pandas DataFrame
        # return: any JSON-serialisable dict
        return {}
```

**Rules:**
- `name` must be a unique string — it becomes the key in `report["results"]`
- `run()` must accept a pandas DataFrame and return a dict
- The returned dict must be JSON-serialisable (no numpy types, no DataFrames)

---

## Example 1 — Row Count Plugin

The simplest possible plugin:

```python
from noweda.plugins.base import BasePlugin

class RowCountPlugin(BasePlugin):
    name = "row_count"

    def run(self, df):
        return {
            "rows":    len(df),
            "columns": len(df.columns),
        }
```

---

## Example 2 — Negative Value Detector

Flag real-valued numeric columns that contain negative values (e.g., quantities or prices that should never be negative):

```python
from noweda.plugins.base import BasePlugin

class NegativeValuePlugin(BasePlugin):
    name = "negatives"

    def run(self, df):
        result = {}
        for col in df.select_dtypes(include="number", exclude=["timedelta", "complex"]).columns:
            neg_count = int((df[col] < 0).sum())
            if neg_count > 0:
                result[col] = {"negative_count": neg_count}
        return result
```

This example checks ordinary integer and floating-point measurements, ignoring
durations and complex numbers where comparison with zero has a different meaning.
Missing numeric values do not count as negative.

---

## Example 3 — Future Date Detector

Flag datetime columns that contain dates in the future (useful for transaction data where future dates indicate bad data entry):

```python
import pandas as pd
from noweda.plugins.base import BasePlugin

class FutureDatePlugin(BasePlugin):
    name = "future_dates"

    def run(self, df):
        result = {}
        now_utc = pd.Timestamp.now(tz="UTC")

        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col].dtype):
                tz = df[col].dt.tz
                cutoff = (
                    now_utc.tz_convert(tz)
                    if tz is not None
                    else now_utc.tz_localize(None)
                )
                future = int((df[col] > cutoff).sum())
                if future > 0:
                    result[col] = {"future_dates": future}

        return result
```

Timezone-aware columns are compared against the current instant converted to the
column's timezone. Timezone-naive columns are assumed to represent UTC and are
compared against `now_utc.tz_localize(None)`. The plugin ignores missing
timestamps (`NaT` or `<NA>`) when counting future dates.

---

## Example 4 — Column Name Validator

Check that column names follow a naming convention (snake_case):

```python
import re
from noweda.plugins.base import BasePlugin

class ColumnNamingPlugin(BasePlugin):
    name = "naming"

    SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")

    def run(self, df):
        violations = [
            col for col in df.columns
            if not self.SNAKE_CASE.match(col)
        ]
        return {
            "non_snake_case_columns": violations,
            "compliant": len(violations) == 0,
        }
```

---

## Using Your Plugin

### Option A — Replace the default stack

```python
from noweda.core.engine import AutoEDAEngine
from noweda.plugins import default_plugins
from my_plugins import NegativeValuePlugin, FutureDatePlugin

engine = AutoEDAEngine(
    default_plugins() + [NegativeValuePlugin(), FutureDatePlugin()]
)

report = engine.run_df(df)
print(report["results"]["negatives"])
print(report["results"]["future_dates"])
```

### Option B — Run only your plugins

```python
from noweda.core.engine import AutoEDAEngine
from my_plugins import NegativeValuePlugin

engine = AutoEDAEngine([NegativeValuePlugin()])
report = engine.run_df(df)
```

### Custom plugins and the built-in methods

The DataFrame methods use the built-in plugin set. For a custom set, use
`AutoEDAEngine([...]).run_df(df)` as shown above. This avoids changing global
plugin state and gives you an explicit report for the selected plugins.

---

## Integrating with Scoring and Insights

Custom plugins can influence scores and insights by adding logic to the Scorer and InsightGenerator — or you can simply read from `results` yourself after the engine runs.

### Option A — Read results directly (simplest)

```python
report = engine.run_df(df)
negatives = report["results"]["negatives"]

if negatives:
    print("WARNING: Negative values found:")
    for col, info in negatives.items():
        print(f"  {col}: {info['negative_count']} negative values")
```

### Option B — Subclass InsightGenerator

```python
from noweda.insights.generator import InsightGenerator

class ExtendedInsightGenerator(InsightGenerator):
    def generate(self, results, scores, df=None):
        insights = super().generate(results, scores, df=df)

        # Add insight for negative values
        negatives = results.get("negatives", {})
        for col, info in negatives.items():
            insights.append(
                f"Column '{col}' has {info['negative_count']} negative "
                f"value(s) — check if this is expected."
            )

        return insights
```

Then wire it into the engine:

```python
from noweda.core.engine import AutoEDAEngine

class CustomEngine(AutoEDAEngine):
    def run_df(self, df):
        report = super().run_df(df)
        if not df.empty:
            report["insights"] = ExtendedInsightGenerator().generate(
                report["results"], report["scores"], df=df
            )
        return report
```

Pass the original DataFrame through both calls so the standard generator can
check the number of finite, paired observations before reporting a correlation.
A strong coefficient based on fewer than ten pairs is not highlighted.

---

## Plugin Checklist

Before shipping your plugin, verify:

- [ ] `name` is unique and descriptive
- [ ] `run()` handles empty DataFrames (`len(df) == 0`)
- [ ] `run()` handles DataFrames with no columns of the expected type
- [ ] Return value contains only Python built-in types (`int`, `float`, `str`, `list`, `dict`, `bool`, `None`)
- [ ] No mutations to the input DataFrame (`df` should be read-only)
- [ ] Any exceptions are handled or allowed to propagate clearly

```python
class RobustPlugin(BasePlugin):
    name = "robust_example"

    def run(self, df):
        if df.empty:
            return {}

        numeric_cols = df.select_dtypes(include="number").columns
        if len(numeric_cols) == 0:
            return {}

        # safe to proceed
        return {col: float(df[col].mean()) for col in numeric_cols}
```
