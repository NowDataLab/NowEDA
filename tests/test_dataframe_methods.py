import subprocess
import sys
from textwrap import dedent

import pandas as pd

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
            assert existing.report_eda() is existing.eda.report()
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
    assert report is df.report_eda()


def test_missing_table_counts_do_not_lose_rows_to_float_rounding():
    df = pd.DataFrame({"amount": [None] * 29 + [1] * 71, "complete": range(100)})

    counts = df.missing_eda(format="number")
    assert counts["Missing_Data"].tolist() == [29, 0]
    assert df.missing_eda()["Missing_Data"].tolist() == ["29.0%", "0.0%"]
