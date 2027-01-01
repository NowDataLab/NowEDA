# Reading Data

`read_eda()` chooses a reader from the file extension and returns a pandas
DataFrame in small mode. You can call NowEDA's analysis methods directly on
the returned DataFrame. See the [API reference](../api-reference.md#loading-data)
for loader signatures and [large-mode methods](../api-reference.md#large-mode-datasets).

---

## Basic Usage

```python
from noweda import read_eda

df = read_eda("path/to/file.csv")
```

Small mode accepts format-specific pandas options. For example, `nrows=5_000`
on a CSV loads the first 5,000 rows. Without a row limit, the resulting
DataFrame must fit in memory.

For delimited files, the first row supplies the column names by default,
even if the names look like years or other numbers. For files without
headers, use `read_eda("data.csv", header=None)` or
`read_chunked_eda("data.csv", header=None, concat=False)`. Large mode
requires a header row for delimited files.

If you edit or replace the source, reopen it with `read_eda(..., mode="large")`.

Large mode reads one file, even when its name contains brackets. On macOS
and Linux, if the path contains both a literal backslash and one of
`*`, `?` or `[`, rename it or use `mode="small"` if it fits in memory.
NowEDA checks file metadata before reusing cached results.

Choose large mode for CSV, gzip-compressed CSV (`.csv.gz`), TSV, TAB, TXT,
or Parquet files that should stay on disk. It returns a
`LargeDataset` with six analysis methods and a pandas
preview from `head()`. Pass the file path, mode, and chunk size. Extra reader
options such as `sep` or `nrows` are supported in small mode.

```python
from noweda import read_eda

data = read_eda("data.csv", mode="large")
print(data.shape)
preview = data.head()
data.stats_eda()
visuals = data.viz_eda(
    target="fraud_flag",
    sample=25_000,
    max_plots=15,
)
data.ml_eda(target="fraud_flag")
report = data.report_eda()
print(report["large_mode"])
```

Large mode calculates source dimensions exactly and announces how many rows
each analysis uses. The loader's `chunksize` sets the default for all six
methods and starts at 10,000 rows. Pass `sample=25_000` to a method to change
the limit for that call. Calls with the same limit use the same reproducible
sample. If the source fits within the limit, the method uses all rows.
Check the returned chart's `scope` or the report's `large_mode` metadata to
see which rows the findings represent.

For larger uncompressed CSV, TSV, TAB and TXT files, DuckDB can use up to
four threads for the first row count. NowEDA saves the count for later calls
and uses one thread for previews and sampling to keep row order reproducible.
If DuckDB has trouble splitting a quoted field across lines, NowEDA retries
the read once in sequence. It still reports malformed rows.

### Check how the CSV reader interprets missing values

A missing rate can change even when both modes read every row. For example,
`NA` might be a region code rather than a missing value. Compare the previews
before interpreting the report:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from noweda import read_eda

with TemporaryDirectory() as folder:
    path = Path(folder) / "regions.csv"
    path.write_text("site,amount\nNA,1\nEU,2\nNA,3\n", encoding="utf-8")
    for mode in ("small", "large"):
        data = read_eda(str(path), mode=mode)
        print(mode, data.head())
        print(data.report_eda()["results"]["missing"]["site"])

    codes = read_eda(str(path), mode="small", keep_default_na=False)
    print(codes.head())
```

With pandas 2.2.3, small mode counted two of the three `site` values as
missing. With DuckDB 1.5.5, large mode kept both `NA` strings and reported
zero missing values. Reader versions and settings can affect these results.

In small mode, `keep_default_na=False` disables **all** default pandas
missing-value markers, including empty fields. Add `na_values=[""]` if
empty fields should still count as missing. These pandas options do not
apply to large mode.

### Process every row in batches

`read_chunked_eda()` uses pandas to iterate over delimited text, including
`.csv.gz`, or line-delimited JSON. Set `concat=False` to process one chunk at a time.

For chunked JSON, put one object on each line. For a top-level array,
use `read_eda("data.json")` or `read_eda("data.jsonl", lines=False)`.
An empty JSON Lines file yields no chunks or an empty DataFrame with `concat=True`.
The default `concat=True` combines the chunks into a single DataFrame.

```python
from noweda import read_chunked_eda

rows = 0
for chunk in read_chunked_eda("data.csv", chunksize=20_000, concat=False):
    rows += len(chunk)
print(rows)
```

---

## Supported Formats

Run the `read_eda` import above before trying the format examples.

### Delimited Text

=== "CSV (.csv and .csv.gz)"

    ```python
    # Basic
    df = read_eda("data.csv")
    compressed = read_eda("data.csv.gz")

    # With options
    df = read_eda("data.csv", sep=",", encoding="utf-8", nrows=1000)
    df = read_eda("data.csv", skiprows=2, header=0)
    df = read_eda("data.csv", usecols=["id", "name", "amount"])
    df = read_eda("data.csv", dtype={"id": str, "amount": float})
    df = read_eda("data.csv", parse_dates=["created_at"])
    df = read_eda("data.csv", na_values=["N/A", "NULL", "-"])
    ```

    File extensions recognized: `.csv` and `.csv.gz` (case-insensitive)

=== "TSV (.tsv / .tab)"

    ```python
    # Auto-detected as tab-separated
    df = read_eda("data.tsv")
    df = read_eda("data.tab")

    # Override separator for non-standard delimiters
    df = read_eda("data.csv", sep="|")    # pipe-delimited
    df = read_eda("data.csv", sep=";")    # semicolon-delimited
    ```

    File extensions recognized: `.tsv`, `.tab`

=== "Plain Text (.txt)"

    ```python
    # Treated as CSV by default; pass sep= for other delimiters
    df = read_eda("data.txt")
    df = read_eda("data.txt", sep="\t")
    ```

---

### Spreadsheets

=== "Excel (.xlsx)"

    ```python
    # Basic — reads the first sheet
    df = read_eda("data.xlsx")

    # Specific sheet
    df = read_eda("data.xlsx", sheet_name="Sales Q1")
    df = read_eda("data.xlsx", sheet_name=0)   # by index

    # Skip header rows
    df = read_eda("data.xlsx", skiprows=3, header=0)

    # Select specific columns
    df = read_eda("data.xlsx", usecols="A:E")
    df = read_eda("data.xlsx", usecols=[0, 1, 4])
    ```

    File extensions recognized: `.xlsx`, `.xlsm`, `.xlsb`. For `.xlsb`, install `noweda[excel]`.

=== "Legacy Excel (.xls)"

    ```python
    df = read_eda("data.xls")
    df = read_eda("data.xls", sheet_name="Sheet1")
    ```

    File extensions recognized: `.xls`

=== "OpenDocument (.ods)"

    ```python
    df = read_eda("data.ods")
    df = read_eda("data.odf")
    df = read_eda("data.odt")
    ```

    Requires `odfpy`: `pip install "noweda[excel]"`

---

### JSON

=== ".json"

    ```python
    # Records orient (most common)
    # [{"col1": val1, "col2": val2}, ...]
    df = read_eda("data.json")

    # Other orients
    df = read_eda("data.json", orient="columns")
    df = read_eda("data.json", orient="index")
    df = read_eda("data.json", orient="split")

    # Records written as a list of objects
    df = read_eda("data.json", orient="records")
    ```

=== ".jsonl (JSON Lines)"

    Each line is one JSON object — common for streaming / log data:

    ```python
    df = read_eda("events.jsonl", lines=True)
    ```

#### Prepare nested JSON for analysis

JSON readers can return columns containing dictionaries or lists. NowEDA
names those columns in its analysis error. Select the scalar columns for a
quick review, or flatten the objects and decide what each list represents.
For example, if each row is an order and `items` is a list, count the items
to keep one row per order.

```python
import pandas as pd
from noweda import read_eda

orders = read_eda("orders.json")
flat = pd.json_normalize(orders.to_dict(orient="records"))
flat["item_count"] = flat.pop("items").str.len()
flat.stats_eda()
```

Use `explode()` when the question calls for one row per item.

---

### XML

```python
df = read_eda("data.xml")

# Specify XPath to the row elements
df = read_eda("data.xml", xpath=".//record")

# Specify namespace
df = read_eda("data.xml", namespaces={"ns": "http://example.com/ns"})
```

!!! note
    `lxml` is required and installed automatically with NowEDA.

---

### HTML

```python
# Reads the first `<table>` found in the file
df = read_eda("data.html")
df = read_eda("data.htm")

# Select the first table that matches the text
df = read_eda("data.html", match="Revenue")   # match by text
```

!!! tip
    HTML tables are very common on web pages. Export any web table to `.html` and NowEDA will parse it.

---

### Parquet / Feather / ORC

In small mode (the default), `read_eda()` uses pandas and PyArrow for these
formats at any file size. Both come with NowEDA. The resulting DataFrame
must fit in memory. Use `columns=` to load only the columns you need.

=== "Parquet"

    ```python
    df = read_eda("data.parquet")

    # Load three columns into memory
    df = read_eda("data.parquet", columns=["id", "amount", "date"])

    # Filter by amount
    df = read_eda("data.parquet", filters=[("amount", ">", 1000)])
    ```

    To keep the file on disk, use `mode="large"`. DuckDB reads the Parquet
    file and NowEDA analyzes a sample. For Parquet decimal columns, NowEDA
    uses PyArrow to keep exact values and returns Python `Decimal` objects
    in previews and samples. Use small mode for `columns=` or `filters=`.

    ```python
    data = read_eda("data.parquet", mode="large")
    data.stats_eda()
    ```

=== "Feather"

    ```python
    df = read_eda("data.feather")
    df = read_eda("data.feather", columns=["col1", "col2"])
    ```

    NowEDA reads Feather files in small mode only.

=== "ORC"

    ```python
    df = read_eda("data.orc")
    df = read_eda("data.orc", columns=["id", "value"])
    ```

    NowEDA reads ORC files in small mode only. Selected columns may appear
    in their original file order.

---

### HDF5

Only open HDF5 files from trusted sources. Fixed-format stores can contain
pickled objects that execute code when loaded.

!!! warning "Requires tables (PyTables)"
    ```bash
    pip install "noweda[hdf]"
    ```

```python
df = read_eda("data.h5")
df = read_eda("data.hdf5")
df = read_eda("data.hdf")

# Specify the key (dataset name inside the HDF5 file)
df = read_eda("data.h5", key="/transactions")
df = read_eda("data.h5", key="df")
```

HDF5 stores multiple datasets in a single file under named keys. Use
`pandas.HDFStore` to inspect the keys of a pandas HDF file.

---

### Statistical Software

=== "Stata (.dta)"

    ```python
    df = read_eda("data.dta")

    # Convert categoricals (Stata uses numeric codes with labels)
    df = read_eda("data.dta", convert_categoricals=True)
    ```

    No extra dependencies needed.

=== "SAS (.sas7bdat / .xpt)"

    ```python
    df = read_eda("data.sas7bdat")
    df = read_eda("data.xpt")      # SAS transport format

    ```

    No extra dependencies needed. For chunked SAS reads, call pandas'
    `pd.read_sas(..., chunksize=10_000)` directly, then use the NowEDA methods
    on each DataFrame it yields.

=== "SPSS (.sav)"

    !!! warning "Requires pyreadstat"
        ```bash
        pip install "noweda[spss]"
        ```

    ```python
    df = read_eda("data.sav")
    df = read_eda("data.zsav")    # compressed SPSS

    labels = read_eda("data.sav", convert_categoricals=True)  # value labels (default)
    codes = read_eda("data.sav", convert_categoricals=False)  # original numeric codes
    ```

---

### Python Pickle

```python
df = read_eda("data.pkl")
df = read_eda("data.pickle")
```

!!! warning "Security note"
    Only load pickle files from sources you trust. Pickle files can execute arbitrary code on load.

---

## Error Handling

### Unsupported format

```python
read_eda("data.avro")
# ValueError: Unsupported file extension: '.avro'
# Supported extensions: .csv, .feather, .h5, .hdf, ...
```

### File not found

```python
read_eda("missing.csv")
# FileNotFoundError: File not found: missing.csv
```

### Missing PyArrow

```python
read_eda("data.parquet")
```

If the error mentions a missing `pyarrow` package, run
`python -m pip install noweda` in the same environment as your script.

---

## Complete Format Reference

| Extension | Format | Extra Dep |
|---|---|---|
| `.csv` | Comma-separated values | — |
| `.csv.gz` | Gzip-compressed CSV | — |
| `.tsv` `.tab` | Tab-separated values | — |
| `.txt` | Plain text (assumed CSV) | — |
| `.xlsx` `.xlsm` | Excel (modern) | — |
| `.xlsb` | Excel binary | `noweda[excel]` |
| `.xls` | Excel (legacy) | `noweda[excel]` |
| `.ods` `.odf` `.odt` | OpenDocument spreadsheet | `odfpy` |
| `.json` `.jsonl` | JSON / JSON Lines | — |
| `.xml` | XML | `lxml` (auto-installed) |
| `.html` `.htm` | HTML table | `lxml` (auto-installed) |
| `.parquet` | Apache Parquet | Included via `pyarrow` |
| `.feather` | Apache Feather | Included via `pyarrow` |
| `.orc` | Apache ORC | Included via `pyarrow` |
| `.h5` `.hdf` `.hdf5` | HDF5 | `noweda[hdf]` |
| `.dta` | Stata | — |
| `.sas7bdat` `.xpt` | SAS | — |
| `.sav` `.zsav` | SPSS | `noweda[spss]` |
| `.pkl` `.pickle` | Python pickle | — |
