"""Shared column predicates for pandas 1.x, 2.x and 3.x."""
import pandas as pd
from pandas.api.types import is_object_dtype, is_string_dtype


def is_textual(series):
    """Include object, extension strings, and categorical values."""
    dtype = series.dtype
    return (is_object_dtype(dtype) or is_string_dtype(dtype)
            or isinstance(dtype, pd.CategoricalDtype))


def _is_likely_identifier(column, role):
    name = str(column).strip().lower()
    return (role == "id_candidate" or name in {"id", "index", "idx", "uuid", "guid"}
            or name.endswith("_id") or name.startswith("id_"))
