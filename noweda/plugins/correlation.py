import pandas as pd

from .base import BasePlugin

class CorrelationPlugin(BasePlugin):
    name = "correlation"

    def run(self, df):
        numeric_df = df.select_dtypes(include="number", exclude="bool")
        # DataFrame.corr() materializes a dense matrix of all input rows. It would
        # also drop the imaginary part of complex values.
        dense = [not isinstance(dtype, pd.SparseDtype) and dtype.kind != "c" for dtype in numeric_df.dtypes]
        numeric_df = numeric_df.iloc[:, dense]
        if numeric_df.empty:
            return {}
        # Casting timedeltas directly to float turns NaT into a finite integer sentinel.
        for column, dtype in numeric_df.dtypes.items():
            if dtype.kind == "m":
                numeric_df[column] = numeric_df[column].dt.total_seconds()
        return numeric_df.corr().to_dict()
