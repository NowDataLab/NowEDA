"""Compare what a user reads and analyzes from the same source in each mode."""

import pandas as pd
import pytest

from noweda import read_chunked_eda, read_eda


def test_header_only_file_has_no_observations(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("amount,year\n")
    for dataset in (read_eda(path), read_chunked_eda(path), read_eda(path, mode="large")):
        assert dataset.shape == (0, 2)
        assert list(dataset.columns) == ["amount", "year"]
        assert dataset.head().empty
        report = dataset.report_eda()
        assert report["dimensions"] == {"rows": 0, "columns": 2}
        assert report["results"]["stats"]["amount"]["count"] == 0
        assert pd.isna(report["results"]["missing"]["amount"])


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
