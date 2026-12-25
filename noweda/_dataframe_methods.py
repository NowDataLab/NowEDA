"""Register the direct DataFrame API without replacing existing methods."""

from functools import wraps
from inspect import getattr_static
from warnings import warn

from pandas import DataFrame

from .accessor import NowEDAAccessor


def _shortcut(name, accessor_name):
    @wraps(getattr(NowEDAAccessor, accessor_name))
    def method(frame, *args, **kwargs):
        return getattr(frame.eda, accessor_name)(*args, **kwargs)

    method.__name__ = name
    method.__qualname__ = f"DataFrame.{name}"
    return method


_ACCESSOR_METHODS = {
    "stats_eda": "statsall",
    "viz_eda": "vizall",
    "ml_eda": "mlall",
    "compare_eda": "compare",
    "profile_column_eda": "profile_column",
    "report_eda": "report",
    "summary_eda": "summary",
    "insights_eda": "insights",
    "score_eda": "score",
    "refresh_eda": "refresh",
    "scores_table_eda": "scores_df",
    "insights_table_eda": "insights_df",
    "schema_eda": "schema_df",
    "stats_table_eda": "stats_df",
    "missing_eda": "missing_df",
    "duplicates_eda": "duplicates_df",
    "correlation_eda": "correlation_df",
    "outliers_eda": "outliers_df",
    "pii_eda": "pii_df",
    "encoding_eda": "encoding_df",
}
_METHODS = {name: _shortcut(name, accessor_name) for name, accessor_name in _ACCESSOR_METHODS.items()}
_MISSING = object()


def register_dataframe_methods():
    """Install the direct methods when NowEDA is imported."""
    conflicts = []
    for name, method in _METHODS.items():
        current = getattr_static(DataFrame, name, _MISSING)
        if current is _MISSING:
            setattr(DataFrame, name, method)
        elif current is not method:
            conflicts.append(name)
    if conflicts:
        names = ", ".join(sorted(conflicts))
        warn(
            f"NowEDA kept existing DataFrame methods: {names}. "
            "Use the df.eda accessor for the corresponding NowEDA methods.",
            UserWarning,
            stacklevel=3,
        )
