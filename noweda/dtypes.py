"""Shared column predicates for pandas 1.x, 2.x and 3.x."""
import numpy as np
import pandas as pd
from pandas.api.types import is_object_dtype, is_string_dtype


def numeric_for_reductions(series):
    """Use a single ordinary numeric column for unsupported pandas reductions."""
    if isinstance(series.dtype, pd.SparseDtype):
        return series.sparse.to_dense()
    if isinstance(series.dtype, getattr(pd, "ArrowDtype", ())):
        return pd.Series(series.to_numpy(dtype=float, na_value=float("nan")),
                         name=series.name, index=series.index)
    return series


def infinite_count(series):
    """Count infinite observations separately from missing values and undefined statistics."""
    if series.dtype.kind != "f":
        return 0
    values = numeric_for_reductions(series)
    # pandas 1.3 can turn <NA> into True when applying isinf to nullable floats.
    # Ordinary NumPy floats already handle NaN correctly without a copy.
    if isinstance(values.dtype, pd.api.extensions.ExtensionDtype):
        values = values.dropna()
    return int(np.isinf(values).sum())


def format_rate(rate, digits=1):
    """Format a share so that a few rows do not read as none, or nearly all as all."""
    step = f"{10 ** -digits:.{digits}f}"
    text = f"{rate:.{digits}%}"
    if 0 < rate < 1 and float(text[:-1]) == 0:
        return f"<{step}%"
    if 0 < rate < 1 and float(text[:-1]) == 100:
        return f">{100 - float(step):.{digits}f}%"
    return text


def is_textual(series):
    """Include object, extension strings, and categorical values."""
    dtype = series.dtype
    return (is_object_dtype(dtype) or is_string_dtype(dtype)
            or isinstance(dtype, pd.CategoricalDtype))


def _is_likely_identifier(column, role):
    name = str(column).strip().lower()
    return (role == "id_candidate" or name in {"id", "index", "idx", "uuid", "guid"}
            or name.endswith("_id") or name.startswith("id_"))


def is_indicator(series):
    """Recognize boolean and 0/1 flags without mistaking two measured values for flags."""
    if series.dtype.kind == "b":
        return True
    if series.dtype.kind not in "iuf":
        return False
    return series.nunique() == 2 and series.min() == 0 and series.max() == 1


def indicator_stats(stats):
    return stats.get("unique") == 2 and stats.get("min") == 0 and stats.get("max") == 1
