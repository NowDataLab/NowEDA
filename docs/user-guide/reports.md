# Understanding Reports

Import NowEDA before running the examples.

```python
import noweda
```

A NowEDA report is a structured dictionary with the plugin results, scores,
insights, and the dimensions of the table analyzed.
See the [API reference](../api-reference.md#report-exports) for export signatures.

---

## Report Structure

```python
report = df.report_eda()
```

```
report
├── dimensions        ← rows and columns analyzed
├── results           ← raw plugin outputs
│   ├── schema        ← column roles
│   ├── stats         ← descriptive statistics
│   ├── missing       ← per-column missing rates
│   ├── duplicates    ← row duplicates & constant columns
│   ├── correlation   ← Pearson correlation matrix
│   ├── outliers      ← IQR-based outlier counts
│   ├── pii           ← PII findings
│   └── encoding      ← encoding signals
├── scores            ← data_quality, risk, model_readiness
├── insights          ← human-readable text list
├── score_breakdown   ← scoring rules and contributions
└── encoding_details  ← sample size and match evidence
```

In large mode, `dimensions` describes the analyzed sample and `large_mode`
also records the source file dimensions and the scope of the findings.

NowEDA reuses analysis internally when the data is unchanged. The report,
summary, scores, and insights returned to you are safe to edit. For example,
you can remove sections from a report before exporting it and still get the
complete report the next time you call `report_eda()`.

---

## results

### `results["schema"]`

Column role inference. Each column gets a `role`, a heuristic `confidence`
value, and uniqueness metrics.

```python
{
    "id": {
        "dtype": "int64",
        "role": "id_candidate",      # likely a primary key
        "confidence": 0.95,
        "unique": 25,
        "uniqueness_ratio": 1.0
    },
    "department": {
        "dtype": "object",
        "role": "categorical",       # low-cardinality string
        "confidence": 0.90,
        "unique": 1,
        "uniqueness_ratio": 0.04
    },
    "salary": {
        "dtype": "float64",
        "role": "numeric",
        "confidence": 0.98,
        "unique": 23,
        "uniqueness_ratio": 0.92
    },
    "join_date": {
        "dtype": "object",
        "role": "datetime",          # detected via parsing
        "confidence": 0.85,
        "unique": 24,
        "uniqueness_ratio": 0.96
    }
}
```

**Possible roles:**

| Role | Meaning |
|---|---|
| `id_candidate` | Near-perfect uniqueness — likely a key/identifier |
| `numeric` | Continuous numeric column |
| `categorical` | Low-cardinality string column |
| `categorical_numeric` | Numeric column with very few distinct values |
| `datetime` | Detected as date/time (by dtype or string parsing) |
| `text` | High-cardinality string column (free text) |
| `unknown` | Could not be classified |

---

### `results["stats"]`

Descriptive statistics per column. Numeric summaries include skewness and
kurtosis. The engine retains counts for columns with PII signals and omits
statistics that could reveal their values.

```python
{
    "salary": {
        "dtype": "float64",
        "count": 23,           # non-null count
        "missing": 2,          # null count
        "unique": 23,          # distinct values
        "mean": 97826.09,
        "median": 92000.0,
        "std": 40521.32,
        "min": 32000.0,
        "max": 200000.0,
        "q25": 62000.0,
        "q75": 130000.0,
        "skewness": 0.52,      # positive = right-skewed
        "kurtosis": 0.14
    },
    "department": {
        "dtype": "object",
        "count": 25,
        "missing": 0,
        "unique": 1,
        "top_value": "Marketing",  # most frequent value
        "top_freq": 25             # how many times it appears
    }
}
```

---

### `results["missing"]`

Per-column missing rate as a float between `0.0` and `1.0`.

```python
{
    "id":             0.0,     # no missing values
    "name":           0.04,    # 4% missing
    "email":          0.32,    # 32% missing — flagged as high
    "salary":         0.08,
    "encoded_field":  0.72     # 72% missing — critical
}
```

---

### `results["duplicates"]`

```python
{
    "duplicate_rows":      2,      # exact duplicate row count
    "duplicate_rows_pct":  0.08,   # as a fraction of total rows
    "constant_columns":    ["flag"] # columns with only one unique value
}
```

---

### `results["correlation"]`

Pearson correlation matrix for numeric columns only. Stored as a nested dict.

```python
{
    "age": {
        "age":    1.0,
        "salary": 0.99,     # very strong — flagged in insights
        "score":  0.63
    },
    "salary": {
        "age":    0.99,
        "salary": 1.0,
        "score":  0.71      # strong
    },
    "score": {
        "age": 0.63,
        "salary": 0.71,
        "score": 1.0
    }
}
```

Values range from `-1.0` (perfect negative) to `1.0` (perfect positive). `0.0` means no linear relationship.

---

### `results["outliers"]`

IQR-based outlier count per numeric column.

```python
{
    "age":    0,
    "salary": 3,    # 3 values fall outside 1.5 × IQR
    "score":  1
}
```

The IQR method flags a value as an outlier if it is below `Q1 - 1.5 × IQR` or above `Q3 + 1.5 × IQR`.

---

### `results["pii"]`

PII findings per column.

```python
{
    "email": {
        "email": 17    # number of email pattern matches
    }
}
```

Only columns with at least one match appear here. Empty dict = no PII detected.

---

### `results["encoding"]`

Columns where encoded data was detected.

```python
{
    "encoded_field": "possible_base64"
}
```

---

## scores

```python
{
    "data_quality":    77,    # 0–100
    "risk":            25,    # 0+
    "model_readiness": 53     # 0–100
}
```

→ See [Scoring System](../scoring.md) for detailed penalty and scoring logic.

---

## insights

A flat list of human-readable strings, ordered by category:

```python
[
    # Schema
    "Likely identifier column(s) detected: id. Consider excluding from modelling.",
    "Datetime column(s) detected: join_date. Temporal features may be valuable.",

    # Missing
    "Column 'encoded_field' is 72% missing — consider dropping it.",
    "Column 'email' has high missing rate (32%) — imputation recommended.",
    "Minor missing values in: 'name', 'salary', 'join_date', 'score'.",

    # Correlation
    "Very strong correlation (0.99) between 'age' and 'salary'. One may be redundant.",
    "Strong correlation (0.71) between 'salary' and 'score'.",

    # PII
    "PII detected in column 'email': 17 email address(es) found. Mask before sharing.",

    # Encoding
    "Column 'encoded_field' may contain encoded data (possible_base64). Inspect for hidden payloads or obfuscation.",

    # Overall
    "Data quality score is acceptable (77). Minor issues present.",
    "Moderate risk level (25). Review PII and encoded columns before sharing."
]
```

---

## Exporting Reports

Built-in reports keep counts and hide example values for columns flagged by the personal data detector. Large-mode reports include the number of analyzed rows and the full file dimensions.

### To JSON

```python
from noweda.report.json import generate_json_report

report = df.report_eda()
generate_json_report(report, "report.json")
```

Exports use strict JSON: undefined statistics and nonfinite numbers become `null`.
Column labels become strings; labels that collide after conversion raise before
the destination is opened. In-memory reports retain their original values.
Unsupported custom plugin values also raise before writing.

### To HTML

```python
from noweda.report.html import generate_html_report

report = df.report_eda()
generate_html_report(report, "report.html")
```

### Via CLI

```bash
noweda data.csv --json report.json --html report.html
```

→ See [HTML Reports](../html-reports.md) for what the HTML report contains.
