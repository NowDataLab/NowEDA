# Tested dependency versions for NowEDA 0.3.6

This page records the 0.3.6 compatibility audit, including the PySpark
versions tested for that release. See the [installation guide](installation.md)
for current requirements.

Use this table to reproduce a tested setup or compare it with an installation that behaves differently. Each row records one set of versions tested together. Windows coverage in this snapshot is limited to the Python 3.11 wheel, CLI, and notebook smoke tests.

The snapshot covers the wheel built from [commit `1ed289b`](https://github.com/NowDataLab/NowEDA/commit/1ed289b121afafe94939849146f65b29585a8277) and successful checks from the corresponding [GitHub Actions run](https://github.com/NowDataLab/NowEDA/actions/runs/52338698320). Test coverage varies by row. The listed combinations cover specific releases within the dependency ranges. The two Ubuntu smoke tests on Python 3.10 and 3.12 used an earlier revision of 0.3.6.

[Download the exact resolved package versions (TSV)](assets/dependency-versions-0.3.6.tsv), including indirect dependencies.

## Choosing a Python version

For new projects, use a maintained Python release such as 3.11 or 3.13 and
allow compatible package updates. Daily health checks audit the same PyPI
release on Python 3.8 and 3.11 and group findings by dependency.

- Python 3.8 remains a compatibility target and resolves older releases of
  [fontTools](https://github.com/NowDataLab/NowEDA/issues/122) and
  [scikit-learn](https://github.com/NowDataLab/NowEDA/issues/125). The patched
  releases for the advisories in those trackers require Python 3.9 or later.
- The [Pillow tracker](https://github.com/NowDataLab/NowEDA/issues/123) covers
  advisories in both legacy and modern environments. Each advisory lists its
  affected versions and any available fixes.
- The advisory in the [PyArrow tracker](https://github.com/NowDataLab/NowEDA/issues/124)
  concerns a C++ feature outside the Python bindings used by NowEDA.
  [Apache Arrow advisory](https://github.com/advisories/GHSA-rgxp-2hwp-jwgg)

## Standard installation

| Profile | Python | Platform | pandas | numpy | matplotlib | scipy | scikit-learn | pyspark | duckdb | pyarrow | openpyxl | lxml | Verification |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mac-py39-latest | 3.9.25 | macOS arm64 | 2.3.3 | 2.0.2 | 3.9.4 | 1.13.1 | 1.6.1 | 4.0.5 | 1.4.5 | 21.0.0 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped plus installed quick starts |
| mac-py39-spark35 | 3.9.25 | macOS arm64 | 2.3.3 | 2.0.2 | 3.9.4 | 1.13.1 | 1.6.1 | 3.5.10 | 1.4.5 | 21.0.0 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped plus installed quick starts |
| mac-py310-latest | 3.10.22 | macOS arm64 | 2.3.3 | 2.2.6 | 3.10.9 | 1.15.3 | 1.7.2 | 4.2.1 | 1.5.6 | 25.0.1 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped plus installed quick starts |
| mac-py310-spark35 | 3.10.22 | macOS arm64 | 2.3.3 | 2.2.6 | 3.10.9 | 1.15.3 | 1.7.2 | 3.5.10 | 1.5.6 | 25.0.1 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped plus installed quick starts |
| mac-py310-pandas14 | 3.10.22 | macOS arm64 | 1.4.4 | 1.26.4 | 3.10.9 | 1.15.3 | 1.7.2 | 3.5.10 | 1.5.6 | 25.0.1 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped |
| mac-py310-pandas15 | 3.10.22 | macOS arm64 | 1.5.3 | 1.26.4 | 3.10.9 | 1.15.3 | 1.7.2 | 3.5.10 | 1.5.6 | 25.0.1 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped plus installed quick starts |
| mac-py310-pandas20 | 3.10.22 | macOS arm64 | 2.0.3 | 1.26.4 | 3.10.9 | 1.15.3 | 1.7.2 | 3.5.10 | 1.5.6 | 25.0.1 | 3.1.5 | 6.2.1 | 335 tests passed, 2 skipped plus installed quick starts |
| mac-py311-latest | 3.11.15 | macOS arm64 | 3.1.2 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | 337 tests passed plus installed quick starts |
| mac-py311-pandas21 | 3.11.15 | macOS arm64 | 2.1.4 | 1.26.4 | 3.11.2 | 1.17.1 | 1.9.1 | 3.5.10 | 2.0.1 | 25.0.1 | 3.1.5 | 6.2.1 | 337 tests passed plus installed quick starts |
| mac-py311-pandas22 | 3.11.15 | macOS arm64 | 2.2.3 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | 337 tests passed plus installed quick starts |
| mac-py311-pandas23 | 3.11.15 | macOS arm64 | 2.3.3 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | 337 tests passed plus installed quick starts |
| mac-py312-latest | 3.12.13 | macOS arm64 | 3.1.2 | 2.5.5 | 3.11.2 | 1.18.1 | 1.10.0 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | 337 tests passed plus installed quick starts |
| mac-py313-latest | 3.13.14 | macOS arm64 | 3.1.2 | 2.5.5 | 3.11.2 | 1.18.1 | 1.10.0 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | 337 tests passed plus installed quick starts |
| linux-py38-pandas13 | 3.8.18 | Ubuntu x64 | 1.3.5 | 1.24.4 | 3.7.5 | 1.10.1 | 1.3.2 | 3.5.10 | 1.2.2 | 17.0.0 | 3.1.5 | 6.2.1 | [335 passed, 2 skipped](https://github.com/NowDataLab/NowEDA/actions/runs/52338698320/job/161876095978) |
| linux-py311-pandas23 | 3.11.18 | Ubuntu x64 | 2.3.3 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | [337 passed](https://github.com/NowDataLab/NowEDA/actions/runs/52338698320/job/161876096284) |
| linux-py311-pandas31 | 3.11.18 | Ubuntu x64 | 3.1.2 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | [337 passed](https://github.com/NowDataLab/NowEDA/actions/runs/52338698320/job/161876095922) |
| mac-py311-ci-wheel | 3.11.9 | macOS arm64 | 3.1.2 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | [Installed wheel, CLI, and notebook](https://github.com/NowDataLab/NowEDA/actions/runs/52338698320/job/161876381706) |
| win-py311-wheel | 3.11.9 | Windows x64 | 3.1.2 | 2.4.6 | 3.11.2 | 1.17.1 | 1.9.1 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | [Installed wheel, CLI, and notebook](https://github.com/NowDataLab/NowEDA/actions/runs/52338698320/job/161876382354) |
| linux-py310-smoke | 3.10.22 | Ubuntu x64 | 2.3.3 | 2.2.6 | 3.10.9 | 1.15.3 | 1.7.2 | 4.2.1 | 1.5.6 | 25.0.1 | 3.1.5 | 6.2.1 | [Installed quick starts and tutorial (prior 0.3.6 revision)](https://github.com/NowDataLab/NowEDA/actions/runs/52187451434/job/161379054994) |
| linux-py312-smoke | 3.12.16 | Ubuntu x64 | 3.1.2 | 2.5.5 | 3.11.2 | 1.18.1 | 1.10.0 | 4.3.0 | 2.0.1 | 27.0.0 | 3.1.5 | 6.2.1 | [Installed quick starts and tutorial (prior 0.3.6 revision)](https://github.com/NowDataLab/NowEDA/actions/runs/52187451434/job/161379054862) |

## Optional runtime libraries

These versions were tested together with the Python 3.11.15 standard stack on Apple Silicon using `noweda[full]`.

| Package | Version | Check |
|---|---|---|
| xlrd | 2.0.2 | Legacy Excel (.xls) |
| pyxlsb | 1.0.10 | Excel Binary Workbook (.xlsb) |
| odfpy | 1.4.1 | OpenDocument spreadsheet (.ods) |
| tables | 3.12.0 | HDF5 read and write |
| pyreadstat | 1.3.9 | SPSS (.sav) read and write |
| statsmodels | 0.15.0 | Stationarity and seasonality helpers |

PySpark 4.3.0 also passed real Parquet and ORC reads and conversion to pandas on macOS arm64 with Temurin JDK 21. Spark emitted an upstream warning about incomplete pandas 3 support. The successful I/O checks cover these paths.

## Compatibility gaps found

- On macOS arm64 with Python 3.8.20, the unconstrained resolver selected `lxml 6.2.1`. Its source build failed because the generated code required Python 3.9 or newer. A wheel-based resolution selected `lxml 5.1.0` and `duckdb 1.2.2`. The quick starts passed, but the lxml wheel failed to load a native symbol, blocking the XML smoke test and full test collection.
- pandas 1.3.5 has no CPython 3.8 wheel for macOS arm64. The hosted Ubuntu x64 job verified pandas 1.3.5 with Python 3.8.
- In the isolated Debian arm64 check, pandas 1.3.5 raised `ModuleNotFoundError: pkg_resources` in four chart tests when setuptools was absent. Installing `setuptools 75.3.2` passed all four targeted tests.
- The pandas 1.4.4 profile includes setuptools 80.9.0 for the older plotting backend.
- With pandas 2.1.4 and NumPy 1.26.4, dependency resolution accepted PyArrow 27.0.0, but PyArrow refused to import. This caused seven file-format test failures despite the metadata check passing. Re-running with PyArrow 25.0.1 passed the complete suite.
- With pandas 3.0.6, one classification recommendation test failed with `cannot reindex on an axis with duplicate labels`. The pandas 3.1.2 profile passed.
- The local Python 3.8 quick-start runner supplied the equivalent of `Path.is_relative_to()`, which was introduced in Python 3.9. The package wheel was exercised as built.

The default installation and dependency metadata are described in the [installation guide](installation.md).
