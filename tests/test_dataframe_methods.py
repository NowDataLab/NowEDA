import re
import subprocess
import sys
from textwrap import dedent

import numpy as np
import pandas as pd
import pytest

import noweda
from noweda import read_chunked_eda, read_eda


def test_import_adds_shortcuts_to_existing_and_new_dataframes():
    subprocess.run(
        [sys.executable, "-c", dedent("""
            import pandas as pd

            existing = pd.DataFrame({"value": [1, 2], "score": [7, 8]})
            pandas_compare = pd.DataFrame.compare
            assert not hasattr(existing, "stats_eda")

            import noweda
            import importlib

            shortcut = pd.DataFrame.stats_eda
            importlib.reload(noweda)
            assert pd.DataFrame.stats_eda is shortcut
            assert pd.DataFrame.compare is pandas_compare
            assert not hasattr(pd.DataFrame, "statsall")
            assert not hasattr(pd.DataFrame, "compare_datasets")
            assert existing.score_eda() == existing.eda.score()
            assert existing.score.tolist() == [7, 8]
            assert existing["score"].tolist() == [7, 8]
            assert existing.report_eda()["scores"] == existing.eda.report()["scores"]
            assert existing.copy().summary_eda()["missing"] == existing.eda.summary()["missing"]
        """)],
        check=True,
    )


def test_import_respects_an_existing_dataframe_method():
    subprocess.run(
        [sys.executable, "-c", dedent("""
            import warnings
            import pandas as pd

            def external_stats(self):
                return "another library"

            pd.DataFrame.stats_eda = external_stats
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                import noweda

            df = pd.DataFrame({"value": [1, 2]})
            assert df.stats_eda() == "another library"
            assert callable(df.eda.statsall)
            assert callable(df.ml_eda)
            assert any("existing DataFrame methods: stats_eda" in str(w.message) for w in captured)
        """)],
        check=True,
    )


def test_direct_methods_forward_arguments_and_print_comparison(capsys):
    df = pd.DataFrame({"amount": [1.5, 2.5, 3.5, 3.5], "outcome": ["no", "yes", "no", "no"]})
    df.stats_eda(sample=3)
    assert "sample-based" in capsys.readouterr().out
    assert df.ml_eda(target="outcome", plan=True)["problem_type"] == "classification"
    capsys.readouterr()
    df.compare_eda(df.drop_duplicates())
    assert "Repeated rows: 1 → 0" in capsys.readouterr().out


def test_loaders_use_direct_names_and_keep_existing_aliases(tmp_path):
    path = tmp_path / "amounts.csv"
    frame = pd.DataFrame({"amount": [4, 5, 6]})
    frame.to_csv(path, index=False)

    assert noweda.read is read_eda
    assert noweda.read_chunked is read_chunked_eda
    pd.testing.assert_frame_equal(read_eda(path), frame)
    pd.testing.assert_frame_equal(read_chunked_eda(path, chunksize=2), frame)
    assert [len(chunk) for chunk in read_chunked_eda(path, chunksize=2, concat=False)] == [2, 1]


def test_large_dataset_direct_methods_keep_the_sample_scope(tmp_path, capsys):
    path = tmp_path / "amounts.csv"
    pd.DataFrame({"amount": range(30)}).to_csv(path, index=False)
    data = read_eda(path, mode="large", chunksize=8)

    report = data.report_eda()
    assert report["large_mode"]["rows"] == 30
    assert report["large_mode"]["sample_rows"] == 8
    assert report["dimensions"]["rows"] == 8
    data.stats_eda(sample=5)
    assert "5 of 30" in capsys.readouterr().out


def test_direct_table_methods_match_the_published_accessor():
    df = pd.DataFrame({"value": [1.0, 2.0, 4.0, None], "label": ["yes", "no", "yes", "no"]})
    methods = {
        "scores_table_eda": "scores_df",
        "insights_table_eda": "insights_df",
        "stats_table_eda": "stats_df",
        "schema_eda": "schema_df",
        "missing_eda": "missing_df",
        "duplicates_eda": "duplicates_df",
        "correlation_eda": "correlation_df",
        "outliers_eda": "outliers_df",
        "pii_eda": "pii_df",
        "encoding_eda": "encoding_df",
    }
    for direct_name, accessor_name in methods.items():
        pd.testing.assert_frame_equal(getattr(df, direct_name)(), getattr(df.eda, accessor_name)())
    assert df.insights_eda() == df.eda.insights()
    report = df.refresh_eda()
    assert report["scores"] == df.report_eda()["scores"]


