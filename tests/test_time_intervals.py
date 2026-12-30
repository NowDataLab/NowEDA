import pandas as pd
import pytest

from noweda.temporal_utils import infer_frequency


@pytest.mark.parametrize("minutes,expected", [
    (1, "minutely"), (15, "sub-hourly"), (60, "hourly"), (90, "90 minutes"),
    (360, "6 hours"), (720, "12 hours"), (1440, "daily"),
    (2880, "~2d"), (2160, "~1.5d"), (10080, "weekly"), (10800, "~7.5d"),
    (40320, "monthly"), (41040, "~28.5d"), (44640, "monthly"),
])
def test_time_intervals(minutes, expected):
    times = pd.Series(pd.date_range("2020-01-01", periods=5, freq=pd.Timedelta(minutes=minutes)))
    assert infer_frequency(times.repeat(2)) == expected


def test_repeated_single_timestamp_has_no_measurable_frequency():
    dates = pd.Series(pd.to_datetime(["2026-01-01"] * 3))
    assert infer_frequency(dates) == "unknown"


def test_stats_reports_the_fractional_day_interval(capsys):
    dates = pd.date_range("2020-01-01", periods=5, freq=pd.Timedelta(hours=36))
    pd.DataFrame({"time": dates}).stats_eda()
    assert "Frequency   : ~1.5d" in capsys.readouterr().out
