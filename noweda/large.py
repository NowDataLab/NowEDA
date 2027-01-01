"""Out-of-core dataset support for NowEDA.

LargeDataset exposes the familiar NowEDA methods directly while
keeping the source data on disk.  DuckDB supplies exact file-level metadata;
the existing pandas EDA engine runs against a bounded, deterministic sample.
Every method that uses that sample announces it before returning a result.
"""

from __future__ import annotations

import os
from glob import escape as escape_glob
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from noweda.io import _DEFAULT_LARGE_SAMPLE, _extension

_PLAIN_TEXT_FORMATS = {".csv", ".tsv", ".tab", ".txt"}
_LARGE_FORMATS = _PLAIN_TEXT_FORMATS | {".csv.gz", ".parquet"}
_COUNT_BYTES_PER_THREAD = 8 * 1024 * 1024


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
        self._decimal_positions: list[int] = []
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

    def _register_decimal_parquet(self) -> bool:
        """Keep exact decimal text through the scan, including precision above 38."""
        import pyarrow as pa
        import pyarrow.dataset as ds

        dataset = ds.dataset([str(self._source)], format="parquet")
        self._decimal_positions = [
            i for i, field in enumerate(dataset.schema) if pa.types.is_decimal(field.type)
        ]
        if not self._decimal_positions:
            return False

        # DuckDB can round wide decimals while reading Parquet, before a SQL
        # cast can help. Project only decimal fields to text in Arrow batches.
        columns = {
            field.name: ds.field(i).cast(pa.string()) if pa.types.is_decimal(field.type) else ds.field(i)
            for i, field in enumerate(dataset.schema)
        }
        scanner = dataset.scanner(columns=columns, use_threads=False)
        self._connection.register("noweda_source", scanner)
        return True

    def _create_source_view(self, *, sequential=False) -> None:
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
        # DuckDB scans accept glob patterns. The source snapshot refers to one
        # literal file, including when a directory name contains brackets.
        path = self._source.as_posix()
        pattern = escape_glob(path)
        # During glob expansion DuckDB treats a literal POSIX backslash as
        # a directory separator, even if the wildcards themselves are escaped.
        if "\\" in path and pattern != path:
            raise ValueError(
                "Large mode cannot safely read a path containing both a backslash "
                "and wildcard characters. Rename the path or use mode='small'."
            )
        quoted_path = pattern.replace("'", "''")
        if ext == ".parquet":
            if self._register_decimal_parquet():
                self._parallel_csv = False
                return
            source = f"read_parquet('{quoted_path}', hive_partitioning=false)"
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
            reader_options = options[ext] + (", parallel=false" if sequential else "")
            source = f"read_csv_auto('{quoted_path}', hive_partitioning=false{reader_options})"
        self._connection.execute(f"CREATE OR REPLACE VIEW noweda_source AS SELECT * FROM {source}")
        self._parallel_csv = ext in _PLAIN_TEXT_FORMATS and not sequential

    def _query_source(self, sql, *args, scalar=False):
        def read():
            # DuckDB can defer parsing until rows are fetched.
            result = self._connection.execute(sql, *args)
            if scalar:
                return result.fetchone()[0]
            frame = result.fetchdf()
            if self._decimal_positions:
                from decimal import Decimal

                for position in self._decimal_positions:
                    name = frame.columns[position]
                    frame[name] = frame[name].map(lambda value: None if pd.isna(value) else Decimal(value))
            return frame

        try:
            return read()
        except (self._duckdb.InvalidInputException, self._duckdb.NotImplementedException):
            if not self._parallel_csv:
                raise
            # Even with one thread, DuckDB can split a quoted multiline field
            # at a buffer boundary. Retry once without splitting, keeping strict
            # parsing for malformed files and the same reader for later queries.
            self._check_source()
            self._create_source_view(sequential=True)
            return read()

    @property
    def columns(self) -> list[str]:
        self._check_source()
        if self._columns is None:
            self._columns = list(self._connection.execute("DESCRIBE noweda_source").fetchdf()["column_name"])
        return list(self._columns)  # a copy, so that editing it cannot change the dataset

    @property
    def row_count(self) -> int:
        self._check_source()
        if self._row_count is None:
            count = self._count_rows()
            self._check_source()
            self._row_count = count
        return self._row_count

    def _count_rows(self) -> int:
        # Only a plain-text count needs a full, splittable scan. Parquet has
        # metadata and a gzip stream cannot be split at arbitrary offsets.
        threads = 1
        if self._parallel_csv:
            size = self._snapshot[2]  # st_size from _file_state()
            threads = max(1, min(4, os.cpu_count() or 1, size // _COUNT_BYTES_PER_THREAD))
        if threads > 1:
            self._connection.execute(f"SET threads = {threads}")
        try:
            return int(self._query_source("SELECT count(*) FROM noweda_source", scalar=True))
        finally:
            if threads > 1:
                # RESET would use DuckDB's default, which can change the sample.
                self._connection.execute("SET threads = 1")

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
        preview = self._query_source("SELECT * FROM noweda_source LIMIT ?", [n])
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
                self._cached_sample = self._query_source(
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
        result = self._pandas_accessor("ml_eda()", sample).mlall(
            target=target, problem_type=problem_type, features=features, plan=plan
        )
        if plan:
            sample_rows = result["scope"]["rows"]
            result["scope"] = {
                "rows": self._dataset.row_count,
                "sample_rows": sample_rows,
                "sample_based": self._dataset.row_count > sample_rows,
            }
        return result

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
