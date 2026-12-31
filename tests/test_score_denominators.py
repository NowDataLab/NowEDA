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


def _run(frame, *plugins):
    from noweda.core.engine import AutoEDAEngine

    return AutoEDAEngine(list(plugins)).run_df(frame)


def test_a_partial_run_does_not_call_the_data_clean():
    from noweda.plugins import MissingDataPlugin

    report = _run(pd.DataFrame({"email": ["sample@example.org"] * 2}), MissingDataPlugin())

    skipped = {row["rule"] for row in report["score_breakdown"] if row.get("evaluated") is False}
    assert skipped == {"duplicates", "outliers", "stats", "pii", "encoding", "schema"}
    assert report["scores"] == {"data_quality": 100, "risk": 0, "model_readiness": 100}
    assert report["insights"] == [
        "The data quality score (100) is incomplete. The duplicates and outliers checks did not run.",
        "Risk was not fully assessed. The pii and encoding checks did not run.",
    ]


def test_a_custom_only_run_says_that_nothing_was_checked():
    from noweda.plugins.base import BasePlugin

    class Custom(BasePlugin):
        name = "custom"

        def run(self, df):
            return {"rows": len(df)}

    report = _run(pd.DataFrame({"x": [1, 2]}), Custom())

    assert report["results"] == {"custom": {"rows": 2}}
    assert report["insights"] == [
        "The data quality score (100) is incomplete. The missing, duplicates and outliers checks did not run.",
        "Risk was not fully assessed. The pii and encoding checks did not run.",
    ]


def test_a_found_risk_is_still_reported_in_a_partial_run():
    from noweda.plugins import PIIDetectorPlugin

    report = _run(pd.DataFrame({"email": ["sample@example.org"] * 2}), PIIDetectorPlugin())

    assert report["insights"][-1].startswith("Low risk level (15).")


def test_a_full_run_can_still_find_no_risk_signals():
    from noweda.plugins import default_plugins

    report = _run(pd.DataFrame({"x": [1.5, 2.5, 4.0]}), *default_plugins())

    assert "No risk signals detected." in report["insights"]
    assert not any("did not run" in insight for insight in report["insights"])
    assert not any("evaluated" in row for row in report["score_breakdown"])
