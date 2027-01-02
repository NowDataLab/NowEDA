from decimal import Decimal

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow as pa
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


@pytest.mark.skipif(not hasattr(pd, "ArrowDtype"), reason="ArrowDtype requires pandas 1.5+")
@pytest.mark.parametrize("middle", [None, Decimal("2.20")])
def test_viz_arrow_decimal_prices(middle):
    prices = pd.array([Decimal("1.30"), middle, Decimal("3.40")],
                      dtype=pd.ArrowDtype(pa.decimal128(8, 2)))
    df = pd.DataFrame({"price": prices, "quantity": [1, 4, 2]})
    original = df.copy(deep=True)

    assert df[["price"]].viz_eda(max_plots=1)["plots_generated"] == 1
    result = df.viz_eda(max_plots=6)

    observed = [1.3, 3.4] if middle is None else [1.3, 2.2, 3.4]
    assert result["numeric_scales"]["price"] == pytest.approx(np.std(observed, ddof=1))
    index = result["plot_titles"].index("Selected numeric distributions")
    counts = {ax.get_title(): sum(bar.get_height() for bar in ax.patches)
              for ax in result["figures"][index].axes}
    assert counts["price"] == len(observed)
    assert counts["quantity"] == 3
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
