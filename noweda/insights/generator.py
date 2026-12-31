from noweda.dtypes import indicator_stats

from noweda.insights.findings import _infinity_warnings, _strong_correlation_pairs


_QUALITY_CHECKS = ("missing", "duplicates", "outliers")
_RISK_CHECKS = ("pii", "encoding")


def _check_names(names):
    if len(names) == 1:
        return f"{names[0]} check"
    return f"{', '.join(names[:-1])} and {names[-1]} checks"


class InsightGenerator:
    """Translate raw plugin results into human-readable, actionable insights."""

    def generate(self, results, scores, df=None):
        insights = []

        self._schema_insights(results.get("schema", {}), insights)
        self._missing_insights(results.get("missing", {}), insights)
        self._duplicates_insights(results.get("duplicates", {}), insights)
        infinite = list(_infinity_warnings(results))
        insights.extend(infinite)
        self._stats_insights(results.get("stats", {}), insights)
        self._outlier_insights(results.get("outliers", {}), insights)
        self._correlation_insights(results, insights, df)
        self._pii_insights(results.get("pii", {}), insights)
        self._encoding_insights(results.get("encoding", {}), insights)
        self._score_insights(scores, insights, has_infinite=bool(infinite), checks=results)

        return insights

    # ------------------------------------------------------------------
    # Per-plugin insight rules
    # ------------------------------------------------------------------

    def _schema_insights(self, schema, insights):
        id_cols = [c for c, v in schema.items() if v.get("role") == "id_candidate"]
        cat_cols = [c for c, v in schema.items() if "categorical" in v.get("role", "")]
        datetime_cols = [c for c, v in schema.items() if v.get("role") == "datetime"]

        if id_cols:
            insights.append(
                f"Likely identifier column(s) detected: {', '.join(map(str, id_cols))}. "
                "Consider excluding from modelling."
            )
        if cat_cols:
            insights.append(
                f"Column(s) with low cardinality (likely categorical): {', '.join(map(str, cat_cols))}."
            )
        if datetime_cols:
            insights.append(
                f"Datetime column(s) detected: {', '.join(map(str, datetime_cols))}. "
                "Temporal features may be valuable."
            )

    def _missing_insights(self, missing, insights):
        critical = [(c, v) for c, v in missing.items() if v > 0.5]
        high = [(c, v) for c, v in missing.items() if 0.3 < v <= 0.5]
        low = [(c, v) for c, v in missing.items() if 0 < v <= 0.3]

        for col, pct in critical:
            insights.append(
                f"Column '{col}' is {pct:.0%} missing — consider dropping it."
            )
        for col, pct in high:
            insights.append(
                f"Column '{col}' has high missing rate ({pct:.0%}) — imputation recommended."
            )
        if low:
            cols = ", ".join(f"'{c}'" for c, _ in low)
            insights.append(f"Minor missing values in: {cols}.")

    def _duplicates_insights(self, duplicates, insights):
        dup_rows = duplicates.get("duplicate_rows", 0)
        dup_pct = duplicates.get("duplicate_rows_pct", 0.0)
        const_cols = duplicates.get("constant_columns", [])

        if dup_rows > 0:
            insights.append(
                f"{dup_rows} duplicate row(s) detected ({dup_pct:.1%} of data). "
                "Confirm they are duplicate records before removing them."
            )
        if const_cols:
            insights.append(
                f"Constant (zero-variance) column(s) detected: {', '.join(map(str, const_cols))}. "
                "These carry no information and can be dropped."
            )

    def _stats_insights(self, stats, insights):
        for col, s in stats.items():
            skew = s.get("skewness")
            if not indicator_stats(s) and skew is not None and abs(skew) > 2:
                direction = "right" if skew > 0 else "left"
                insights.append(
                    f"Column '{col}' is heavily {direction}-skewed (skewness={skew:.2f}). "
                    "Log or power transform may help."
                )

    def _outlier_insights(self, outliers, insights):
        for col, count in outliers.items():
            if count > 0:
                insights.append(
                    f"Column '{col}' has {count} outlier(s) (IQR method). "
                    "Review before modelling."
                )

    def _correlation_insights(self, results, insights, df):
        correlation = results.get("correlation", {})
        schema = results.get("schema", {})
        for left, right, value in _strong_correlation_pairs(correlation, schema, df):
            strength = "Very strong" if abs(value) > 0.9 else "Strong"
            insights.append(f"{strength} correlation ({value:.2f}) between '{left}' and '{right}'.")

    def _pii_insights(self, pii, insights):
        for col, pii_types in pii.items():
            # pii_types is a dict like {"email": 42, "phone": 7, "ssn": 1}
            if not pii_types:
                continue

            # Build human-readable summary of PII types found
            pii_summary = []
            type_names = {
                "email": "email address",
                "phone": "phone number",
                "ssn": "Social Security Number",
                "credit_card": "credit card number"
            }

            for pii_type, count in sorted(pii_types.items()):
                if count > 0:
                    display_name = type_names.get(pii_type, pii_type)
                    pii_summary.append(f"{count} {display_name}(s)")

            if pii_summary:
                insights.append(
                    f"PII detected in column '{col}': {', '.join(pii_summary)}. "
                    "Mask or remove before sharing."
                )

    def _encoding_insights(self, encoding, insights):
        for col, enc_type in encoding.items():
            insights.append(
                f"Column '{col}' may contain encoded data ({enc_type}). "
                "Inspect for hidden payloads or obfuscation."
            )

    def _score_insights(self, scores, insights, *, has_infinite=False,
                        checks=_QUALITY_CHECKS + _RISK_CHECKS):
        quality = scores.get("data_quality", 100)
        risk = scores.get("risk", 0)

        skipped = [name for name in _QUALITY_CHECKS if name not in checks]
        if skipped:
            insights.append(
                f"The data quality score ({quality}) is incomplete. "
                f"The {_check_names(skipped)} did not run."
            )
        elif has_infinite:
            insights.append(f"The data quality score ({quality}) does not measure infinite values.")
        elif quality >= 90:
            insights.append("Data quality score is excellent (>=90). Dataset looks clean.")
        elif quality >= 70:
            insights.append(f"Data quality score is acceptable ({quality}). Minor issues present.")
        else:
            insights.append(
                f"Data quality score is low ({quality}). Significant cleaning required."
            )

        skipped = [name for name in _RISK_CHECKS if name not in checks]
        if risk == 0 and skipped:
            insights.append(f"Risk was not fully assessed. The {_check_names(skipped)} did not run.")
        elif risk == 0:
            insights.append("No risk signals detected.")
        elif risk <= 20:
            insights.append(f"Low risk level ({risk}). Some sensitive indicators found.")
        elif risk <= 50:
            insights.append(
                f"Moderate risk level ({risk}). Review PII and encoded columns before sharing."
            )
        else:
            insights.append(
                f"High risk level ({risk}). Sensitive data likely present — handle with care."
            )
