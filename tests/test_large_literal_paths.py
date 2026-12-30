"""Large mode must always read the single local file named by the caller."""

import os

import pandas as pd
import pytest

import noweda


@pytest.mark.parametrize("extension", ["csv", "parquet"])
def test_literal_path_with_matching_sibling(tmp_path, extension):
    folder = tmp_path / "owner's [data]"
    folder.mkdir()
    other = tmp_path / "owner's d"
    other.mkdir()
    path = folder / f"item[1].{extension}"
    for file, values in [
        (path, [17, 18, 19]),
        (folder / f"item1.{extension}", [5, 9]),
        (other / f"item1.{extension}", [7]),
    ]:
        frame = pd.DataFrame({"value": values})
        if extension == "csv":
            frame.to_csv(file, index=False)
        else:
            frame.to_parquet(file, index=False)

    data = noweda.read_eda(path, mode="large", chunksize=2)
    assert data.shape == (3, 1)
    assert data.head()["value"].tolist() == [17, 18, 19]
    sample = data._sample()
    assert len(sample) == 2
    assert set(sample["value"]).issubset({17, 18, 19})
    assert data.report_eda()["large_mode"]["source"] == str(path)


@pytest.mark.parametrize("name", ["item[1]", "item[", "item*", "item?"])
def test_literal_csv_filename(tmp_path, name):
    if os.name == "nt" and ("*" in name or "?" in name):
        pytest.skip("Windows file names cannot contain wildcards")
    path = tmp_path / (name + ".csv")
    path.write_text("value\n17\n", encoding="utf-8")
    (tmp_path / "item1.csv").write_text("value\n5\n9\n", encoding="utf-8")

    data = noweda.read_eda(path, mode="large")
    assert data.head()["value"].tolist() == [17]
