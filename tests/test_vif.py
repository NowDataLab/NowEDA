"""Regression tests for variance inflation factors with missing durations."""

import numpy as np
import pandas as pd
import pytest

from noweda.ml_utils import calculate_vif


def test_missing_duration_preserves_perfect_collinearity():
    df = pd.DataFrame({
        "x": [1, 2, 3, 4, 5, 6],
        "elapsed": pd.to_timedelta([1, 2, 3, 4, 5, None], unit="D"),
    })
    original = df.copy(deep=True)

    result = calculate_vif(df)

    pd.testing.assert_frame_equal(df, original)
    assert result == calculate_vif(df.dropna()) == {"x": np.inf, "elapsed": np.inf}


def test_missing_duration_matches_complete_rows_for_finite_vif():
    df = pd.DataFrame({
        "elapsed": pd.to_timedelta([2, None, 1, 4, 7], unit="s"),
        "x": [1, 2, 3, 4, 5],
    })
    expected = calculate_vif(df.dropna())

    assert all(np.isfinite(value) for value in expected.values())
    assert calculate_vif(df) == pytest.approx(expected)


def test_too_few_complete_rows_after_skipping_missing_duration():
    df = pd.DataFrame({
        "x": [1, 2, 3],
        "elapsed": pd.to_timedelta([1, None, 3], unit="D"),
    })

    result = calculate_vif(df)

    assert np.isnan(result["x"])
    assert np.isnan(result["elapsed"])
