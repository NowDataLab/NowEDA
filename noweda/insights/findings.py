from math import isfinite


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
        amount = f"{round(rate * rows):,} of {rows:,} rows ({rate:.1%})" if rows else f"{rate:.1%} of rows"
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