def test_missing_table_counts_do_not_lose_rows_to_float_rounding():
    df = pd.DataFrame({"amount": [None] * 29 + [1] * 71, "complete": range(100)})

    counts = df.missing_eda(format="number")
    assert counts["Missing_Data"].tolist() == [29, 0]
    assert df.missing_eda()["Missing_Data"].tolist() == ["29.0%", "0.0%"]


def test_nested_json_names_the_columns_and_leaves_the_data_intact(tmp_path, monkeypatch, capsys):
    from noweda.cli import main
    from noweda.core.engine import AutoEDAEngine
    from noweda.plugins import default_plugins

    path = tmp_path / "orders.json"
    path.write_text('[{"total": 12, "items": ["tea"], "details": {"channel": "web"}}]')
    df = read_eda(path)

    with pytest.raises(ValueError, match=r"'items', 'details'.*json_normalize.*explode"):
        df.stats_eda()
    with pytest.raises(ValueError, match=r"'items', 'details'"):
        AutoEDAEngine(default_plugins()).run_df(df)
    assert df["items"].iloc[0] == ["tea"]
    assert df[["total"]].report_eda()["dimensions"]["rows"] == 1

    monkeypatch.setattr(sys, "argv", ["noweda", str(path)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "nested or unhashable values in 'items', 'details'" in capsys.readouterr().err


def test_public_results_are_isolated_from_cached_report():
    df = pd.DataFrame({"amount": [1.0, 2.0, None], "region": ["north"] * 3})
    report = df.report_eda()
    scores = df.score_eda()
    report["scores"]["data_quality"] = -100
    report["results"]["duplicates"]["constant_columns"].clear()
    summary = df.summary_eda()
    summary["stats"]["amount"]["count"] = 100
    df.score_eda().clear()
    df.insights_eda().append("User note")
    df.refresh_eda()["results"]["missing"]["amount"] = 0

    again = df.report_eda()
    assert again["scores"] == scores
    assert again["results"]["duplicates"]["constant_columns"] == ["region"]
    assert again["results"]["stats"]["amount"]["count"] == 2
    assert again["results"]["missing"]["amount"] == 1 / 3
    assert "User note" not in again["insights"]


@pytest.mark.parametrize(("values", "message"), [
    (pd.Series([], dtype="string"), "No rows to profile."),
    (pd.Series([None, None], dtype="string"), "No observed values to profile."),
])
def test_profile_column_handles_no_observations(values, message, capsys):
    pd.DataFrame({"value": values}).profile_column_eda("value")

    assert message in capsys.readouterr().out


@pytest.mark.parametrize("dtype", ["bool", "boolean"])
def test_profile_column_reports_boolean_distribution(dtype, capsys):
    raw_values = [True, False, True, pd.NA] if dtype == "boolean" else [True, False, True]
    values = pd.Series(raw_values, dtype=dtype)
    pd.DataFrame({"flag": values}).profile_column_eda("flag")

    output = capsys.readouterr().out
    expected_missing = "Missing         : 1 (25.0%)" if dtype == "boolean" else "Missing         : 0 (0.0%)"
    assert expected_missing in output
    assert re.search(r"True\s*:\s*2\s*\(\s*66\.7%\)", output)
    assert re.search(r"False\s*:\s*1\s*\(\s*33\.3%\)", output)


@pytest.mark.parametrize(("values", "expected"), [
    ([True, True], [("True", 2, "100.0%"), ("False", 0, "0.0%")]),
    ([False, False], [("True", 0, "0.0%"), ("False", 2, "100.0%")]),
])
@pytest.mark.parametrize("dtype", ["bool", "boolean"])
def test_profile_column_reports_single_observed_boolean_level(dtype, values, expected, capsys):
    pd.DataFrame({"flag": pd.Series(values, dtype=dtype)}).profile_column_eda("flag")

    output = capsys.readouterr().out
    for value, count, percentage in expected:
        assert re.search(rf"{value}\s*:\s*{count}\s*\(\s*{re.escape(percentage)}\)", output)


def test_profile_column_handles_all_missing_nullable_boolean(capsys):
    pd.DataFrame({"flag": pd.Series([pd.NA, pd.NA], dtype="boolean")}).profile_column_eda("flag")

    output = capsys.readouterr().out
    assert "Missing         : 2 (100.0%)" in output
    assert "No observed values to profile." in output
    assert "Boolean Distribution:" not in output


def test_profile_column_handles_empty_boolean_dataframe(capsys):
    pd.DataFrame({"flag": pd.Series([], dtype="bool")}).profile_column_eda("flag")

    output = capsys.readouterr().out
    assert "No rows to profile." in output
    assert "Boolean Distribution:" not in output


def test_profile_column_preserves_summary_for_boolean_categories(capsys):
    flags = pd.Categorical([True, True, None], categories=[True, False])
    pd.DataFrame({"flag": flags}).profile_column_eda("flag")

    output = " ".join(capsys.readouterr().out.split())
    assert "Top Value : True" in output
    assert "Frequency : 2 (100.0% of observed values)" in output
    assert "False :" not in output


def test_profile_column_warns_about_high_cardinality(capsys):
    data = pd.DataFrame({"label": [f"category {index}" for index in range(51)]})
    data.profile_column_eda("label")
    output = capsys.readouterr().out
    assert "High Cardinality Warning" in output
    assert "51 unique values" in output


def test_profile_column_reports_low_skew_without_claiming_normality(capsys):
    pd.DataFrame({"value": [-10] * 20 + [10] * 20}).profile_column_eda("value")

    output = capsys.readouterr().out
    assert "low asymmetry" in output
    assert "normal" not in output.lower()


@pytest.mark.parametrize(("values", "suggests_log"), [
    ([-100] + [0] * 29, False),
    ([-5] * 29 + [100], False),
    ([1] * 29 + [100], True),
])
def test_profile_column_only_suggests_log_for_suitable_values(values, suggests_log, capsys):
    pd.DataFrame({"value": values}).profile_column_eda("value")

    assert ("log transform" in capsys.readouterr().out) is suggests_log


def test_missing_table_runs_without_building_a_full_report(monkeypatch):
    from noweda.core.engine import AutoEDAEngine

    def unexpected_analysis(*args, **kwargs):
        pytest.fail("The missing-value table triggered a full analysis")

    monkeypatch.setattr(AutoEDAEngine, "run_df", unexpected_analysis)
    frame = pd.DataFrame({"a": [1, None, None], "b": [1, 2, 3]})

    assert frame.missing_eda().to_dict("list") == {
        "Column": ["a", "b"], "Missing_Data": ["66.7%", "0.0%"],
    }
    assert frame.missing_eda(format="number")["Missing_Data"].tolist() == [2, 0]
    frame.loc[1, "a"] = 10
    assert frame.missing_eda(format="number")["Missing_Data"].tolist() == [1, 0]


@pytest.mark.parametrize("method", ["missing_eda", "outliers_eda"])
@pytest.mark.parametrize("name", ["percent", "Percentage", "", None, pd.NA, np.array(["number"])])
def test_unknown_display_format_names_both_options(method, name):
    frame = pd.DataFrame({"amount": [1, 2, 3, 4, None, 100]})
    with pytest.raises(ValueError, match="'number' or 'percentage'"):
        getattr(frame, method)(format=name)


def test_display_formats_and_their_defaults():
    frame = pd.DataFrame({"amount": [1, 2, 3, 4, None, 100]})
    for method, column in (("missing_eda", "Missing_Data"), ("outliers_eda", "Outliers")):
        table = getattr(frame, method)
        assert table(format="number")[column].tolist() == [1]
        assert table(format="percentage")[column].tolist() == ["16.7%"]
    assert frame.missing_eda()["Missing_Data"].tolist() == ["16.7%"]
    assert frame.outliers_eda()["Outliers"].tolist() == [1]


@pytest.mark.parametrize("labels", [
    ["total", "qty", "note"],
    [("orders", "total"), ("sales", "qty"), ("sales", "note")],
    [0, ("sales", "qty"), "note"],
])
def test_column_tables_share_one_column_field(labels):
    frame = pd.DataFrame({0: [1, 2], 1: [2, 3], 2: ["a", None]})
    frame.columns = pd.Index(labels, tupleize_cols=all(isinstance(label, tuple) for label in labels))

    schema, stats, missing = frame.schema_eda(), frame.stats_table_eda(), frame.missing_eda()

    for table in (schema, stats, missing):
        assert list(table["Column"]) == labels
        assert list(table.index) == [0, 1, 2]
        assert table.columns[0] == "Column"
    joined = missing.merge(schema, on="Column").merge(stats, on="Column")
    assert list(joined["Column"]) == labels
    assert list(joined["Missing_Data"]) == ["0.0%", "0.0%", "50.0%"]
    assert list(joined["mean"][:2]) == [1.5, 2.5]
