"""Regression tests for the custom plugin documentation."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

DOC_PATH = Path(__file__).resolve().parents[1] / "docs" / "plugins" / "custom.md"


def _load_future_date_plugin():
    text = DOC_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"## Example 3 — Future Date Detector.*?```python\n(.*?)```",
        text,
        re.DOTALL,
    )
    assert match is not None, "Example 3 code block not found in docs/plugins/custom.md"

    namespace: dict = {}
    exec(match.group(1), namespace)  # noqa: S102 - executes trusted repository doc snippet
    return namespace["FutureDatePlugin"]()


def test_future_date_plugin_handles_timezones_naive_and_missing():
    plugin = _load_future_date_plugin()
    now_utc = pd.Timestamp.now(tz="UTC")
    past_utc = now_utc - pd.Timedelta(days=2)
    future_utc = now_utc + pd.Timedelta(days=2)

    df = pd.DataFrame(
        {
            "utc_past_only": pd.Series(
                [past_utc, past_utc - pd.Timedelta(days=1), pd.NaT],
                dtype="datetime64[ns, UTC]",
            ),
            "utc_mixed": pd.Series(
                [past_utc, future_utc, pd.NaT],
                dtype="datetime64[ns, UTC]",
            ),
            "ny_mixed": pd.Series(
                [
                    past_utc.tz_convert("America/New_York"),
                    future_utc.tz_convert("America/New_York"),
                    pd.NaT,
                ],
                dtype="datetime64[ns, America/New_York]",
            ),
            "naive_mixed": pd.Series(
                [past_utc.tz_localize(None), future_utc.tz_localize(None), pd.NaT],
                dtype="datetime64[ns]",
            ),
            "naive_missing": pd.Series(
                [pd.NaT, pd.NaT, pd.NaT],
                dtype="datetime64[ns]",
            ),
            "text": ["a", "b", "c"],
        }
    )

    result = plugin.run(df)
    assert result == {
        "utc_mixed": {"future_dates": 1},
        "ny_mixed": {"future_dates": 1},
        "naive_mixed": {"future_dates": 1},
    }


def test_future_date_plugin_past_utc_returns_empty():
    plugin = _load_future_date_plugin()
    df = pd.DataFrame({"ts": pd.to_datetime(["2025-01-01"], utc=True)})
    assert plugin.run(df) == {}


def test_future_date_plugin_detects_pyarrow_timestamps():
    pytest.importorskip("pandas", minversion="2.0", reason="dtype_backend requires pandas 2.0+")
    now = pd.Timestamp.now(tz="UTC")
    df = pd.DataFrame(
        {"ts": [now + pd.Timedelta(days=2), now - pd.Timedelta(days=2), pd.NaT]}
    ).convert_dtypes(dtype_backend="pyarrow")

    assert isinstance(df["ts"].dtype, pd.ArrowDtype)
    assert _load_future_date_plugin().run(df) == {"ts": {"future_dates": 1}}


def test_custom_engine_tutorial_keeps_the_standard_report(tmp_path, monkeypatch, capsys):
    page = DOC_PATH.parents[1] / "examples" / "custom-plugin.md"
    first, *steps = re.findall(r"```python\n(.*?)```", page.read_text(encoding="utf-8"), re.DOTALL)
    package = tmp_path / "my_plugins"
    package.mkdir()
    (package / "phone.py").write_text(first, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    lesson: dict = {}
    for step in steps:
        exec(step, lesson)  # noqa: S102 - executes trusted repository doc snippet
    standard, custom = lesson["standard_report"], lesson["custom_report"]

    assert set(custom) == set(standard)
    assert custom["dimensions"] == {"rows": 3, "columns": 3}
    assert custom["encoding_details"] == standard["encoding_details"]
    assert custom["results"]["phone"] == {"contact": {"phones_detected": 2}}
    assert repr({**custom["results"], "phone": None}) == repr({**standard["results"], "phone": None})
    assert custom["scores"]["risk"] == standard["scores"]["risk"] + 10
    assert [row["rule"] for row in custom["score_breakdown"]].count("phone") == 1
    assert sum(row["contributions"]["risk"] for row in custom["score_breakdown"]) == custom["scores"]["risk"]
    assert sum("Phone numbers detected in column 'contact'" in insight for insight in custom["insights"]) == 1
    assert "set()" in capsys.readouterr().out

    from noweda.report.html import generate_html_report

    output = tmp_path / "custom.html"
    generate_html_report(custom, output)
    html = output.read_text(encoding="utf-8")
    assert "3 rows and 3 columns analyzed" in html
    assert "10 risk points per column with phone numbers" in html
    empty = lesson["engine"].run_df(lesson["df"].iloc[:0])
    assert empty["insights"] == ["Empty DataFrame: no rows or no columns to analyze. Scores are not informative."]


@pytest.fixture
def robust_plugin():
    from noweda.plugins.base import BasePlugin

    blocks = re.findall(r"```python\n(.*?)```", DOC_PATH.read_text(encoding="utf-8"), re.DOTALL)
    example, = (block for block in blocks if "class RobustPlugin(" in block)
    namespace = {"BasePlugin": BasePlugin}
    exec(example, namespace)  # noqa: S102 - executes trusted repository doc snippet
    return namespace["RobustPlugin"]()


def test_robust_plugin_reports_undefined_means_as_null(robust_plugin):
    df = pd.DataFrame({
        "blank": pd.Series([None, None], dtype="Int64"),
        "nan": [float("nan"), float("nan")],
        "actual": pd.Series([4, None], dtype="Int64"),
        "zero": [-1, 1],
    })
    assert json.dumps(robust_plugin.run(df), allow_nan=False, sort_keys=True) == (
        '{"actual": 4.0, "blank": null, "nan": null, "zero": 0.0}'
    )
    assert robust_plugin.run(df.iloc[:0]) == {}
    assert robust_plugin.run(pd.DataFrame({"text": ["hello"]})) == {}


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "values",
    [pd.to_timedelta([1, 2], unit="h"), [1 + 2j, 3 + 4j]],
    ids=["duration", "complex"],
)
def test_robust_plugin_summarizes_only_real_values(robust_plugin, values):
    df = pd.DataFrame({"extra": values, "count": [2, 4]})

    assert robust_plugin.run(df) == {"count": 3.0}
