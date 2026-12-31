"""Descriptive before-and-after comparisons for the pandas accessor."""

from math import isclose, isfinite


def _changed(before, after):
    before_valid = before is not None and isfinite(before)
    after_valid = after is not None and isfinite(after)
    if before_valid and after_valid:
        return not isclose(before, after, abs_tol=1e-12)
    return before_valid != after_valid


def _display(value, spec):
    return format(value, spec) if value is not None and isfinite(value) else "unavailable"


def _display_change(old, new, style):
    """Add digits only when two different values would otherwise read the same."""
    for digits in range(1 if style == "%" else 6, 16):
        spec = f".{digits}%" if style == "%" else f",.{digits}g"
        texts = _display(old, spec), _display(new, spec)
        if texts[0] != texts[1]:
            break
    return " → ".join(texts)


def comparison_sections(before, after, left, right):
    """Build readable changes using existing reports and bounded category checks."""
    shared = [column for column in before.columns if column in after.columns]
    left_schema, right_schema = left["schema"], right["schema"]
    dtypes = [
        f"{column}: {left_schema[column]['dtype']} → {right_schema[column]['dtype']}"
        for column in shared
        if left_schema[column]["dtype"] != right_schema[column]["dtype"]
    ]
    left_duplicates = left["duplicates"]["duplicate_rows"]
    right_duplicates = right["duplicates"]["duplicate_rows"]
    duplicates = (
        [f"Repeated rows: {left_duplicates:,} → {right_duplicates:,}"]
        if left_duplicates != right_duplicates else []
    )
    sections = [("Duplicate Row Changes", duplicates), ("Column Dtype Changes", dtypes)]
    if before.empty or after.empty:
        return sections

    missing = []
    for column in shared:
        old, new = left["missing"][column], right["missing"][column]
        old_count = left["stats"][column]["missing"]
        new_count = right["stats"][column]["missing"]
        if old_count != new_count or _changed(old, new):
            missing.append((
                abs(new - old),
                f"{column}: {_display(old, '.1%')} ({old_count:,} rows) → "
                f"{_display(new, '.1%')} ({new_count:,} rows)",
            ))
    missing.sort(key=lambda item: item[0], reverse=True)
    sections.append(("Missing Value Changes", [line for _, line in missing]))

    # Exclude value-level analysis if either table flagged the column.
    hidden = set(left.get("pii", {})) | set(right.get("pii", {}))
    hidden |= set(left.get("encoding", {})) | set(right.get("encoding", {}))
    numeric, categorical = [], []
    for column in shared:
        old_role = left_schema[column]["role"]
        new_role = right_schema[column]["role"]
        if column in hidden or "id_candidate" in (old_role, new_role):
            continue
        old_stats, new_stats = left["stats"][column], right["stats"][column]
        changes = []
        for key, label in (("mean", "mean"), ("median", "median"), ("std", "std. dev."),
                           ("min", "min"), ("max", "max")):
            if key not in old_stats or key not in new_stats:
                continue
            old, new = old_stats[key], new_stats[key]
            if _changed(old, new):
                changes.append(f"{label} {_display_change(old, new, 'g')}")
        if changes:
            numeric.append(f"{column}: {', '.join(changes)}")

        category_roles = {"categorical", "categorical_numeric"}
        is_boolean = before[column].dtype.kind == after[column].dtype.kind == "b"
        if (is_boolean or {old_role, new_role} <= category_roles) and (
            0 < old_stats["unique"] <= 20 and 0 < new_stats["unique"] <= 20
        ):
            old_shares = before[column].value_counts(normalize=True).to_dict()
            new_shares = after[column].value_counts(normalize=True).to_dict()
            values = dict.fromkeys((*old_shares, *new_shares))
            value = max(values, key=lambda item: abs(new_shares.get(item, 0) - old_shares.get(item, 0)))
            old, new = old_shares.get(value, 0), new_shares.get(value, 0)
            if _changed(old, new):
                category = repr(value)
                if len(category) > 44:
                    category = category[:41] + "..."
                categorical.append(f"{column} ({category}): {_display_change(old, new, '%')}")

    sections.extend((
        ("Numeric Summary Changes", numeric),
        ("Largest Category Share Changes (among nonmissing values)", categorical),
    ))
    return sections
