from .base import BasePlugin


class DuplicatesPlugin(BasePlugin):
    """Detect duplicate rows and constant (zero-variance) columns."""

    name = "duplicates"

    def run(self, df):
        n_rows = len(df)

        # pandas can fail to look up a NaN column label during row comparison.
        # Use positional labels on a shallow copy so the input stays unchanged.
        rows = df.copy(deep=False)
        rows.columns = range(df.shape[1])
        duplicate_rows = int(rows.duplicated().sum())
        duplicate_pct = duplicate_rows / n_rows if n_rows > 0 else 0.0

        constant_columns = [
            col for col in df.columns if df[col].nunique(dropna=False) <= 1
        ]

        return {
            "duplicate_rows": duplicate_rows,
            "duplicate_rows_pct": duplicate_pct,
            "constant_columns": constant_columns,
        }
