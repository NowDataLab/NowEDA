"""Regression coverage for the 0.1.3 release."""
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from lxml import html as lxml_html

import noweda
from noweda.ml_recommendations import _profile
from noweda.ml_utils import cardinality_warning, cramers_v, rare_category_detection
from noweda.plugins import PIIDetectorPlugin, SchemaPlugin, EncodingDetectionPlugin
from noweda.report.html import generate_html_report


@pytest.mark.parametrize("values, direction, suggest_log", [
    ([100] + [0] * 9, "right", False),
    ([100] + [-1] * 9, "right", False),
    ([100] + [1] * 9, "right", True),
    ([1] + [100] * 9, "left", False),
])
def test_skew_insight_only_suggests_log_for_positive_right_skew(values, direction, suggest_log):
    insights = pd.DataFrame({"net": values}).insights_eda()
    [message] = [text for text in insights if f"heavily {direction}-skewed" in text]
    assert ("log" in message.lower()) == suggest_log


def test_skew_insight_skips_binary_indicator():
    insights = pd.DataFrame({"flag": [1] + [0] * 9}).insights_eda()
    assert not any("skewed" in text for text in insights)


def test_compare_explains_changes_without_revealing_contact_values(capsys):
    before = pd.DataFrame({
        "transactions": [10.0, 20.0, 30.0, 40.0] * 2,
        "satisfaction": [3.0, 5.0, 3.0, 5.0] * 2,
        "subscribed": [True, False] * 4,
        "email": ["private@example.com"] * 8,
    })
    after = before.copy()
    after["transactions"] += 20
    after.loc[:1, "satisfaction"] = np.nan
    after.loc[0, "subscribed"] = False
    after.loc[0, "email"] = None

    assert before.eda.compare(after) is None
    output = capsys.readouterr().out
    assert "satisfaction: 0.0% (0 rows) → 25.0% (2 rows)" in output
    assert "transactions: mean 25 → 45" in output
    assert "Largest Category Share Changes" in output
    assert "email (email matches): 8 → 7" in output
    assert "private@example.com" not in output


def test_compare_accepts_dataframe_subclasses_in_either_order(capsys):
    class Orders(pd.DataFrame):
        pass

    orders = Orders({"n": [1, 2]})
    frame = pd.DataFrame({"n": [1, 2]})
    for left, right in [(orders, frame), (frame, orders)]:
        left.compare_eda(right)
        assert "Dataset Comparison" in capsys.readouterr().out

    orders.compare_eda([1, 2])
    assert "other_df must be a pandas DataFrame" in capsys.readouterr().out


@pytest.mark.parametrize("before, after, expected", [
    (0, 3, "+3 (N/A)"),
    (3, 0, "-3 (-100.0%)"),
    (2, 3, "+1 (+50.0%)"),
])
def test_compare_row_change_uses_the_starting_count(before, after, expected, capsys):
    orders = pd.DataFrame({"amount": [8, 12, 19]})
    orders.iloc[:before].compare_eda(orders.iloc[:after])
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize("dtype, low", [
    ("int64", 2**53),
    ("Int64", -(2**53) - 1),
    ("uint64", 2**64 - 2),
])
def test_integer_range_survives_report_and_exports(dtype, low, tmp_path):
    import json
    from noweda.report.json import generate_json_report

    frame = pd.DataFrame({"amount": pd.Series([low, low + 1], dtype=dtype)})
    report = frame.report_eda()
    path = tmp_path / "range.json"
    generate_json_report(report, path)
    for result in (report, json.loads(path.read_text())):
        stats = result["results"]["stats"]["amount"]
        assert (stats["min"], stats["max"]) == (low, low + 1)
        assert stats["max"] - stats["min"] == 1

    page = tmp_path / "range.html"
    generate_html_report(report, page)
    html = page.read_text()
    assert "Constant value" not in html
    assert f"Min {low:,}" in html
    assert f"Max {low + 1:,}" in html
    assert 'class="range-plot"' not in html


