from noweda.dtypes import is_indicator
from .base import BasePlugin

class OutlierPlugin(BasePlugin):
    name = "outliers"

    def run(self, df):
        result = {}

        for col in df.select_dtypes(include="number", exclude="bool").columns:
            # Complex values have no order, so quartiles do not exist for them.
            if df[col].dtype.kind == "c" or is_indicator(df[col]):
                continue
            q1 = df[col].quantile(0.25)
            q3 = df[col].quantile(0.75)
            iqr = q3 - q1

            mask = (df[col] < q1 - 1.5*iqr) | (df[col] > q3 + 1.5*iqr)
            result[col] = int(mask.sum())

        return result
