import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import noweda  # noqa: F401


@pytest.fixture(autouse=True)
def close_figures(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    yield
    plt.close("all")


def test_unused_levels():
    df = pd.DataFrame({"x": np.arange(100) * .11,
                       "outcome": pd.Categorical(["a", "b"] * 50, categories=list("abc"))})
    target = df.ml_eda(target="outcome", plan=True)["target_summary"]
    assert target["class_counts"] == {"a": 50, "b": 50}
    assert not target["imbalanced"] and target["readiness"] == "ready"
    assert df.ml_eda(plan=True)["assessment"]["target_candidates"][0]["readiness"] == "ready"
    df["outcome"] = df.outcome.cat.remove_unused_categories()
    assert df.ml_eda(target="outcome", plan=True)["target_summary"] == target
    df["outcome"] = pd.Categorical(["a"] * 99 + ["b"], categories=list("abc"))
    assert df.ml_eda(target="outcome", plan=True)["target_summary"]["imbalanced"]
    empty = pd.DataFrame({"x": pd.Categorical([None, None], categories=["a"])})
    assert "top_value" not in empty.report_eda()["results"]["stats"]["x"]


@pytest.mark.parametrize("columns", [[np.nan, 0], [np.nan, "value"]])
def test_duplicates_with_missing_column_label(columns):
    df = pd.DataFrame([[1, 2], [1, 2], [3, 4]], columns=columns)
    original = df.copy(deep=True)
    control = df.set_axis(["first", "second"], axis=1)

    result = df.report_eda()["results"]["duplicates"]

    assert result == control.report_eda()["results"]["duplicates"]
    assert result == {"duplicate_rows": 1, "duplicate_rows_pct": 1 / 3, "constant_columns": []}
    pd.testing.assert_frame_equal(df, original)


def test_duplicate_detection_keeps_constant_missing_label():
    df = pd.DataFrame([[1, 2], [1, 2], [1, 4]], columns=[np.nan, 0])
    result = df.report_eda()["results"]["duplicates"]
    assert result["duplicate_rows"] == 1
    assert len(result["constant_columns"]) == 1
    assert pd.isna(result["constant_columns"][0])


def test_duplicate_column_labels_still_rejected():
    df = pd.DataFrame([[1, 2]], columns=["same", "same"])
    with pytest.raises(ValueError, match="unique column labels"):
        df.report_eda()


@pytest.mark.parametrize("dtype", [object, "category"])
def test_mixed_class_labels(dtype):
    df = pd.DataFrame({"x": np.arange(50) * .2, "outcome": pd.Series([1, "1"] * 25, dtype=dtype)})
    for call in (lambda: df.ml_eda(target="outcome", plan=True),
                 lambda: df.viz_eda(target="outcome"), lambda: df.ml_eda(plan=True)):
        with pytest.raises(ValueError, match="Normalize"):
            call()


@pytest.mark.parametrize("x", [[np.nan] * 50, [1] * 50, [np.nan] * 50 + [1, 2]])
def test_features_need_usable_labeled_pairs(x):
    df = pd.DataFrame({"x": x, "y": [0, 1] * 25 + [np.nan] * (len(x) - 50)})
    plan = df.ml_eda(target="y", plan=True)
    assert "Class-frequency baseline" in str(plan["recommendations"])
    assert "Skipped 'x'" in str(plan["warnings"])
    plots = df.viz_eda(target="y")
    assert "Target class distribution" in plots["plot_titles"]
    assert "x" in plots["excluded_features"]
    df["usable"] = np.arange(len(df)) * .2
    assert "usable" in df.viz_eda(target="y")["selected_features"]