def test_large_integer_endpoints_in_printed_statistics(capsys):
    frame = pd.DataFrame({"amount": [2**53, 2**53 + 1]})
    frame.stats_eda()
    stats = capsys.readouterr().out.split("Descriptive Statistics")[1].split("Insights")[0]
    frame.profile_column_eda("amount")
    profile = capsys.readouterr().out
    for text in (stats, profile):
        assert str(2**53) in text and str(2**53 + 1) in text


def test_constant_and_missing_integer_ranges(tmp_path):
    value = 2**53 + 1
    frame = pd.DataFrame({
        "constant": pd.Series([value, value, None], dtype="Int64"),
        "empty": pd.Series([None] * 3, dtype="Int64"),
    })
    report = frame.report_eda()
    assert pd.isna(report["results"]["stats"]["empty"]["min"])
    path = tmp_path / "constant.html"
    generate_html_report(report, path)
    assert f"Constant value {value:,}" in path.read_text()


def test_html_shows_priority_findings_dimensions_and_aggregate_distributions(tmp_path):
    df = pd.DataFrame({
        "amount <USD>": [1.0, 2.0, 3.0, None],
        "constant": [42.0] * 4,
        "home_phone": [2025550124, 2025550125, 2025550126, 2025550127],
    })
    report = df.eda.report()
    assert report["dimensions"] == {"rows": 4, "columns": 3}
    path = tmp_path / "review.html"
    generate_html_report(report, path)
    html = path.read_text()
    assert "4 rows and 3 columns analyzed" in html
    assert html.index('id="findings"') < html.index('id="scores"')
    assert "missing in 1 of 4 rows (25.0%)" in html
    assert "Numeric Distributions" in html
    assert "amount &lt;USD&gt;" in html
    assert "Constant value 42" in html
    assert "2025550124" not in html
    page = lxml_html.fromstring(html)
    assert not page.xpath("//script")
    assert not page.xpath("//details[@open]")
    assert not page.xpath("//details//details")
    checks = page.get_element_by_id("report-details")
    assert checks.xpath("./div/details[@id='numeric']//table")
    assert checks.xpath("./div/details[@id='scores']//table[1]//th[@scope='row']/text()") == [
        "Data quality", "Risk score", "Model readiness",
    ]
    assert page.xpath("//details[@id='insights']//li")


def test_quick_start_keeps_small_sample_correlation_out_of_findings(capsys):
    orders = pd.DataFrame({
        "order_id": [101, 102, 102, 103],
        "total": [18.0, 25.0, 25.0, None],
        "channel": ["web", "store", "store", "web"],
    })

    assert orders.correlation_eda().loc["order_id", "total"] == pytest.approx(1.0)
    assert all("correlation" not in insight.lower() for insight in orders.insights_eda())
    orders.stats_eda()
    output = capsys.readouterr().out
    assert "1 repeated row" in output
    assert "'total' is missing in 1 of 4 rows" in output
    assert "order_id ↔ total" not in output and "One may be redundant" not in output


def test_html_ranges_tell_close_values_apart(tmp_path):
    report = pd.DataFrame({
        "close": [1_000_000.0, 1_000_001.0, 1_000_002.0],
        "whole": [1_000_000, 1_000_001, 1_000_002],
        "short": [1.0, 2.0, 4.0],
        "equal": [1 / 3, 1 / 3, 9.0],
    }).report_eda()
    before = repr(report)
    path = tmp_path / "range.html"

    generate_html_report(report, path)

    rows = {row[0].text_content(): [cell.text_content() for cell in row[2:]]
            for row in lxml_html.parse(str(path)).xpath("//details[@id='numeric']//tbody/tr")}
    assert rows["close"] == ["1,000,000.5", "1,000,001", "1,000,001.5", "Min 1,000,000Max 1,000,002"]
    assert rows["whole"] == rows["close"]
    assert rows["short"] == ["1.5", "2", "3", "Min 1Max 4"]
    assert rows["equal"] == ["0.33333", "0.33333", "4.6667", "Min 0.33333Max 9"]
    assert repr(report) == before


