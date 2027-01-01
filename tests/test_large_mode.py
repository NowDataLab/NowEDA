import csv
from decimal import Decimal
from unittest.mock import Mock

import duckdb
import pandas as pd
import pytest

import noweda as eda


def _write_csv(path, rows=12):
    pd.DataFrame(
        {
            "customer_id": range(rows),
            "amount": [float(i) for i in range(rows)],
            "churned": [i % 2 for i in range(rows)],
        }
    ).to_csv(path, index=False)


def test_large_read_returns_disk_backed_dataset(tmp_path):
    path = tmp_path / "data.csv"
    _write_csv(path)

    data = eda.read(path, mode="large", chunksize=5)

    assert isinstance(data, eda.LargeDataset)
    assert data.shape == (12, 3)
    assert data.columns == ["customer_id", "amount", "churned"]
    preview = data.head(2)
    assert list(preview["customer_id"]) == [0, 1]
    assert len(preview) == 2


def _observe_counts(data, monkeypatch, *, fail=False):
    """Record the live DuckDB thread setting during each count."""
    connection = data._connection
    counts = []

    def execute(sql, *args):
        if "count(*)" in sql.lower():
            counts.append(connection.execute("SELECT current_setting('threads')").fetchone()[0])
            if fail:
                raise RuntimeError("Interrupted count")
        return connection.execute(sql, *args)

    monkeypatch.setattr(data, "_connection", Mock(execute=execute))
    return counts


def test_parallel_count_keeps_preview_and_seeded_sample_in_source_order(tmp_path, monkeypatch):
    path = tmp_path / "events.csv"
    # Include quoted newlines and span several CSV buffers.
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write("_NowEDA_Row,note\n")
        note = "x" * 180
        for i in range(100_000):
            stream.write(f'{i},"{note}\nsecond line"\n')

    monkeypatch.setattr("noweda.large.os.cpu_count", lambda: 1)
    reference = eda.read_eda(path, mode="large", chunksize=100)._sample()
    monkeypatch.setattr("noweda.large.os.cpu_count", lambda: 8)
    data = eda.read_eda(path, mode="large", chunksize=100)
    counts = _observe_counts(data, monkeypatch)

    assert data.shape == (100_000, 2)
    assert data._connection.execute("SELECT current_setting('threads')").fetchone()[0] == 1
    assert data.head(3)["_NowEDA_Row"].tolist() == [0, 1, 2]
    pd.testing.assert_frame_equal(data._sample(), reference)
    assert data._sample(50)["_NowEDA_Row"].is_monotonic_increasing
    pd.testing.assert_frame_equal(data._sample(), reference)
    assert counts == [2]  # Only the first call scans the file for its row count.


def test_large_csv_with_embedded_rows(tmp_path):
    # A line inside a quoted field can look like a complete row at a buffer boundary.
    path = tmp_path / "notes.csv"
    embedded = "\n9999,aaaa,1111\n9998,bbbb,2222\n9997,cccc,3333\n"
    note = "x" * 128
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["id", "notes", "value"])
        for i in range(120_000):
            writer.writerow([i, note + (embedded if i % 4 == 0 else ""), i])

    data = eda.read_eda(path, mode="large")
    assert data.shape == (120_000, 3)
    assert data.head(1).iloc[0]["notes"] == note + embedded
    sample = data._sample(100)
    assert len(sample) == 100
    assert sample["id"].is_monotonic_increasing
    for row in sample.itertuples():
        assert row.id == row.value
        assert row.notes == note + (embedded if row.id % 4 == 0 else "")
    # A preview can be the first operation and fail only when fetching rows.
    other = eda.read_eda(path, mode="large")
    preview = other.head(120_000)
    assert len(preview) == 120_000
    assert preview.iloc[-4]["notes"] == note + embedded
    pd.testing.assert_frame_equal(other._sample(100), sample)


