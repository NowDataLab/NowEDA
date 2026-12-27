# HTML Reports

Import NowEDA before running the examples.

```python
import noweda
```

NowEDA exports a self-contained HTML report you can open offline. The report
puts findings first, followed by compact tables, and follows your device’s
light or dark appearance.
[Preview a report with a satisfaction chart and a before-and-after cleanup comparison](tutorials/assets/customers-report.html).

---

## Generating a Report

### From Python

```python
from noweda.report.html import generate_html_report

report = df.report_eda()
generate_html_report(report, "report.html")
```

### From the CLI

```bash
noweda data.csv --html report.html
```

---

Large-mode HTML reports show how many rows were analyzed and the full file dimensions. Empty columns in a zero-row table show “No observations” for missingness.

## Report Sections

### Findings to review

The report opens with the number of analyzed rows and columns, then shows the
same priority findings as `stats_eda()`. Under **Detailed checks**, select a
heading to open its table or score explanation.

### Scores

Expand **Score details** to see these summaries and the contribution of each check.

| Score | What it shows |
|---|---|
| **Data quality** | The quality checks summarized on a 100-point scale. |
| **Risk score** | Points for signals such as possible personal information and encodings. |
| **Model readiness** | The preparation checks summarized on a 100-point scale. |

Evaluate model performance on held-out data for your chosen target.

---

### Insights

Expand **All insights** to see the full list of insights by category.

---

### Column Schema Table

A table listing every column with:

- **Column name**
- **Dtype** (e.g., `int64`, `object`, `float64`)
- **Role** showing how NowEDA interpreted the column
- **Unique values** count
- **Uniqueness ratio** (unique / total rows)

---

### Missing Values

A table showing the missing rate for each column, with an inline colour-coded bar chart:

- Red bar — >30% missing
- Amber bar — up to 30% missing
- Empty bar — 0% missing

### Numeric Distributions

Each numeric column shows its observed count, quartiles, median, and range.
The shaded part of the chart spans the middle half of the observations.
Columns flagged as possible personal information, encoded data, or identifiers
are excluded from these value summaries.

---

### Duplicates & Constants

A two-row summary table:

- Duplicate rows count and percentage
- List of constant (zero-variance) columns, or "None"

---

### Outliers

A table of numeric columns that have at least one outlier, sorted by outlier count descending.

---

### Possible personal information

If pattern checks find possible personal information, expand this section to
see the flagged columns and match counts.

---

### Encoding Detection

Expand this section to see the columns with encoding signals and their sample
match counts.

---

## Customising the Report

The HTML generator lives in [noweda/report/html.py](https://github.com/NowDataLab/NowEDA/blob/main/noweda/report/html.py). All styling is inline CSS — no external assets, making the file fully self-contained and portable.

Wrap `generate_html_report()` to append your own content to the exported file.

### Example: add a custom section

```python
from html import escape
from pathlib import Path
from noweda.report.html import generate_html_report

def my_generate_html_report(report, output_path, custom_notes=""):
    generate_html_report(report, output_path)
    path = Path(output_path)
    before, closing_tag, after = path.read_text(encoding="utf-8").rpartition("</main>")

    custom_section = f"""
    <section>
        <h2>Custom Notes</h2>
        <p>{escape(custom_notes)}</p>
    </section>
    """
    path.write_text(before + custom_section + closing_tag + after, encoding="utf-8")
```

---

## Sharing Reports

HTML reports are **fully self-contained** — all CSS is inline, no JavaScript, no external fonts. To share:

1. Send the `.html` file directly (email, Slack, etc.)
2. Upload to any static file host (S3, Google Drive, Dropbox)
3. Serve from any web server

The file will render identically in any modern browser without any dependencies.
