"""Directory names must not change a single file's columns or values."""

import pandas as pd
import pytest

import noweda


@pytest.mark.parametrize("extension", ["csv", "parquet"])
@pytest.mark.parametrize("column", ["year", "amount"])
def test_large_mode_preserves_file_in_partition_directory(tmp_path, extension, column):
    folder = tmp_path / "year=2024"
    folder.mkdir()
    path = folder / f"data.{extension}"
    frame = pd.DataFrame({column: [2014, 2015]})
    if extension == "csv":
        frame.to_csv(path, index=False)
    else:
        frame.to_parquet(path, index=False)

    data = noweda.read_eda(path, mode="large")
    assert data.shape == (2, 1)
    assert data.columns == [column]
    assert data.head()[column].tolist() == [2014, 2015]
    duplicates = data.report_eda()["results"]["duplicates"]
    assert duplicates["duplicate_rows"] == 0
    assert duplicates["constant_columns"] == []
