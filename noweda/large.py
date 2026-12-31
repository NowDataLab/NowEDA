"""Out-of-core dataset support for NowEDA.

LargeDataset exposes the familiar NowEDA methods directly while
keeping the source data on disk.  DuckDB supplies exact file-level metadata;
the existing pandas EDA engine runs against a bounded, deterministic sample.
Every method that uses that sample announces it before returning a result.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import re

import pandas as pd

from noweda.io import _DEFAULT_LARGE_SAMPLE, _extension

_LARGE_FORMATS = {".csv", ".csv.gz", ".tsv", ".tab", ".txt", ".parquet"}


def _analysis_rows(sample, default):
    if sample is None:
        return default
    if isinstance(sample, bool) or not isinstance(sample, int) or sample <= 0:
        raise ValueError("sample must be a positive integer")
    return sample


class LargeDataset:
    """A disk-backed NowEDA dataset returned by ``read_eda(mode='large')``.

    The source is never loaded in full.  Exact metadata such as the row count
    and columns comes from DuckDB; exploratory results use a bounded sample.
    """

    def __init__(self, file_path: str, *, chunksize: int = _DEFAULT_LARGE_SAMPLE, **read_kwargs: Any):
        if isinstance(chunksize, bool) or not isinstance(chunksize, int) or chunksize <= 0:
            raise ValueError("chunksize must be a positive integer")
        self.path = str(Path(file_path))
        self._source = Path(file_path).absolute()
        self._snapshot = self._file_state()
        self.chunksize = chunksize
        self.read_kwargs = read_kwargs
        self._cached_sample = None
        self._row_count: Optional[int] = None
        self._columns: Optional[list[str]] = None
        self._accessor: Optional[LargeEDAAccessor] = None

        self._duckdb = self._require_duckdb()
        # A seeded reservoir is repeatable when the file scan uses one thread.
        self._connection = self._duckdb.connect(":memory:", config={"threads": 1})
        self._create_source_view()

    @staticmethod
    def _require_duckdb():
        try:
            import duckdb
        except ImportError:  # pragma: no cover - package dependency guard
            raise ImportError(
                "Large mode requires DuckDB. Reinstall NowEDA to include its standard dependencies."
            ) from None
        return duckdb

    def _file_state(self):
        stat = self._source.stat()
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns

    def _check_source(self):
        message = "Source file changed or is unavailable. Reopen it with read_eda(..., mode='large')."
        try:
            if self._file_state() != self._snapshot:
                raise ValueError(message)
        except OSError as exc:
            raise ValueError(message) from exc

    def _create_source_view(self) -> None:
        ext = _extension(self.path)
        if ext not in _LARGE_FORMATS:
            supported = ", ".join(sorted(_LARGE_FORMATS))
            raise ValueError(
                f"Large mode supports: {supported}. Got: '{ext}'."
            )
        if self.read_kwargs:
            unsupported = ", ".join(sorted(self.read_kwargs))
            raise ValueError(
                "Reader options are not yet supported in large mode "
                f"({unsupported}). Configure the file delimiter or use mode='small'."
            )
        quoted_path = str(self._source).replace("'", "''")
        if ext == ".parquet":
            source = f"read_parquet('{quoted_path}')"
        else:
            # Match pandas even when column names look like data (e.g. years).
            header = ", header=true"
            options = {
                ".csv": header,
                ".txt": header,
                ".tsv": header + ", delim='\\t'",
                ".tab": header + ", delim='\\t'",
                ".csv.gz": header + ", compression='gzip'",
            }
            source = f"read_csv_auto('{quoted_path}'{options.get(ext, '')})"
        self._connection.execute(f"CREATE VIEW noweda_source AS SELECT * FROM {source}")
        self._restored_columns = self._columns = self._restore_header_case(ext, quoted_path)

    def _restore_header_case(self, ext, quoted_path):
        """Return the source headers when DuckDB renamed some that differ only in case.

        Column names ignore case in SQL, so DuckDB reads the headers x,X as x,X_1.
        """
        names = list(self._connection.execute("DESCRIBE noweda_source").fetchdf()["column_name"])
        known = {name.lower() for name in names}
        if not any(re.sub(r"_\d+$", "", name).lower() in known - {name.lower()} for name in names):
            return None
        if ext == ".parquet":
            from pyarrow.parquet import read_schema
            header = read_schema(self._source).names
        else:
            delimiter, quote = self._connection.execute(
                f"SELECT Delimiter, Quote FROM sniff_csv('{quoted_path}')"
            ).fetchone()
            header = [str(label) for label in pd.read_csv(
                self._source, nrows=0, sep="\t" if ext in {".tsv", ".tab"} else delimiter,
                quotechar=quote if len(quote) == 1 and quote != "\0" else '"',
            ).columns]
        if len(header) != len(names):
            return None
        restored = [
            label if re.fullmatch(re.escape(label) + r"(_\d+)+", name) else name
            for name, label in zip(names, header)
        ]
        return restored if restored != names and len(set(restored)) == len(restored) else None

    def _fetch(self, query, parameters=()):
        frame = self._connection.execute(query, list(parameters)).fetchdf()
        if self._restored_columns:
            frame.columns = self._restored_columns
        return frame

    @property
    def columns(self) -> list[str]:
        self._check_source()
        if self._columns is None:
            self._columns = list(self._connection.execute("DESCRIBE noweda_source").fetchdf()["column_name"])
        return self._columns

    @property
    def row_count(self) -> int:
        self._check_source()
        if self._row_count is None:
            self._row_count = int(self._connection.execute("SELECT count(*) FROM noweda_source").fetchone()[0])
        return self._row_count

    @property
    def shape(self) -> tuple[int, int]:
        return (self.row_count, len(self.columns))

    def __len__(self) -> int:
        return self.row_count

    def head(self, n: int = 5) -> pd.DataFrame:
        """Return the first *n* rows as a pandas DataFrame without loading the source.

        This mirrors ``pandas.DataFrame.head()`` and is exact: it reads only
        the requested leading rows from the disk-backed source.
        """
        self._check_source()
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("n must be an integer")
        if n < 0:
            n = max(self.row_count + n, 0)
        preview = self._fetch("SELECT * FROM noweda_source LIMIT ?", [n])
        self._check_source()
        return preview

    def _sample(self, rows: Optional[int] = None) -> pd.DataFrame:
        rows = min(_analysis_rows(rows, self.chunksize), self.row_count)
        if self._cached_sample is None or len(self._cached_sample) != rows:
            if rows == self.row_count:
                self._cached_sample = self.head(rows)
            else:
                # Keep original order for temporal analysis. DuckDB needs a
                # literal reservoir size; rows comes from validated integers.
                ordinal = "_noweda_row"
                names = {name.lower() for name in self.columns}
                while ordinal in names:
                    ordinal += "_"
                self._cached_sample = self._fetch(
                    f"SELECT * EXCLUDE ({ordinal}) FROM "
                    f"(SELECT *, row_number() OVER () AS {ordinal} FROM noweda_source) "
                    f"USING SAMPLE reservoir({rows} ROWS) REPEATABLE (42) ORDER BY {ordinal}"
                )
        self._check_source()
        return self._cached_sample

    @property
    def eda(self) -> "LargeEDAAccessor":
        if self._accessor is None:
            self._accessor = LargeEDAAccessor(self)
        return self._accessor

    noweda = eda

    def stats_eda(self, sample=None):
        """Print statistical findings for a bounded sample of the file."""
        return self.eda.statsall(sample=sample)

    def report_eda(self, sample=None):
        """Return structured findings and their sample scope."""
        return self.eda.report(sample=sample)

    def viz_eda(self, sample=None, target=None, max_plots=15, *, problem_type=None):
        """Draw visual diagnostics from a bounded sample."""
        return self.eda.vizall(
            sample=sample, target=target, max_plots=max_plots, problem_type=problem_type
        )

    def ml_eda(self, target=None, problem_type=None, features=None, plan=False, sample=None):
        """Get modeling guidance based on a bounded sample."""
        return self.eda.mlall(
            target=target, problem_type=problem_type, features=features, plan=plan, sample=sample
        )

    def profile_column_eda(self, column_name, sample=None):
        """Profile one column using the file's analysis sample."""
        return self.eda.profile_column(column_name, sample=sample)

    def compare_eda(self, other, sample=None):
        """Compare sampled findings with another file or a pandas DataFrame."""
        return self.eda.compare(other, sample=sample)


