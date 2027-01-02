import numpy as np
import pandas as pd
import pytest

import noweda  # noqa: F401


@pytest.mark.parametrize("rows,duplicates,penalty", [
    (10, 0, 0), (20001, 1, -3), (10, 1, -3), (30009, 3001, -10),
])
def test_duplicate_thresholds(rows, duplicates, penalty):
    df = pd.DataFrame({"x": list(range(rows - duplicates)) + [0] * duplicates})
    report = df.report_eda()
    assert report["results"]["duplicates"]["duplicate_rows_pct"] == duplicates / rows
    rule = next(r for r in report["score_breakdown"] if r["rule"] == "duplicates")
    assert rule["contributions"]["data_quality"] == penalty


def test_flags_do_not_count_as_outliers_or_skew():
    df = pd.DataFrame({"flag": [0] * 90 + [1] * 10, "x": np.arange(100, dtype=float)})
    numeric = df.report_eda()
    boolean = df.astype({"flag": bool}).report_eda()
    assert numeric["scores"] == boolean["scores"]
    assert numeric["scores"]["data_quality"] == numeric["scores"]["model_readiness"] == 100
    assert "flag" not in numeric["results"]["outliers"]
    assert "skew" not in str(numeric["insights"]).lower()
    df.loc[0, "x"] = 10000
    assert df.report_eda()["results"]["outliers"]["x"] == 1


def test_percentage_denominators(capsys):
    df = pd.DataFrame({"label": ["a", "b", "b", None]})
    df.stats_eda()
    assert "66.7%" in capsys.readouterr().out
    df.profile_column_eda("label")
    assert "66.7% of observed values" in capsys.readouterr().out
    for values, expected in [([], "N/A"), ([np.nan], "100.0%"), ([1.], "0.0%")]:
        frame = pd.DataFrame({"x": pd.Series(values, dtype=float)})
        assert frame.missing_eda()["Missing_Data"].iloc[0] == expected
        assert frame.outliers_eda(format="percentage")["Outliers"].iloc[0] == ("0.0%" if values else "N/A")


def test_column_quality_with_equal_quartiles(capsys):
    df = pd.DataFrame({
        "price": [1, 2, 2, 2, 2, 2, 3],
        "constant": [2] * 7,
        "flag": [0] * 6 + [1],
    })
    assert df.summary_eda()["outliers"] == {"price": 2, "constant": 0}

    df.stats_eda()
    output = capsys.readouterr().out
    assert output.count("Outliers detected") == 1
    assert any("price" in line and "⚠ Check" in line and "Outliers detected (28.6%)" in line
               for line in output.splitlines())


def test_outliers_eda_small_percentage_is_not_zero():
    frame = pd.DataFrame({"x": [*range(2499), 100000]})
    assert frame.outliers_eda(format="percentage")["Outliers"].iloc[0] == "<0.1%"
