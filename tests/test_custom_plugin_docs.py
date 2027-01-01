"""Regression tests for executable snippets in the custom-plugin documentation."""

from __future__ import annotations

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


def _load_custom_insight_examples():
    text = DOC_PATH.read_text(encoding="utf-8")
    namespace: dict = {}
    for heading in (
        "## Example 2 — Negative Value Detector",
        "### Option B — Subclass InsightGenerator",
        "Then wire it into the engine:",
    ):
        match = re.search(re.escape(heading) + r".*?```python\n(.*?)```", text, re.DOTALL)
        assert match is not None, f"{heading} code block not found in {DOC_PATH.name}"
        exec(match.group(1), namespace)  # noqa: S102 - executes trusted repository doc snippet
    return namespace


def test_negative_value_plugin_ignores_non_real_measurements():
    plugin = _load_custom_insight_examples()["NegativeValuePlugin"]()
    df = pd.DataFrame(
        {
            "wait": pd.to_timedelta(["2h", "-1h", None]),
            "price": [2, -1, 0],
            "discount": pd.Series([-0.5, 0.2, pd.NA], dtype="Float64"),
            "quantity": pd.Series([-1, pd.NA, 5], dtype="Int64"),
            "complex": [-1 + 2j, 0 + 1j, 1 + 2j],
            "flag": [True, False, False],
            "label": ["a", "b", "c"],
        }
    )

    assert plugin.run(df) == {
        "price": {"negative_count": 1},
        "discount": {"negative_count": 1},
        "quantity": {"negative_count": 1},
    }
    assert plugin.run(df.iloc[:0]) == {}


@pytest.mark.parametrize(
    ("amounts", "quantities", "expect_correlation"),
    [
        ([-1.0, 2.0, 3.0], [1.0, -2.0, -3.0], False),
        ([-1.0] + list(range(2, 11)), [1.0] + list(range(-2, -11, -1)), True),
        ([-1.0] + list(range(2, 11)), [1.0] + list(range(-2, -10, -1)) + [None], False),
    ],
    ids=["short-table", "ten-valid-pairs", "only-nine-valid-pairs"],
)
def test_custom_insight_generator_preserves_standard_checks(amounts, quantities, expect_correlation):
    from noweda.core.engine import AutoEDAEngine
    from noweda.plugins import default_plugins

    examples = _load_custom_insight_examples()
    df = pd.DataFrame({"amount": amounts, "quantity": quantities}, dtype=float)
    standard = AutoEDAEngine(default_plugins()).run_df(df)["insights"]
    custom = examples["CustomEngine"](
        default_plugins() + [examples["NegativeValuePlugin"]()]
    ).run_df(df)["insights"]

    assert any("correlation (" in insight for insight in standard) == expect_correlation
    negative_quantities = sum(value < 0 for value in quantities if value is not None)
    assert custom == standard + [
        "Column 'amount' has 1 negative value(s) — check if this is expected.",
        f"Column 'quantity' has {negative_quantities} negative value(s) — check if this is expected.",
    ]
