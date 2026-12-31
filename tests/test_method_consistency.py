"""Check that rendered charts, tables, reports and ML plans describe the same rows."""

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from noweda import read_eda


@pytest.fixture(autouse=True)
def close_figures(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    yield
    plt.close("all")


def test_nullable_classes_use_only_observed_labels(capsys):
    target = "renewed?"
    frame = pd.DataFrame({
        "amount ($)": pd.array([4, 9, 1, 3, None, 5, 4], dtype="Int64"),
        "member": pd.array([True, False, True, False, None, True, None], dtype="boolean"),
        target: pd.array(["yes", "yes", None, "yes", "no", "yes", "no"], dtype="string"),
        "fixed": 42,
    }, index=[0, 0, 0, 1, 1, 1, 1])
    original = frame.copy(deep=True)

    frame.stats_eda()
    assert "'member' is missing in 2 of 7 rows" in capsys.readouterr().out
    results = frame.report_eda()["results"]
    missing = frame.missing_eda(format="number").set_index("Column")["Missing_Data"]
    assert missing.to_dict() == {"amount ($)": 1, "member": 2, target: 1, "fixed": 0}
    for column, count in missing.items():
        assert results["missing"][column] == pytest.approx(count / len(frame))
        assert results["stats"][column]["count"] == len(frame) - count

    charts = frame.viz_eda(target=target, max_plots=1)
    plan = frame.ml_eda(target=target, plan=True)
    assert charts["problem_type"] == plan["problem_type"] == "classification"
    assert target not in plan["features"]
    assert results["duplicates"]["constant_columns"] == ["fixed"]
    assert "fixed" in charts["excluded_features"]
    assert charts["associations"] == plan["visual_diagnostics"]["associations"]
    assert {item["column"] for item in charts["associations"]} == {"amount ($)", "member"}

    axis = charts["figures"][0].axes[0]
    assert len(axis.get_xticklabels()) == len(axis.patches) == 2
    bars = {
        label.get_text(): bar.get_height()
        for label, bar in zip(axis.get_xticklabels(), axis.patches)
    }
    assert bars == {"yes": 4, "no": 2}
    assert bars == plan["target_summary"]["class_counts"] == charts["target_summary"]["class_counts"]
    assert sum(bars.values()) == results["stats"][target]["count"]
    assert plan["target_summary"]["missing"] == charts["target_summary"]["missing"] == 1
    assert plan["target_summary"]["label_coverage"] == pytest.approx(6 / 7)
    pd.testing.assert_frame_equal(frame, original)


def test_regression_histogram_matches_numeric_summary():
    frame = pd.DataFrame({
        "units": [8, 2, 8, 3, 3, 4, 6, 8],
        "price": pd.array([1.5, 1.7, 2.1, None, 4.3, 6.9, 8.0, 11.0], dtype="Float64"),
    })
    report = frame.report_eda()
    table = frame.stats_table_eda().set_index("Column")
    charts = frame.viz_eda(target="price", max_plots=1)
    plan = frame.ml_eda(target="price", plan=True)

    assert charts["problem_type"] == plan["problem_type"] == "regression"
    assert plan["target_summary"]["usable_observations"] == 7
    stats = report["results"]["stats"]["price"]
    for field, expected in (("mean", 35.5 / 7), ("median", 4.3)):
        assert stats[field] == pytest.approx(expected)
        assert table.loc["price", field] == pytest.approx(expected)
        assert charts["target_summary"][field] == pytest.approx(expected)
        assert plan["visual_diagnostics"]["target_summary"][field] == pytest.approx(expected)
    axis = charts["figures"][0].axes[0]
    assert sum(bar.get_height() for bar in axis.patches) == stats["count"] == 7
    median, = (line for line in axis.lines if line.get_label() == "median")
    assert list(median.get_xdata()) == pytest.approx([4.3, 4.3])


def test_large_methods_use_the_same_sample_after_a_full_report(tmp_path):
    path = tmp_path / "events.csv"
    pd.DataFrame({"units": range(12), "event": [0, 1] * 6}).to_csv(path, index=False)
    # Any seven rows must contain both classes and differ from the full 50% split.
    dataset = read_eda(path, mode="large", chunksize=7)
    charts = dataset.viz_eda(target="event", max_plots=1)
    full = dataset.report_eda(sample=12)
    plan = dataset.ml_eda(target="event", plan=True)
    report = dataset.report_eda()

    assert full["results"]["stats"]["event"]["mean"] == 0.5
    assert full["large_mode"]["result_scope"] == "full dataset"
    assert charts["scope"] == {"rows": 12, "sample_rows": 7, "sample_based": True}
    assert report["large_mode"]["rows"] == 12
    assert report["dimensions"]["rows"] == plan["target_summary"]["observations"] == 7
    counts = charts["target_summary"]["class_counts"]
    assert counts == plan["target_summary"]["class_counts"]
    assert report["results"]["stats"]["event"]["mean"] == pytest.approx(counts["1"] / 7)
