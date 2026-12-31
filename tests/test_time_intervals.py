import pandas as pd
import pytest

import noweda  # noqa: F401
from noweda.temporal_utils import detect_temporal_columns, infer_frequency


@pytest.mark.parametrize("minutes,expected", [
    (1, "minutely"), (15, "sub-hourly"), (60, "hourly"), (90, "90 minutes"),
    (360, "6 hours"), (720, "12 hours"), (1440, "daily"),
])
def test_time_intervals(minutes, expected):
    times = pd.Series(pd.date_range("2020-01-01", periods=5, freq=pd.Timedelta(minutes=minutes)))
    assert infer_frequency(times.repeat(2)) == expected


def test_repeated_single_timestamp_has_no_measurable_frequency():
    dates = pd.Series(pd.to_datetime(["2026-01-01"] * 3))
    assert infer_frequency(dates) == "unknown"


@pytest.mark.parametrize("codes", [
    pd.Categorical([1, 2] * 20), pd.Categorical([1.5, None] * 20),
    pd.Series([1, 2] * 20, dtype=object), pd.Series([1, 2.5] * 20, dtype=object),
    pd.Series([True, False] * 20, dtype=object),
])
def test_numeric_codes_are_not_timestamps(codes, capsys):
    frame = pd.DataFrame({"group": codes})

    assert detect_temporal_columns(frame) == {}
    frame.stats_eda()
    assert "No datetime columns detected." in capsys.readouterr().out


@pytest.mark.parametrize("convert", [
    list, pd.Categorical, pd.to_datetime, lambda days: pd.Series(list(pd.to_datetime(days)), dtype=object),
])
def test_dates_stay_in_the_temporal_analysis(convert):
    days = [f"2024-01-{day:02d}" for day in range(1, 11)]

    found = detect_temporal_columns(pd.DataFrame({"day": convert(days)}))

    assert found["day"][1] == "daily"
