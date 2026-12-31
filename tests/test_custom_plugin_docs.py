"""Regression tests for the FutureDatePlugin example in docs/plugins/custom.md."""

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