def test_large_csv_rejects_malformed_row_after_inference(tmp_path):
    path = tmp_path / "broken.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write("id,note\n")
        stream.write(("1," + "x" * 260 + "\n") * 70_000)
        stream.write("2,end,unexpected\n")

    data = eda.read_eda(path, mode="large")
    with pytest.raises(duckdb.Error):
        _ = data.row_count
    assert data._row_count is None
    assert data._connection.execute("SELECT current_setting('threads')").fetchone()[0] == 1
    assert data.head(1)["id"].tolist() == [1]


def test_count_restores_one_thread_after_failure_and_can_retry(tmp_path, monkeypatch):
    path = tmp_path / "events.tsv"
    path.write_text("id\tname\n1\tA\n2\tB\n")
    monkeypatch.setattr("noweda.large._COUNT_BYTES_PER_THREAD", 1)
    monkeypatch.setattr("noweda.large.os.cpu_count", lambda: 64)
    data = eda.read_eda(path, mode="large")
    with monkeypatch.context() as patch:
        counts = _observe_counts(data, patch, fail=True)
        with pytest.raises(RuntimeError, match="Interrupted count"):
            _ = data.row_count
    assert counts == [4]
    assert data._connection.execute("SELECT current_setting('threads')").fetchone()[0] == 1
    assert data.row_count == 2


def test_change_during_count_is_detected_before_caching(tmp_path, monkeypatch):
    path = tmp_path / "events.csv"
    _write_csv(path)
    data = eda.read_eda(path, mode="large")
    count_rows = data._count_rows

    def count_then_append():
        result = count_rows()
        with path.open("a", encoding="utf-8") as stream:
            stream.write("42,8,1\n")
        return result

    monkeypatch.setattr(data, "_count_rows", count_then_append)
    with pytest.raises(ValueError, match="Source file changed"):
        _ = data.row_count
    assert data._row_count is None
    assert eda.read_eda(path, mode="large").row_count == 13


@pytest.mark.parametrize("extension", ["csv", "csv.gz", "parquet"])
def test_small_or_unsplittable_counts_stay_serial(tmp_path, monkeypatch, extension):
    path = tmp_path / f"events.{extension}"
    frame = pd.DataFrame({"event": [1, 2, 3]})
    if extension == "parquet":
        frame.to_parquet(path, index=False)
    else:
        frame.to_csv(path, index=False)
    if extension != "csv":
        monkeypatch.setattr("noweda.large._COUNT_BYTES_PER_THREAD", 1)
    monkeypatch.setattr("noweda.large.os.cpu_count", lambda: 8)
    data = eda.read_eda(path, mode="large")
    counts = _observe_counts(data, monkeypatch)
    assert data.row_count == 3
    assert counts == [1]


def test_editing_the_returned_column_list_does_not_change_the_dataset(tmp_path):
    path = tmp_path / "data.csv"
    _write_csv(path)
    data = eda.read(path, mode="large")
    names = data.columns

    names.remove("customer_id")
    names.append("made_up")
    names.reverse()

    assert data.columns == ["customer_id", "amount", "churned"]
    assert data.shape == (12, 3)
    assert list(data.head().columns) == data.columns
    assert data.report_eda()["large_mode"]["columns"] == 3


def test_large_report_marks_sampled_results(tmp_path, capsys):
    path = tmp_path / "data.csv"
    _write_csv(path)

    report = eda.read(path, mode="large", chunksize=5).eda.report()

    assert "sample-based" in capsys.readouterr().out
    assert report["large_mode"] == {
        "source": str(path),
        "rows": 12,
        "columns": 3,
        "sample_rows": 5,
        "result_scope": "sample-based except dataset dimensions",
    }


def test_large_mode_rejects_unsupported_format_and_bad_chunksize(tmp_path):
    path = tmp_path / "data.xlsx"
    pd.DataFrame({"a": [1]}).to_excel(path, index=False)

    with pytest.raises(ValueError, match="Large mode supports"):
        eda.read(path, mode="large")
    _write_csv(path.with_suffix(".csv"))
    with pytest.raises(ValueError, match="positive integer"):
        eda.read(path.with_suffix(".csv"), mode="large", chunksize="10000")


