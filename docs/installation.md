# Installation

## Requirements

- Python 3.8 or higher
- pip

The direct `_eda()` methods and loaders are available starting with
[NowEDA 0.3.0](changelog.md#030).

NowEDA's core dependencies are installed automatically:

| Package | Version | Purpose |
|---|---|---|
| `pandas` | ≥ 1.3 | DataFrame engine |
| `numpy` | ≥ 1.21 | Numeric computation |
| `matplotlib` | ≥ 3.5 | Charts |
| `fonttools` | ≥ 4.60.2 on Python 3.9+ | Font handling for Matplotlib |
| `scipy` | ≥ 1.7 | Scientific routines for visual diagnostics |
| `scikit-learn` | ≥ 1.0 on Python 3.8, ≥ 1.5 on Python 3.9+ | Fitted visual diagnostics |
| `duckdb` | ≥ 1.1 | Disk-backed large-mode analytics |
| `pyarrow` | ≥ 14 and < 26 | Parquet, Feather, and ORC reading |
| `openpyxl` | ≥ 3.1 | Excel (.xlsx) reading |
| `lxml` | ≥ 4.6 | XML and HTML parsing |

See the [tested dependency versions](dependency-compatibility.md) for exact
combinations that passed compatibility checks with NowEDA 0.3.6.
NowEDA 0.3.7 limits PyArrow to versions below 26 because
[PyArrow 26 requires NumPy 2 when NumPy is installed](https://arrow.apache.org/blog/2026/10/08/26.0.0-release/).
NowEDA still supports environments using NumPy 1.

---

## Standard Install

=== "Windows PowerShell"

    ```powershell
    py -m pip install noweda
    ```

=== "macOS and Linux"

    ```bash
    python3 -m pip install noweda
    ```

In a Jupyter notebook, run `%pip install noweda` in a cell to install it for
the active kernel. Run `import noweda` in the next cell.

This includes CSV, gzip-compressed CSV, TSV, TAB, TXT, XLSX/XLSM,
JSON/JSONL, XML, HTML, Stata, SAS, Pickle, Parquet, Feather, and ORC.
You can read these files without PySpark or Java. The standard install also
includes charts and fitted model visuals through `df.viz_eda()`.

Use [large mode](user-guide/reading-data.md#basic-usage) to keep CSV,
gzip-compressed CSV, TSV, TAB, TXT, or Parquet files on disk. DuckDB reads
the file and NowEDA analyzes a sample.

---

## Install with Optional Format Support

Some formats and analysis features require additional libraries:

```bash
pip install "noweda[excel]"  # XLS, XLSB, ODS/ODF/ODT
pip install "noweda[ml]"     # Statsmodels-based diagnostics
```

The old `noweda[viz]` install command still works for existing projects.
Install other formats as extras:

=== "HDF5"

    ```bash
    pip install "noweda[hdf]"
    ```

    Installs `tables` (PyTables). Enables `.h5`, `.hdf`, `.hdf5`.

=== "SPSS"

    ```bash
    pip install "noweda[spss]"
    ```

    Installs `pyreadstat`. Enables `.sav`, `.zsav`.

=== "Everything"

    ```bash
    pip install "noweda[full]"
    ```

    Installs all optional dependencies at once.

---

## Install from Source

To run the current checkout, install it in the same environment as your
Python session or notebook kernel.

```bash
git clone https://github.com/NowDataLab/NowEDA.git
cd NowEDA
python -m pip install -e .
```

To run the test suite, install the test dependencies as well.

```bash
python -m pip install -e ".[test]"
python -m pytest tests/
```

---

## Verify Installation

```python
import noweda
print(noweda.__version__)

import pandas as pd
df = pd.DataFrame({"x": [1, 2, 3]})
df.stats_eda()
```

---

## What If an Optional Dependency Is Missing?

Install the extra for the format you need. For example, an HDF5 file
requires PyTables.

```python
from noweda import read_eda

read_eda("data.h5")
# ImportError: Reading .h5/.hdf5 files requires 'tables'.
# Install it with:  pip install noweda[hdf]
```

---

## Upgrading

```bash
pip install --upgrade noweda
```

---

## Uninstalling

```bash
pip uninstall noweda
```
