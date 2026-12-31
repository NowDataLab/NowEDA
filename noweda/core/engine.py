from noweda.scoring.scorer import Scorer
from noweda.insights.generator import InsightGenerator


class NestedColumnError(ValueError):
    """Analysis cannot use a column containing unhashable values."""


def _check_nested_columns(df):
    """Identify unsupported columns after pandas raises a type error."""
    columns = []
    for column, series in df.select_dtypes(include="object").items():
        for value in series:
            try:
                hash(value)
            except TypeError:
                columns.append(repr(column))
                break
    if columns:
        raise NestedColumnError(
            f"NowEDA found nested or unhashable values in {', '.join(columns)}. "
            "Flatten objects with pandas.json_normalize(), expand lists with explode(), "
            "or select the scalar columns you want to analyze."
        ) from None


class AutoEDAEngine:

    def __init__(self, plugins):
        self.plugins = plugins

    def run_df(self, df):
        if not df.columns.is_unique:
            raise ValueError("NowEDA requires unique column labels; rename duplicate columns before analysis.")
        results = {}
        encoding_details = {}

        try:
            for plugin in self.plugins:
                results[plugin.name] = plugin.run(df)
                if plugin.name == "encoding":
                    encoding_details = getattr(plugin, "details", {})
        except TypeError:
            _check_nested_columns(df)
            raise

        # A most common value, a minimum, or even the mean of one record can
        # expose a contact detail. Keep counts for flagged columns in reports.
        stats = results.get("stats", {})
        counts = {"dtype", "count", "missing", "infinite", "unique", "top_freq"}
        for column in results.get("pii", {}):
            if column in stats:
                stats[column] = {key: value for key, value in stats[column].items() if key in counts}

        scores, breakdown = Scorer().compute(results, explain=True)
        insights = (["Empty DataFrame: no rows or no columns to analyze. Scores are not informative."]
                    if df.empty else InsightGenerator().generate(results, scores, df=df))

        return {
            "dimensions": {"rows": len(df), "columns": len(df.columns)},
            "results": results,
            "scores": scores,
            "insights": insights,
            "score_breakdown": breakdown,
            "encoding_details": encoding_details,
        }