class LargeEDAAccessor:
    """Large-mode facade for the supported NowEDA methods."""

    _SUPPORTED = {"statsall", "report", "vizall", "mlall", "profile_column", "compare"}

    def __init__(self, dataset: LargeDataset):
        self._dataset = dataset

    def _announce_sample(self, method: str, sample_rows: int) -> None:
        total = self._dataset.row_count
        if sample_rows == total:
            print(
                f"\nNowEDA large mode · {method}: running on all {total:,} rows; "
                "results are not sample-based.\n"
            )
            return
        print(
            f"\nNowEDA large mode · {method}: sample-based results use "
            f"{sample_rows:,} of {total:,} rows. Estimates may differ from the full dataset.\n"
        )

    def _pandas_accessor(self, method, sample):
        frame = self._dataset._sample(sample)
        self._announce_sample(method, len(frame))
        return frame.eda

    def statsall(self, sample=None):
        """Print exploratory analysis from a bounded sample; row count is exact."""
        analysis = self._pandas_accessor("stats_eda()", sample)
        print(f"Exact dataset size: {self._dataset.row_count:,} rows × {len(self._dataset.columns)} columns")
        return analysis.statsall()

    def report(self, sample=None):
        """Return a sampled report with large-mode metadata describing its scope."""
        report = self._pandas_accessor("report_eda()", sample).report()
        sample_rows = report["dimensions"]["rows"]
        sampled = self._dataset.row_count > sample_rows
        report["large_mode"] = {
            "source": self._dataset.path,
            "rows": self._dataset.row_count,
            "columns": len(self._dataset.columns),
            "sample_rows": sample_rows,
            "result_scope": (
                "sample-based except dataset dimensions" if sampled else "full dataset"
            ),
        }
        return report

    def vizall(self, sample=None, target=None, max_plots=15, *, problem_type=None):
        """Render ranked charts from the large-mode sample."""
        result = self._pandas_accessor("viz_eda()", sample).vizall(
            target=target, max_plots=max_plots, problem_type=problem_type
        )
        sample_rows = result["scope"]["rows"]
        result["scope"] = {
            "rows": self._dataset.row_count,
            "sample_rows": sample_rows,
            "sample_based": self._dataset.row_count > sample_rows,
        }
        return result

    def mlall(self, target=None, problem_type=None, features=None, plan=False, sample=None):
        """Create ML guidance from the sample and identify it as estimated."""
        return self._pandas_accessor("ml_eda()", sample).mlall(
            target=target, problem_type=problem_type, features=features, plan=plan
        )

    def profile_column(self, column_name, sample=None):
        """Profile a column from the sample."""
        return self._pandas_accessor("profile_column_eda()", sample).profile_column(column_name)

    def compare(self, other, sample=None):
        """Compare two sampled large datasets, or a large dataset and pandas frame."""
        analysis = self._pandas_accessor("compare_eda()", sample)
        if isinstance(other, LargeDataset):
            second_rows = other.row_count
            other = other._sample(sample)
            print(f"Second large dataset: analyzing {len(other):,} of {second_rows:,} source rows.")
        return analysis.compare(other)

    def __getattr__(self, name: str):
        if name not in self._SUPPORTED:
            raise AttributeError(
                f"'{name}' is not available in large mode yet. Supported methods: "
                f"{', '.join(sorted(self._SUPPORTED))}."
            )
        raise AttributeError(name)
