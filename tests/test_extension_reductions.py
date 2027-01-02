import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import noweda  # noqa: F401


@pytest.fixture(autouse=True)
def close_figures(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    yield
    plt.close("all")


@pytest.mark.parametrize("dtype", ["int64[pyarrow]", "Sparse[int]"])
def test_extension_reductions(dtype):
    if "arrow" in dtype and not hasattr(pd, "ArrowDtype"):
        pytest.skip("ArrowDtype requires pandas 1.5+")
    df = pd.DataFrame({"x": pd.Series([0, 0, 1, 2, 3] * 10, dtype=dtype), "other": range(50)})
    stats = df.report_eda()["results"]["stats"]
    assert stats["x"]["median"] == 1 and stats["other"]["median"] == 24.5
    df.stats_eda()
    df.ml_eda(plan=True)
    df.viz_eda()
    assert df.x.dtype != np.dtype("int64")


@pytest.mark.parametrize("method", ["ml_eda", "viz_eda"])
@pytest.mark.parametrize("problem_type", [None, "regression", "classification"])
def test_complex_prediction_target_is_rejected(method, problem_type):
    df = pd.DataFrame({"signal": [1 + 1j, 2 + 3j, 3 + 2j] * 15, "x": np.arange(45) % 11})
    original = df.copy(deep=True)

    with pytest.raises(ValueError, match="signal.*complex.*real-valued or categorical"):
        getattr(df, method)(target="signal", problem_type=problem_type)

    pd.testing.assert_frame_equal(df, original)


def test_supported_target_with_complex_feature():
    df = pd.DataFrame({"signal": [1 + 1j, 2 + 3j] * 20, "x": np.arange(40) % 7, "label": [0, 1] * 20})
    original = df.copy(deep=True)

    plan = df.ml_eda(target="label", plan=True)
    result = df.viz_eda(target="label", max_plots=2)

    for diagnostics in (plan["visual_diagnostics"], result):
        assert "x" in diagnostics["numeric_features"]
        assert "signal" not in diagnostics["numeric_features"]
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("mixed", [True, False])
def test_complex_columns_do_not_stop_other_checks(mixed, capsys, recwarn):
    signal = np.array([1 + 0.5j, 2 + 0.25j, 3 - 1j, 2 + 0.25j] * 5)
    df = pd.DataFrame({"signal": signal})
    if mixed:
        df["qty"] = [1, 2, 3, 40] * 5
        df["price"] = [1.5, 2.5, 4.0, 8.0] * 5

    report = df.report_eda()

    results = report["results"]
    assert results["schema"]["signal"]["role"] == "unknown"
    assert results["stats"]["signal"] == {"dtype": "complex128", "count": 20, "missing": 0, "unique": 3}
    assert "signal" not in results["outliers"] and "signal" not in results["correlation"]
    if mixed:
        assert results["stats"]["qty"]["max"] == 40
        assert set(results["outliers"]) == {"qty", "price"}
        assert set(results["correlation"]) == {"qty", "price"}
    df.stats_eda()
    df.profile_column_eda("signal")
    df.compare_eda(df)
    df.ml_eda()
    assert "signal" not in df.viz_eda()["selected_features"]
    assert "Skipped 'signal': complex values" in capsys.readouterr().out
    assert not [warning for warning in recwarn if "imaginary" in str(warning.message)]
    assert df["signal"].dtype == "complex128"
    np.testing.assert_array_equal(df["signal"], signal)
