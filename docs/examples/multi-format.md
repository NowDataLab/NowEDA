# Example: Working with Multiple Formats

NowEDA selects a reader from the file extension. Some formats need an optional dependency. See the [format reference](../user-guide/reading-data.md#complete-format-reference).

---

## Loading Different Formats

For ordinary data exchange, choose CSV or Parquet.

Install `noweda[excel]` if you want to try the OpenDocument example.

```python
from noweda import read_eda
csv_df   = read_eda("sales.csv")
gzip_df  = read_eda("sales.csv.gz")
tsv_df   = read_eda("events.tsv")

# Spreadsheets
xlsx_df  = read_eda("report.xlsx", sheet_name="Summary")
ods_df   = read_eda("budget.ods")

# Structured data
json_df  = read_eda("api_response.json")
xml_df   = read_eda("records.xml")
html_df  = read_eda("web_table.html")

# Columnar formats are included with pip install noweda
parquet_df = read_eda("transactions.parquet")
feather_df = read_eda("cache.feather")
orc_df = read_eda("events.orc")

# Statistical software
stata_df  = read_eda("survey.dta")
sas_df    = read_eda("results.sas7bdat")

# Only load a pickle from a trusted source. Loading it can execute code.
pickle_df = read_eda("model_data.pkl")
```

---

## Scanning Multiple Files at Once

```python
import os
from noweda import read_eda

def scan_directory(folder):
    """Run NowEDA on the selected formats in a folder."""
    supported = {
        ".csv", ".tsv", ".xlsx", ".json",
        ".xml", ".html", ".parquet", ".dta"
    }

    results = {}

    for fname in os.listdir(folder):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in supported:
            continue

        path = os.path.join(folder, fname)
        try:
            df = read_eda(path)
            results[fname] = {
                "rows":         len(df),
                "columns":      len(df.columns),
                "scores":       df.score_eda(),
                "top_insights": df.insights_eda()[:3],
            }
        except Exception as e:
            results[fname] = {"error": str(e)}

    return results


findings = scan_directory("data/")

for filename, info in findings.items():
    if "error" in info:
        print(f"  {filename}: ERROR — {info['error']}")
    else:
        s = info["scores"]
        print(f"  {filename} ({info['rows']} rows): "
              f"quality={s['data_quality']}, risk={s['risk']}")
```

---

## Comparing Two Versions of the Same Dataset

A common use case: compare a new data export against last month's version.

```python
from noweda import read_eda

old = read_eda("customers_march.csv")
new = read_eda("customers_april.csv")

old_scores = old.score_eda()
new_scores = new.score_eda()

print("Score comparison:")
for metric in ["data_quality", "risk", "model_readiness"]:
    delta = new_scores[metric] - old_scores[metric]
    direction = "↑" if delta > 0 else ("↓" if delta < 0 else "→")
    print(f"  {metric:20s}: {old_scores[metric]} → {new_scores[metric]}  {direction} {abs(delta)}")
```

```
Score comparison:
  data_quality        : 77 → 85  ↑ 8
  risk                : 25 → 10  ↓ 15
  model_readiness     : 53 → 71  ↑ 18
```

---

## Converting Formats

Load one format, transform, export another:

```python
from noweda import read_eda
df = read_eda("large_report.xlsx")

print(df.score_eda())

# Example team policy for when to review an export
if df.score_eda()["data_quality"] >= 70:
    df.to_parquet("large_report.parquet", index=False)
    print("Saved as Parquet.")
else:
    print("Data quality too low — clean before converting.")
```

---

## Format-Specific Tips

### Excel: multiple sheets

```python
from noweda import read_eda

import pandas as pd

# Read all sheets and scan each one
xl = pd.ExcelFile("workbook.xlsx")

for sheet in xl.sheet_names:
    df = read_eda("workbook.xlsx", sheet_name=sheet)
    score = df.score_eda()
    print(f"Sheet '{sheet}': quality={score['data_quality']}, rows={len(df)}")
```

### Select columns in Parquet and ORC files

Use `columns=` when the selected data fits in memory. For Parquet files
that need to stay on disk, see the [large-mode example](../user-guide/reading-data.md#parquet-feather-orc).

```python
from noweda import read_eda

df = read_eda("big_data.parquet", columns=["user_id", "amount", "date"])
df.score_eda()

events = read_eda("events.orc", columns=["user_id", "date"])
events.stats_eda()
```

### JSON: nested data

```python
# Normalize nested JSON before passing to NowEDA
import pandas as pd
import json

with open("nested.json") as f:
    data = json.load(f)

df = pd.json_normalize(data["records"])   # flatten nested structure
df.insights_eda()
```

### HTML: multiple tables on a page

```python
import pandas as pd
import noweda

# pd.read_html returns ALL tables on the page
tables = pd.read_html("webpage.html")
print(f"Found {len(tables)} tables")

# Scan each one
for i, table in enumerate(tables):
    score = table.score_eda()
    print(f"Table {i}: {len(table)} rows, quality={score['data_quality']}")
```