def test_correlation_findings_check_column_roles_and_finite_paired_rows(capsys):
    values = np.repeat(np.arange(10, dtype=float), 2)
    df = pd.DataFrame({
        "order_id": values.astype(int) + 100,
        "row_number": np.arange(20),
        "amount": values * 10,
        "balance": values * -2,
        "sparse_amount": pd.array([*values[:9], np.inf, *([None] * 10)], dtype="Float64"),
    })

    report = df.report_eda()
    assert report["results"]["correlation"]["sparse_amount"]["amount"] == pytest.approx(1.0)
    correlations = [insight for insight in report["insights"] if "correlation" in insight]
    assert correlations == ["Very strong correlation (-1.00) between 'amount' and 'balance'."]
    df.stats_eda()
    assert "1 strong pair(s): amount ↔ balance (-1.00)" in capsys.readouterr().out


def test_duration_correlations_exclude_nat_from_values_and_pair_count(capsys):
    df = pd.DataFrame({
        "duration": pd.to_timedelta([None, *range(1, 11)], unit="h"),
        "value": [999.0, *range(1, 11)],
        "elapsed": pd.to_timedelta([*range(10), None], unit="m"),
    })
    original = df.copy()

    matrix = df.correlation_eda()
    assert matrix.loc["duration", "value"] == pytest.approx(1.0)
    # Both durations have ten observations, but only nine overlap.
    assert matrix.loc["duration", "elapsed"] == pytest.approx(1.0)
    assert matrix.loc["elapsed", "value"] == pytest.approx(
        np.corrcoef(range(10), df["value"].iloc[:10])[0, 1]
    )
    correlations = [insight for insight in df.insights_eda() if "correlation" in insight]
    assert correlations == ["Very strong correlation (1.00) between 'duration' and 'value'."]
    df.stats_eda()
    assert "1 strong pair(s): duration ↔ value (1.00)" in capsys.readouterr().out
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("dtype", ["object", "string", "category"])
def test_text_dtypes_detect_pii_and_profile_categories(dtype):
    df = pd.DataFrame({"email": pd.Series(["a@example.com", "b@example.org", None], dtype=dtype)})
    assert PIIDetectorPlugin().run(df)["email"]["email"] == 2
    assert SchemaPlugin().run(df)["email"]["role"] != "unknown"
    assert df.eda.summary()["stats"]["email"]["top_freq"] == 1


def test_inferred_strings_detected():
    df = pd.DataFrame({"email": ["a@example.com", "b@example.org"]})
    assert df.eda.pii_df()["Count"].tolist() == [2]


