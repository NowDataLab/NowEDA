# CLI Reference

NowEDA ships with a command-line tool installed as `noweda`. After `pip install noweda`, you can run analysis directly from your terminal without writing any Python.

---

## Basic Usage

Only load trusted pickle and HDF5 files. Pickled objects can execute code
when loaded, including objects in fixed-format HDF5 stores.

```bash
noweda <file>
```

Reads the file, runs all plugins, and prints a rich report to the terminal — including row/column counts, dtypes, descriptive statistics, and actionable insights.

While the file is loading and the report is being built, the CLI shows a small live status indicator so it is clear what NowEDA is doing.

Running operations show elapsed time, not an estimated percentage of data read.
Successful completion shows **100%**. Interruptions show **Stopped before completion**;
reader failures show **ERR**.

---

## Commands and Options

Choose separate paths for the input, HTML and JSON files. The CLI checks for
collisions before writing, including links to the same file.

```
noweda <file> [--mode {small,large}] [--sample ROWS] [--html OUTPUT] [--json OUTPUT]

Arguments:
  file              Path to the dataset file (any supported format)

Options:
  --mode MODE       Choose small (default) or large
  --sample ROWS     Maximum rows to analyze in large mode (default: 10,000)
  --html OUTPUT     Export an HTML report to OUTPUT path
  --json OUTPUT     Export a JSON report to OUTPUT path
  -h, --help        Show this message and exit
```

---

## Examples

### Review a CSV in the terminal

Save the four orders from the [CSV report walkthrough](examples/csv-report.md)
as `orders.csv`, then run the command from the same folder.

```bash
noweda orders.csv
```

The output starts with the dataset dimensions and the priority findings.

```text
  Rows    : 4
  Columns : 3

Findings to review
------------------------------------------------------------
  • 1 repeated row (25.0% of rows). Confirm they are duplicate records before removing them.
  • 'total' is missing in 1 of 4 rows (25.0%). Check why the values are missing before filling or dropping them.
```

Scores, column types, statistics, and additional insights follow.

---

### Export an HTML report

```bash
noweda data.csv --html report.html
```

Writes `report.html`. Open it in your browser to see priority findings,
scores, schema, missing values, and any PII or encoding signals.

---

### Export a JSON report

```bash
noweda data.csv --json report.json
```

The JSON file contains plugin results, scores, insights, score contributions and
encoding sample evidence. Undefined/nonfinite numbers become `null`, ensuring
strict JSON that standard parsers can read.

---

### Export both at once

```bash
noweda data.csv --html report.html --json report.json
```

### Review a large file on disk

```bash
noweda events.csv.gz --mode large --sample 5000 --html report.html
```

Large mode supports CSV, gzip-compressed CSV, TSV, TAB, TXT, and Parquet.
The terminal and exported reports use the same reproducible sample and show
the exact source dimensions alongside the number of rows analyzed.

---

### Use with any supported format

```bash
noweda transactions.xlsx
noweda events.parquet
noweda customers.json
noweda records.dta
```

---

## Redirecting Output

You can redirect or filter the CLI report. Live progress is written separately.
Color codes appear only in a terminal, so saved and piped reports are plain text.
HTML and JSON exports use UTF-8. If your terminal uses an older character
encoding, some characters may appear as Unicode escapes in the terminal log.

```bash
# Save terminal output to a text file
noweda data.csv > analysis.txt

# Pipe insights through grep
noweda data.csv | grep "PII"
noweda data.csv | grep "missing"
```

This PowerShell example saves the terminal output and both reports. Use quotes
around paths that contain spaces.

```powershell
noweda "customer export.xlsx" --html "customer review.html" --json "customer review.json" > "customer review.txt"
```

---

## Using the CLI in Scripts

```bash
#!/bin/bash

# Example: automated daily data quality check
FILE="daily_export.csv"
REPORT="reports/$(date +%Y-%m-%d).html"

mkdir -p reports
noweda "$FILE" --html "$REPORT" --json "${REPORT%.html}.json"
```

---

## Installing the CLI

The CLI is installed automatically with the package:

```bash
pip install noweda
noweda --help
```

If your shell cannot find `noweda`, use the executable from the virtual
environment where you installed it. These examples use `.venv`.

=== "Windows PowerShell"

    ```powershell
    .\.venv\Scripts\noweda.exe data.csv
    ```

=== "macOS and Linux"

    ```bash
    .venv/bin/noweda data.csv
    ```