def test_large_mode_supported_methods_are_clear(tmp_path):
    path = tmp_path / "data.csv"
    _write_csv(path)
    data = eda.read(path, mode="large")

    with pytest.raises(AttributeError, match="not available in large mode"):
        data.eda.insights()


def test_large_mode_uses_ten_thousand_rows_by_default(tmp_path, capsys):
    path = tmp_path / "data.csv"
    _write_csv(path, rows=10_001)

    data = eda.read(path, mode="large")
    data.ml_eda(target="churned")
    report = data.report_eda()

    assert capsys.readouterr().out.count("10,000 of 10,001 rows") == 2
    assert report["dimensions"]["rows"] == report["large_mode"]["sample_rows"] == 10_000


def test_small_mode_uses_all_rows_unless_sample_is_requested(capsys):
    frame = pd.DataFrame({"amount": range(20), "target": [0, 1] * 10})

    frame.eda.mlall(target="target")
    assert "sample-based results" not in capsys.readouterr().out

    frame.eda.mlall(target="target", sample=5)
    assert "5 of 20 rows" in capsys.readouterr().out


def test_ordered_file_sample_includes_later_rows_and_html_scope(tmp_path):
    from noweda.report.html import generate_html_report

    path = tmp_path / "ordered.csv"
    frame = pd.DataFrame({"_noweda_row": range(150), "label": [0] * 120 + [1] * 30})
    frame.to_csv(path, index=False)
    data = eda.read(path, mode="large", chunksize=100)
    assert list(data.head(5)["_noweda_row"]) == list(range(5))
    report = data.eda.report()
    assert 0 < report["results"]["stats"]["label"]["mean"] < 1
    fresh = eda.read(path, mode="large", chunksize=100)
    pd.testing.assert_frame_equal(data._sample(), fresh._sample())
    assert data._sample()["_noweda_row"].is_monotonic_increasing
    page = tmp_path / "report.html"
    generate_html_report(report, page)
    assert "sample of 100 of 150 rows" in page.read_text()


@pytest.mark.parametrize(("method", "arguments"), [
    ("statsall", ()), ("vizall", ()), ("mlall", ()),
    ("report", ()), ("profile_column", ("amount",)), ("compare", (None,)),
])
def test_large_sample_is_validated_before_analysis(tmp_path, method, arguments):
    path = tmp_path / "data.csv"
    _write_csv(path)
    data = eda.read(path, mode="large")
    for invalid in (False, -1, "10", 1.5):
        with pytest.raises(ValueError, match="sample must be a positive integer"):
            getattr(data.eda, method)(*arguments, sample=invalid)


def test_large_methods_share_the_loader_default_and_allow_an_override(tmp_path, monkeypatch, capsys):
    import matplotlib.pyplot as plt

    monkeypatch.setattr(plt, "show", lambda: None)
    path = tmp_path / "data.csv"
    _write_csv(path)
    data = eda.read(path, mode="large", chunksize=5)
    data.stats_eda()
    data.profile_column_eda("amount")
    report = data.report_eda()
    result = data.viz_eda(sample=None, target="churned", max_plots=1)
    plt.close(result["figures"][0])
    assert capsys.readouterr().out.count("5 of 12 rows") == 4
    assert report["large_mode"]["sample_rows"] == result["scope"]["sample_rows"] == 5
    assert result["scope"] == {"rows": 12, "sample_rows": 5, "sample_based": True}

    assert data.report_eda(sample=7)["dimensions"]["rows"] == 7
    data.profile_column_eda("amount", sample=7)
    data.compare_eda(eda.read(path, mode="large", chunksize=3), sample=7)
    output = capsys.readouterr().out
    assert output.count("7 of 12 rows") == 3
    assert "Second large dataset: analyzing 7 of 12 source rows." in output