def test_cli_uses_color_only_in_a_terminal(tmp_path, monkeypatch):
    import io
    import re

    from noweda import cli

    class Stream(io.StringIO):
        def __init__(self, terminal):
            super().__init__()
            self.terminal = terminal

        def isatty(self):
            return self.terminal

    path = tmp_path / "amounts.csv"
    path.write_text("amount,note\n1,a\n1,\n1,b\n900,c\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["noweda", str(path)])
    outputs = []
    # The plain run in the middle must not change the one after it.
    for terminal in (True, False, True):
        stream = Stream(terminal)
        monkeypatch.setattr(sys, "stdout", stream)
        cli.main()
        outputs.append(stream.getvalue())

    colored, plain, again = outputs
    assert "\033[1m" in colored and "\033[33m" in colored
    assert again == colored
    assert "\033" not in plain
    assert "Data Quality" in plain and "Numeric Statistics" in plain
    assert plain.split() == re.sub(r"\033\[\d+m", "", colored).split()


@pytest.mark.parametrize("dtype", ["string", "category"])
def test_encoded_extension_strings(dtype):
    df = pd.DataFrame({"encoded": pd.Series(["aGVsbG8gd29ybGQ="] * 10, dtype=dtype)})
    assert EncodingDetectionPlugin().run(df) == {"encoded": "possible_base64"}


def test_empty_text_is_not_datetime():
    df = pd.DataFrame({"empty": pd.Series([None] * 3, dtype=object)})
    assert SchemaPlugin().run(df)["empty"]["role"] != "datetime"


def test_cached_report_refreshes_after_value_schema_and_dtype_changes():
    df = pd.DataFrame({"a": [1., 2., 3.]})
    report = df.eda.report()
    assert df.eda.report()["scores"] == report["scores"]
    df.loc[0, "a"] = np.nan
    assert df.eda.summary()["missing"]["a"] == pytest.approx(1 / 3)
    df.rename(columns={"a": "renamed"}, inplace=True)
    assert "renamed" in df.eda.summary()["schema"]
    df["renamed"] = df["renamed"].astype("Float64")
    assert df.eda.summary()["schema"]["renamed"]["dtype"] == "Float64"
    cached = df.eda._report
    df.eda.refresh()
    assert df.eda._report is not cached


@pytest.mark.parametrize("dtype", ["Int64", "Float64"])
@pytest.mark.parametrize("values", [[None, None], [1, None]])
def test_nullable_statistics_are_unavailable_without_crashing(dtype, values):
    df = pd.DataFrame({"a": pd.Series(values, dtype=dtype)})
    report = df.eda.report()
    assert np.isnan(report["results"]["stats"]["a"]["std"])
    assert 0 <= report["scores"]["data_quality"] <= 100


@pytest.mark.parametrize("x,y,expected", [
    (["a", "a", "b", "b"], ["c", "d", "c", "d"], 0),
    (["a", "a", "b", "b"], ["c", "c", "d", "d"], 1),
    (["a", None, "b", "b"], ["c", "c", "d", None], 1),
])
def test_cramers_v_known_associations(x, y, expected):
    # Repeated index labels must not multiply observations.
    assert cramers_v(pd.Series(x, index=[0] * 4), pd.Series(y, index=[0] * 4)) == pytest.approx(expected)


def test_cramers_v_matches_chi_squared_reference():
    from scipy.stats import chi2_contingency
    x = pd.Series(list("aaabbbcccc"))
    y = pd.Series(list("xyyxyyxyxy"))
    table = pd.crosstab(x, y)
    chi2 = chi2_contingency(table, correction=False)[0]
    assert cramers_v(x, y) == pytest.approx(np.sqrt(chi2 / (len(x) * (min(table.shape) - 1))))


def test_cramers_v_degenerate_is_unavailable():
    assert np.isnan(cramers_v(["a", "a"], ["x", "y"]))
    assert np.isnan(cramers_v([], []))
    with pytest.raises(ValueError, match="paired"):
        cramers_v([1], [1, 2])


def test_balanced_multiclass_and_untargeted_features_not_imbalanced():
    df = pd.DataFrame({"label": list("abcd") * 25, "feature": ["a"] * 99 + ["b"]})
    assert not _profile(df, {}, {}, {}, {}, target="label")["has_imbalance"]
    assert not _profile(df, {}, {}, {}, {})["has_imbalance"]


def test_numeric_class_target_detected_and_excluded_from_features():
    df = pd.DataFrame({"label": [0] * 90 + [1] * 10, "feature": range(100)})
    profile = _profile(df, {}, {}, {}, {}, target="label")
    assert profile["imbalanced_cols"] == {"label": .9}
    assert profile["numeric_cols"] == ["feature"]
    with pytest.raises(ValueError, match="Target"):
        df.eda.mlall(target="absent")


def test_jsonl_defaults_and_chunk_validation(tmp_path):
    path = tmp_path / "rows.JSONL"
    path.write_text('{"a":1}\n{"a":2}\n')
    assert noweda.read(path)["a"].tolist() == [1, 2]
    assert [len(c) for c in noweda.read_chunked(path, chunksize=1, concat=False)] == [1, 1]
    for size in [0, -1, True, 1.5]:
        with pytest.raises(ValueError, match="positive integer"):
            noweda.read_chunked(path, chunksize=size)


def test_csv_reader_preserves_leading_zeros_in_selected_columns(tmp_path):
    path = tmp_path / "rows.csv"
    path.write_text("id,other\n001,x\n002,y\n")
    assert noweda.read(path, dtype={"id": str}, usecols=["id"])["id"].tolist() == ["001", "002"]


def test_categorical_heatmap_preserves_associations(monkeypatch):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    matrices = []
    def capture():
        for ax in plt.gcf().axes:
            if ax.get_title() == "Categorical Association (Cramér's V)":
                matrices.append(np.asarray(ax.images[0].get_array()))
    monkeypatch.setattr(plt, "show", capture)
    df = pd.DataFrame({"first": list("aabb") * 20, "second": list("xxyy") * 20})
    try:
        df.eda.vizall()
        assert len(matrices) == 1
        assert matrices[0][0, 1] == pytest.approx(1)
    finally:
        plt.close("all")


def test_aliases_share_cache_but_copies_do_not():
    df = pd.DataFrame({"a": [1., 2., 3.]})
    df.eda.report()
    assert df.noweda._report is df.eda._report
    copied = df.copy()
    assert copied.eda._report is None
    copied.loc[0, "a"] = np.nan
    assert copied.eda.summary()["missing"]["a"] > 0
    assert df.eda.summary()["missing"]["a"] == 0


def test_wide_schema_rename_invalidates_cache():
    df = pd.DataFrame(np.ones((2, 100)), columns=[f"col{i}" for i in range(100)])
    df.eda.report()
    df.rename(columns={"col50": "renamed"}, inplace=True)
    assert "renamed" in df.eda.summary()["schema"]


def test_printed_nullable_report(capsys):
    df = pd.DataFrame({"a": pd.Series([1, None], dtype="Int64")})
    df.eda.statsall()
    output = capsys.readouterr().out
    assert "Full Statistical Report" in output
    assert "out of 100" in output
    assert "Temporal Data Analysis" in output
    assert "No datetime columns detected." in output
    assert "Plugin Summary" in output
    assert "ML Preprocessing Recommendations" in output
    assert "Multicollinearity Assessment" in output
    assert "Scaling Recommendation" in output
    assert "Transformation Suggestions" in output
    assert "Feature Review" in output
    assert "Rare Categories" in output
    assert "Missing Data Strategy" in output


@pytest.mark.parametrize("values, dtype, count, missing", [
    ([0., np.inf, 2., -np.inf], "float64", 2, 0),
    ([1., np.inf, None], "Float64", 1, 1),
    ([-np.inf, 2.], "float64", 1, 0),
])
def test_infinities_are_flagged_separately_from_nulls(values, dtype, count, missing, capsys, tmp_path):
    frame = pd.DataFrame({"amount": pd.Series(values, dtype=dtype)})
    before = frame.copy(deep=True)
    frame.stats_eda()
    review = capsys.readouterr().out.split("Column Quality Summary")[1].split("Temporal Data Analysis")[0]
    assert "amount" in review and "Good" not in review
    assert f"{count} infinite value" in review
    report = frame.report_eda()
    assert report["results"]["stats"]["amount"]["infinite"] == count
    assert report["results"]["stats"]["amount"]["missing"] == missing
    assert report["results"]["missing"]["amount"] == pytest.approx(missing / len(frame))
    assert any("amount" in msg and f"{count} infinite value" in msg for msg in frame.insights_eda())
    assert all("looks clean" not in msg for msg in frame.insights_eda())
    path = tmp_path / "review.html"
    generate_html_report(report, path)
    page = lxml_html.parse(str(path))
    assert f"{count} infinite value" in page.xpath("string(//*[@id='findings'])")
    pd.testing.assert_frame_equal(frame, before)


@pytest.mark.parametrize("dtype", ["float64", "Float32", "Float64"])
def test_undefined_skew_and_nulls_do_not_trigger_infinity_warnings(dtype, capsys):
    frame = pd.DataFrame({
        "finite": [1., 2.],
        "nullable": pd.Series([None, 4.], dtype=dtype),
    })
    frame.stats_eda()
    output = capsys.readouterr().out
    assert "infinite value" not in output
    assert "Good" in output.split("Column Quality Summary")[1].split("nullable")[0]
    assert all("infinite value" not in msg for msg in frame.insights_eda())
    assert "infinite" not in frame.report_eda()["results"]["stats"]["nullable"]


@pytest.mark.parametrize("dtype", ["int8", "Int8", "int64"])
@pytest.mark.filterwarnings("error:overflow encountered:RuntimeWarning")
def test_integer_scaling_uses_full_range(dtype, capsys):
    from noweda.ml_utils import get_scaling_recommendation

    values = pd.Series([-100, -50, 0, 50, 100], dtype=dtype)
    frame = pd.DataFrame({"temperature": values})
    frame.stats_eda()
    output = capsys.readouterr().out
    assert "Scaling Recommended" in output
    assert "temperature" in output.split("Scaling Recommended", 1)[1]
    assert get_scaling_recommendation(values.iloc[1:-1]) == "optional"
    pd.testing.assert_series_equal(frame["temperature"], values, check_names=False)


def test_statsall_lists_every_scaling_recommendation(capsys):
    df = pd.DataFrame({
        "feature_{}".format(index): np.linspace(0, 1_000, 20) + index
        for index in range(6)
    })

    df.eda.statsall()
    output = capsys.readouterr().out

    assert "Scaling Recommended" in output
    for index in range(6):
        assert "feature_{}".format(index) in output
    assert "and 1 more" not in output


def test_statsall_excludes_binary_indicators_from_generic_preprocessing(capsys):
    df = pd.DataFrame({
        "fraud_flag": [0, 1] * 20,
        "amount": np.linspace(0, 1_000, 40),
        "balance": np.linspace(50, 1_500, 40),
    })

    df.eda.statsall()
    output = capsys.readouterr().out
    scaling = output.split("Scaling Recommended", 1)[1].split(
        "Transformation Suggestions", 1
    )[0]

    assert "fraud_flag" not in scaling
    assert "amount" in scaling
    assert "balance" in scaling
    assert "Excluding binary indicators" in output


def test_statsall_excludes_repeated_numeric_ids_from_vif_and_scaling(capsys):
    numbers = np.repeat(np.arange(12), 2)
    orders = pd.DataFrame({
        "order_id": numbers * 1_000 + 100,
        "amount": numbers * 35.0 + 20,
        "channel": ["web", "store"] * 12,
    })

    orders.stats_eda()
    guide = capsys.readouterr().out.split("ML Preprocessing Recommendations", 1)[1]
    assert "preprocessing: order_id" in guide
    assert "need at least two eligible numeric columns" in guide
    assert "Multicollinearity Detected" not in guide
    assert "order_id" not in guide.split("Scaling Recommended", 1)[1]


def test_cli_exports_reports_with_legacy_stdout_encoding(tmp_path, monkeypatch):
    source = tmp_path / "客戶.csv"
    source.write_text("customer,total\n李,20\n陈,30\n", encoding="utf-8")
    html, json = tmp_path / "review.html", tmp_path / "review.json"
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")

    result = subprocess.run(
        [sys.executable, "-c", "from noweda.cli import main; main()", str(source),
         "--html", str(html), "--json", str(json)],
        check=True, capture_output=True, encoding="cp1252",
    )

    assert "HTML report saved to" in result.stdout
    assert "JSON report saved to" in result.stdout
    assert "2 rows and 2 columns analyzed" in html.read_text(encoding="utf-8")
    assert "李" in json.read_text(encoding="utf-8")


def test_compare_shows_different_numbers_for_changed_values(capsys):
    before = pd.DataFrame({
        "large": [1_000_001.0, 1_000_002.0, 1_000_003.0] * 1000,
        "small": [1.0, 2.0, 4.0] * 1000,
        "plan": ["a"] * 1500 + ["b"] * 1500,
    })
    after = before.assign(large=before["large"] + 1, small=before["small"] * 2)
    after.loc[0, "plan"] = "b"
    capsys.readouterr()

    before.compare_eda(after)

    output = capsys.readouterr().out
    for change in ("mean 1,000,002 → 1,000,003", "median 1,000,002 → 1,000,003",
                   "min 1,000,001 → 1,000,002", "max 1,000,003 → 1,000,004"):
        assert change in output
    assert "mean 2.33333 → 4.66667" in output
    assert "plan ('a'): 50.00% → 49.97%" in output


def test_feature_review_uses_schema_and_pii_roles(capsys):
    size = 240
    df = pd.DataFrame({
        "customer_id": np.arange(size),
        "email": ["person{}@example.com".format(index) for index in range(size)],
        "account_balance": np.linspace(10.0, 500.0, size),
        "signup_date": pd.date_range("2025-01-01", periods=size).astype(str),
        "notes": ["unique note {}".format(index % 120) for index in range(size)],
    })

    df.eda.statsall()
    output = capsys.readouterr().out
    review = output.split("Feature Review", 1)[1].split("Missing Data Strategy", 1)[0]

    assert "likely identifier" in review
    assert "PII (email)" in review
    assert "temporal field" in review
    assert "high-cardinality text" in review
    assert "account_balance" not in review
    assert "target encoding or dropping" not in output
    assert "Rare Categories Detected" not in output


def test_role_aware_cardinality_helpers_skip_numeric_and_text_rare_values():
    numeric = pd.Series(np.linspace(0.0, 1.0, 120))
    text = pd.Series(["note {}".format(index) for index in range(120)])

    assert cardinality_warning(numeric, role="numeric") is None
    assert "high-cardinality text" in cardinality_warning(text, role="text")
    assert rare_category_detection(text, role="text") == {}


def test_feature_review_roles_are_reported_on_small_datasets(capsys):
    size = 24
    df = pd.DataFrame({
        "customer_id": np.arange(size),
        "email": ["person{}@example.com".format(index) for index in range(size)],
        "signup_date": pd.date_range("2025-01-01", periods=size).astype(str),
    })

    df.eda.statsall()
    output = capsys.readouterr().out
    review = output.split("Feature Review", 1)[1]

    assert "likely identifier" in review
    assert "PII (email)" in review
    assert "temporal field" in review


def test_unused_target_categories_do_not_create_imbalance():
    labels = pd.Categorical(list("abab"), categories=list("abc"))
    df = pd.DataFrame({"target": labels})
    assert not _profile(df, {}, {}, {}, {}, target="target")["has_imbalance"]


def test_heatmap_calculation_failure_is_visible_as_unavailable(monkeypatch):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import noweda.ml_utils as utils
    def unavailable(*args):
        raise ValueError("Cannot calculate association")
    monkeypatch.setattr(utils, "cramers_v", unavailable)
    labels = []
    def capture():
        for ax in plt.gcf().axes:
            if ax.get_title() == "Categorical Association (Cramér's V)":
                labels.extend((text.get_text(), text.get_color()) for text in ax.texts)
    monkeypatch.setattr(plt, "show", capture)
    try:
        pd.DataFrame({"a": list("aabb") * 20, "b": list("xxyy") * 20}).eda.vizall()
        assert labels.count(("N/A", "white")) == 2
    finally:
        plt.close("all")


def test_html_missing_bars_keep_fractional_percentages(tmp_path):
    from noweda.report.html import generate_html_report

    rows = 200
    frame = pd.DataFrame({
        name: [None] * missing + list(range(rows - missing))
        for name, missing in {"half_percent": 1, "eighth": 25, "none": 0, "all": rows}.items()
    })
    path = tmp_path / "missing.html"
    generate_html_report(frame.report_eda(), str(path))
    html = path.read_text(encoding="utf-8")
    bars = {
        name: (text, float(width), color)
        for name, text, width, color in re.findall(
            r'<td>(\w+)</td><td class="number">([\d.]+%) .*?width:([\d.]+)%;background:var\(--(\w+)\)', html
        )
    }
    assert bars == {
        "half_percent": ("0.5%", 0.5, "warning"),
        "eighth": ("12.5%", 12.5, "warning"),
        "none": ("0.0%", 0.0, "warning"),
        "all": ("100.0%", 100.0, "alert"),
    }
