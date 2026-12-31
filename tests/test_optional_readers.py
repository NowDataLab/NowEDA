"""Exercise optional formats with real files and simulate minimal installations."""

import sys

import pandas as pd
import pytest

from noweda import read_eda


@pytest.fixture
def measurements():
    return pd.DataFrame({"group": [1.0, 1.0, 2.0], "value": [2.5, float("nan"), -7.0]})


@pytest.mark.parametrize("suffix", [".h5", ".hdf", ".hdf5"])
def test_hdf_selects_the_requested_table(tmp_path, measurements, suffix):
    pytest.importorskip("tables")
    path = tmp_path / ("measurements" + suffix)
    measurements.iloc[:1].to_hdf(path, key="preview", mode="w")
    measurements.to_hdf(path, key="all_rows", mode="a")
    pd.testing.assert_frame_equal(read_eda(path, key="all_rows"), measurements)


@pytest.mark.parametrize("suffix", [".sav", ".zsav"])
def test_spss_preserves_values_and_missingness(tmp_path, measurements, suffix):
    pyreadstat = pytest.importorskip("pyreadstat")
    path = tmp_path / ("measurements" + suffix)
    pyreadstat.write_sav(measurements, str(path), compress=suffix == ".zsav")
    pd.testing.assert_frame_equal(read_eda(path), measurements, check_dtype=False)


@pytest.mark.parametrize(("suffix", "package", "extra"), [
    (".h5", "tables", "hdf"),
    (".sav", "pyreadstat", "spss"),
])
def test_missing_optional_reader_names_the_install_command(tmp_path, monkeypatch, suffix, package, extra):
    path = tmp_path / ("measurements" + suffix)
    path.touch()
    monkeypatch.setitem(sys.modules, package, None)
    with pytest.raises(ImportError) as exc:
        read_eda(path)
    assert package in str(exc.value)
    assert f"pip install noweda[{extra}]" in str(exc.value)
