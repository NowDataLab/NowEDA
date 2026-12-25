from .base import BasePlugin


def missing_counts(df):
    """Count missing values one column at a time."""
    return {column: int(series.isna().sum()) for column, series in df.items()}


class MissingDataPlugin(BasePlugin):
    name = "missing"

    def run(self, df):
        rows = len(df)
        return {
            column: count / rows if rows else float("nan")
            for column, count in missing_counts(df).items()
        }
