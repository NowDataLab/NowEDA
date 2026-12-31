from math import isfinite

import numpy as np

from noweda.dtypes import _is_likely_identifier, format_rate


_MIN_CORRELATION_PAIRS = 10


def _finite_mask(series):
    if series.dtype.kind == "m":
        return series.notna().to_numpy()
    return np.isfinite(series.to_numpy(dtype=float, na_value=np.nan))


def _strong_correlation_pairs(correlation, schema, df=None):
    """Yield strong correlations worth highlighting in a report."""
    if df is not None and len(df) < _MIN_CORRELATION_PAIRS:
        return

    identifiers = {
        column for column in correlation
        if _is_likely_identifier(column, schema.get(column, {}).get("role"))
    }

    seen = set()
    for left, values in correlation.items():
        if left in identifiers:
            continue
        for right, value in values.items():
            pair = frozenset((left, right))
            if (left == right or right in identifiers or pair in seen
                    or not isfinite(value) or abs(value) <= 0.7):
                continue
            seen.add(pair)
            if df is not None:
                paired = _finite_mask(df[left]) & _finite_mask(df[right])
                if paired.sum() < _MIN_CORRELATION_PAIRS:
                    continue
            yield left, right, value


def _infinity_warnings(results):
    for column, stats in results.get("stats", {}).items():
        count = stats.get("infinite", 0)
        if count:
            noun = "value" if count == 1 else "values"
            yield f"'{column}' has {count:,} infinite {noun}. Check the source before using its statistics."


def findings_to_review(results, rows=None):
    """Summarize the first checks to make using the existing plugin results."""
    findings = []
    pii = results.get("pii", {})
    matches = [
        (column, kind, count)
        for column, kinds in pii.items()
        for kind, count in kinds.items()
        if count > 0
    ]
    if matches:
        column, kind, count = max(matches, key=lambda entry: entry[2])
        findings.append(
            f"'{column}' has {count:,} possible {kind.replace('_', ' ')} matches. "
            f"Review the {len(pii):,} flagged column(s) before sharing."
        )

    findings.extend(_infinity_warnings(results))

    duplicates = results.get("duplicates", {})
    duplicate_rows = duplicates.get("duplicate_rows", 0)
    if duplicate_rows:
        label = "row" if duplicate_rows == 1 else "rows"
        rate = f" ({duplicate_rows / rows:.1%} of rows)" if rows else ""
        findings.append(
            f"{duplicate_rows:,} repeated {label}{rate}. "
            "Confirm they are duplicate records before removing them."
        )

    missing = {
        column: rate for column, rate in results.get("missing", {}).items()
        if rate is not None and isfinite(rate) and rate > 0
    }
    if missing:
        column = max(missing, key=missing.get)
        rate = missing[column]
        amount = f"{round(rate * rows):,} of {rows:,} rows ({format_rate(rate)})" if rows else f"{format_rate(rate)} of rows"
        findings.append(
            f"'{column}' is missing in {amount}. "
            "Check why the values are missing before filling or dropping them."
        )

    outliers = results.get("outliers", {})
    if outliers:
        column = max(outliers, key=outliers.get)
        count = outliers[column]
        if count:
            findings.append(
                f"'{column}' has {count:,} possible outlier(s). "
                "Check whether they are mistakes or valid unusual values."
            )

    return findings[:3]
