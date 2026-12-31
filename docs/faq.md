# FAQ

---

## General

**Q: Does NowEDA modify my DataFrame?**

NowEDA reads the data and caches analysis results on the DataFrame object.
The values and columns stay as supplied.

---

**Q: Does NowEDA work with DataFrames I didn't load with `read_eda()`?** (e.g., `pd.read_sql`, `pd.read_csv`)

Yes. After `import noweda`, the direct methods work on any pandas DataFrame.

```python
import noweda
import pandas as pd

df = pd.read_sql("SELECT * FROM orders", conn)
df.insights_eda()   # works
```

---

**Q: How do I use NowEDA with a DataFrame from a database?**

```python
import noweda
import pandas as pd
import sqlite3

conn = sqlite3.connect("mydb.sqlite")
df = pd.read_sql("SELECT * FROM transactions LIMIT 10000", conn)
df.score_eda()
```

---

**Q: Why can't I call `df.stats_eda()`?**

Import NowEDA in the same Python session as your DataFrame. In Jupyter,
make sure the import cell has run in the current kernel. For the direct
methods in this checkout, follow the [installation guide](installation.md).

```python
import noweda
```

If the import warns that another package already registered `stats_eda`,
see [compatibility with earlier releases](changelog.md#compatibility-with-earlier-releases)
for the fallback.

---

**Q: I updated a column and re-ran `df.insights_eda()` — it returned the same old results. Why?**

Changes to DataFrame values or schema invalidate the cached report. If you
saved an earlier result in a variable, call the method again to get fresh
results. You can also explicitly force a new analysis.

```python
df["col"] = df["col"].fillna(0)
df.score_eda()       # reflects the modified values
report = df.refresh_eda()
```

---

## ML Guidance

**Q: How does NowEDA know which column is the target?**

It does not choose one silently. The target represents what you want to predict,
so supervised guidance requires you to name it:

```python
df.ml_eda(target="fraud_flag", problem_type="classification")
```

If you omit `problem_type` but provide `target`, NowEDA infers classification or
regression from the target dtype and number of distinct values. The result explains
the inference so you can override it.

---

**Q: What happens if I call `df.ml_eda()` with no arguments?**

It assesses the dataset first. The output shows possible target candidates for
review, supervised and unsupervised readiness, likely identifiers, and ranked
unsupervised directions. It does not silently choose a target or mix supervised
algorithms into an unsupervised ranking.

---

**Q: Are the recommended algorithms expected to be the best performers?**

Treat `Estimated fit: 7.2/10` as a guide for which candidate to test first.
The estimate reflects observed data patterns and preparation needs. If the
supervised evidence is limited, NowEDA suggests a baseline without a fit
score. Use the suggested validation approach and metric to compare how the
models perform on held-out data.

---

**Q: Can `viz_eda()` tell me whether to use a linear or nonlinear model?**

It provides evidence for choosing models to compare, not a final selection.
Pass the target explicitly:

```python
visuals = df.viz_eda(target="fraud_flag", max_plots=15)
print(visuals["model_signals"])
```

Approximately linear relationships can support a linear baseline. Curves,
thresholds, or limited univariate separation can justify testing nonlinear
models or interactions. Use leakage-safe validation to decide which candidate
actually performs best. See [Visual ML Diagnostics](visual-diagnostics.md).

---

**Q: Does NowEDA support forecasting?**

Not yet. Forecasting needs a time column, forecast horizon, optional series ID, and
time-aware validation. NowEDA raises a clear error instead of treating forecasting
as ordinary regression.

---

## Formats

**Q: My file has a `.txt` extension but it's tab-separated. How do I load it?**

```python
from noweda import read_eda

df = read_eda("data.txt", sep="\t")
```

`.txt` is treated as CSV by default. Pass `sep=` to override.

---

**Q: How does NowEDA handle very large files?**

Use explicit large mode for CSV, gzip-compressed CSV, TSV, TAB, TXT, and
Parquet files that stay on disk.

```python
from noweda import read_eda

data = read_eda("large.csv", mode="large")
data.stats_eda()
visuals = data.viz_eda(target="outcome", sample=25_000)
print(visuals["scope"])
```

All large-mode methods use the same default sample limit of 10,000 rows.
Set `chunksize` when opening the file to share a different limit across
methods, or pass `sample` to adjust an individual call.
Use `read_chunked_eda(..., concat=False)` when you need manual streaming over
delimited text or line-delimited JSON.

---

**Q: I have a multi-sheet Excel file. How do I load a specific sheet?**

```python
from noweda import read_eda

df = read_eda("report.xlsx", sheet_name="Q3 Sales")
```

All `**kwargs` are passed to `pd.read_excel()`.

---

**Q: Can NowEDA read files from a URL?**

Download the file first. `read_eda()` takes a local file path.

```python
from noweda import read_eda

import urllib.request
urllib.request.urlretrieve("https://example.com/data.csv", "data.csv")
df = read_eda("data.csv")
```

---

**Q: I get `ImportError` while reading Parquet. How do I fix it?**

```bash
pip install --upgrade noweda
```

---

## Plugins & Analysis

**Q: How do I run only specific plugins?**

```python
from noweda.core.engine import AutoEDAEngine
from noweda.plugins.missing import MissingDataPlugin
from noweda.plugins.pii import PIIDetectorPlugin

engine = AutoEDAEngine([MissingDataPlugin(), PIIDetectorPlugin()])
report = engine.run_df(df)
```

---

**Q: My DataFrame has no numeric columns and `correlation` returns `{}`. Is that a bug?**

No. The Correlation plugin only runs on numeric columns. With no numeric data, there's nothing to correlate.

---

**Q: The Schema plugin marked my `age` column as `id_candidate`. Why?**

`id_candidate` for an integer column requires more than five distinct values
and an observed value unique to every row. An age column can meet that rule
in a small sample. Use the column's meaning to decide whether to keep it.

---

**Q: The PII plugin didn't flag my phone numbers. Why?**

The built-in plugin checks ten-digit US-style phone numbers in text columns, with an optional `+1`. It also checks numeric columns with names such as `home_phone`. Other countries, short local numbers and numeric fields with unrelated names may be missed. Card-shaped spans are excluded to avoid false phone matches. See [PII detection](plugins/pii.md) for supported formats.

---

## Scoring

**Q: My `model_readiness` score is very low even though my data looks clean. Why?**

Common causes:
- Heavily skewed columns (`|skewness| > 2`) — each one reduces readiness by 5
- Many `text`-role columns (free text needs NLP preprocessing) — each reduces by 3
- Missing values — even small amounts reduce readiness

Check `df.summary_eda()["stats"]` for skewness values and `df.summary_eda()["schema"]` for column roles.

---

**Q: How do I interpret a risk score of 25?**

| Risk | Level |
|---|---|
| 0 | No risk signals |
| 1–20 | Low |
| 21–50 | Moderate |
| >50 | High |

A risk of 25 means one PII column (e.g., emails, +15) and one encoded column (+10) were detected. Check `df.summary_eda()["pii"]` and `["encoding"]` to see exactly what was found.

---

## Reports

**Q: Can I share the HTML report with non-technical stakeholders?**

Yes. The HTML report is fully self-contained — no JavaScript, no external CSS, no server needed. Email the `.html` file directly.

---

**Q: Can I customise the HTML report colours or layout?**

Yes. The HTML generator is in `noweda/report/html.py`. All CSS is inline. Modify the CSS variables at the top of the template or add/remove sections as needed.

---

## Contributing

**Q: What happens when I open my first pull request?**

The welcome bot checks when GitHub requests CI. If you open two PRs against
`main` before either is merged, each gets its own welcome, even if it's a draft.
Closing a PR without merging it keeps you eligible. Messages stop after your
first merge. The daily Repository Health check catches missed welcomes.

If you’re new to both GitHub and NowEDA, your checks may wait for a maintainer
to approve the run.

The welcome comment invites you to introduce yourself and links to the
[Code of Conduct](https://github.com/NowDataLab/NowEDA/blob/main/CODE_OF_CONDUCT.md),
[Contributing guide](https://github.com/NowDataLab/NowEDA/blob/main/CONTRIBUTING.md),
and [Quick Start](quickstart.md).

**Q: What should I include in my pull request?**

Choose a change type and explain the problem, what changed, and the user impact.
Include the evidence for your type, the checks you ran and their results, and
complete the documentation, changelog, and AI assistance sections. Link any
related issues or PRs, or write `No existing issue`. See the
[example PR description](https://github.com/NowDataLab/NowEDA/blob/main/CONTRIBUTING.md#example-pr-description).

If **PR requirements** flags a missing detail, edit and save the PR
description to rerun the checklist without restarting the code tests.

**Q: How do I contribute a new plugin?**

1. Create your plugin file in `noweda/plugins/`
2. Inherit from `BasePlugin`, set a unique `name`, implement `run(df)`
3. Add it to `tests/`
4. Open a pull request at [github.com/NowDataLab/NowEDA](https://github.com/NowDataLab/NowEDA)