def test_gzip_csv_works_in_small_large_and_chunked_modes(tmp_path):
    path = tmp_path / "events.CSV.GZ"
    expected = pd.DataFrame({"value": [1, 2, 3, 4], "label": ["a", "b", "c", "d"]})
    expected.to_csv(path, index=False, compression="gzip")

    pd.testing.assert_frame_equal(eda.read_eda(path), expected)
    assert eda.read_eda(path, mode="large").shape == expected.shape
    pd.testing.assert_frame_equal(eda.read_eda(path, mode="large").head(), expected, check_dtype=False)
    chunks = list(eda.read_chunked_eda(path, chunksize=3, concat=False))
    assert [len(chunk) for chunk in chunks] == [3, 1]
    pd.testing.assert_frame_equal(pd.concat(chunks, ignore_index=True), expected)


@pytest.mark.parametrize("rows", [2, 5])
def test_large_parquet_keeps_distinct_decimals_in_reports(tmp_path, rows):
    path = tmp_path / "amounts.parquet"
    amounts = [Decimal(f"1234567890123456.0{i}") for i in range(1, 6)]
    pd.DataFrame({"amount": amounts}).to_parquet(path, index=False)

    data = eda.read(path, mode="large", chunksize=rows)
    assert data.head(2)["amount"].tolist() == amounts[:2]
    report = data.report_eda()
    assert report["dimensions"]["rows"] == rows
    assert report["results"]["duplicates"]["duplicate_rows"] == 0
    assert report["results"]["duplicates"]["constant_columns"] == []
    assert set(data._sample()["amount"]).issubset(amounts)


def test_large_parquet_preserves_nullable_decimals_and_other_dtypes(tmp_path):
    path = tmp_path / "mixed.parquet"
    expected = pd.DataFrame({
        'unit "price"': [Decimal("-1234567890123456.01"), None],
        "units": pd.Series([2**60 + 1, None], dtype="Int64"),
        "discount": [None, Decimal("0.00000000000000000001")],
        "rate": [1.5, 2.5],
    })
    expected.to_parquet(path, index=False)

    data = eda.read(path, mode="large")
    pd.testing.assert_frame_equal(data.head(), expected)
    assert list(data.head(0).columns) == list(expected.columns)


@pytest.mark.parametrize("precision", [38, 39, 40, 76])
def test_decimal256_values_survive_preview_and_sampling(tmp_path, precision):
    import pyarrow as pa
    import pyarrow.parquet as pq

    whole = "9" * (precision - 2)
    amounts = [Decimal(f"{whole}.0{i}") for i in range(1, 7)]
    path = tmp_path / "wide.parquet"
    table = pa.table({
        "price": pa.array(amounts, type=pa.decimal256(precision, 2)),
        "units": range(len(amounts)),
    })
    pq.write_table(table, path, row_group_size=2)

    data = eda.read_eda(path, mode="large")
    assert data.head(2)["price"].tolist() == amounts[:2]
    assert data.shape == (6, 2)
    sample = data._sample(3)
    assert len(sample) == 3
    assert sample["price"].tolist() == [amounts[i] for i in sample["units"]]
    assert data.head(6)["price"].tolist() == amounts
    assert data.columns == ["price", "units"]
    assert data._sample(3).equals(sample)


def test_wide_decimal_alone_does_not_produce_false_duplicates(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "prices.parquet"
    prices = [Decimal("1234567890123456.01"), Decimal("1234567890123456.02")]
    pq.write_table(pa.table({"price": pa.array(prices, type=pa.decimal256(40, 2))}), path)

    data = eda.read_eda(path, mode="large")
    results = data.report_eda()["results"]
    assert results["stats"]["price"]["unique"] == 2
    assert results["duplicates"]["duplicate_rows"] == 0
    assert results["duplicates"]["constant_columns"] == []
