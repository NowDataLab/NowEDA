"""Compare what a user reads and analyzes from the same source in each mode."""

import pandas as pd
import pytest

from noweda import read_chunked_eda, read_eda


@pytest.mark.parametrize("suffix", [".csv", ".csv.gz", ".tsv", ".tab", ".txt"])
def test_numeric_headers_are_labels_in_every_reader(tmp_path, suffix):
    # Issue #177. DuckDB's header inference treated the years as observations.
    path = tmp_path / ("years" + suffix)
    expected = pd.DataFrame({"2022": [20, 30], "2023": [30, 40]})
    expected.to_csv(path, sep="\t" if suffix in (".tsv", ".tab") else ",", index=False)

    small = read_eda(path)
    chunked = read_chunked_eda(path, chunksize=1)
    large = read_eda(path, mode="large")

    pd.testing.assert_frame_equal(small, expected)
    pd.testing.assert_frame_equal(chunked, expected)
    assert large.columns == ["2022", "2023"]
    assert large.shape == (2, 2)
    pd.testing.assert_frame_equal(large.head(1), expected.head(1), check_dtype=False)
    for dataset in (small, chunked, large):
        report = dataset.report_eda()
        assert report["dimensions"] == {"rows": 2, "columns": 2}
        assert report["results"]["stats"]["2022"]["mean"] == 25


def test_headerless_input_preserves_first_row_with_explicit_header_none(tmp_path):
    path = tmp_path / "no-header.csv"
    path.write_text("20,30\n30,40\n")
    expected = pd.DataFrame([[20, 30], [30, 40]])
    pd.testing.assert_frame_equal(read_eda(path, header=None), expected)
    chunks = read_chunked_eda(path, header=None, chunksize=1, concat=False)
    pd.testing.assert_frame_equal(pd.concat(chunks, ignore_index=True), expected)
    with pytest.raises(ValueError, match="header"):
        read_eda(path, mode="large", header=None)


@pytest.mark.parametrize("columns", [["amount", "year"], ["2022", "2023"]])
def test_header_only_file_has_no_observations(tmp_path, columns):
    path = tmp_path / "empty.csv"
    path.write_text(",".join(columns) + "\n")
    for dataset in (read_eda(path), read_chunked_eda(path), read_eda(path, mode="large")):
        assert dataset.shape == (0, 2)
        assert list(dataset.columns) == columns
        assert dataset.head().empty
        report = dataset.report_eda()
        assert report["dimensions"] == {"rows": 0, "columns": 2}
        assert report["results"]["stats"][columns[0]]["count"] == 0
        assert pd.isna(report["results"]["missing"][columns[0]])


@pytest.mark.parametrize("suffix", [".csv", ".csv.gz", ".tsv", ".tab", ".txt"])
def test_quoted_fields_and_duplicates_survive_chunk_boundaries(tmp_path, suffix):
    path = tmp_path / f"café's orders{suffix}"
    expected = pd.DataFrame({
        'city, "area"': ["South, east", 'A "B"', 'A "B"', "Québec", "West"],
        "price (€)": [1.5, 2.5, 2.5, None, 5.5],
        "select": ["a", "b", "b", "c", "d"],
    })
    expected.to_csv(path, sep="\t" if suffix in (".tsv", ".tab") else ",", index=False)

    chunks = list(read_chunked_eda(path, chunksize=2, concat=False))
    assert [len(chunk) for chunk in chunks] == [2, 2, 1]
    streamed = pd.concat(chunks, ignore_index=True)
    large = read_eda(path, mode="large")
    for dataset in (read_eda(path), streamed, read_chunked_eda(path, chunksize=2), large):
        pd.testing.assert_frame_equal(dataset.head(len(expected)), expected, check_dtype=False)
        results = dataset.report_eda()["results"]
        assert results["duplicates"]["duplicate_rows"] == 1
        assert results["missing"]["price (€)"] == pytest.approx(1 / 5)
        assert results["stats"]["price (€)"]["mean"] == 3
