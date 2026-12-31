"""Small, reproducible comparisons against independent answers on synthetic rows."""

import contextlib
from dataclasses import dataclass
from datetime import date
import io
import json
import os
import platform
import random
from typing import Callable


# Keep each check self-contained. Its source becomes the copyable reproduction.
def missing_count(values):
    import pandas as pd
    import noweda  # noqa: F401

    frame = pd.DataFrame({"score": pd.array(values, dtype="Int8")})
    count = frame.missing_eda(format="number").loc[0, "Missing_Data"]
    return values.count(None), int(count)


def repeated_rows(values):
    import pandas as pd
    import noweda  # noqa: F401

    frame = pd.DataFrame({"score": pd.array(values, dtype="Int8")})
    report = frame.report_eda()
    actual = report["results"]["duplicates"]["duplicate_rows"]
    return len(values) - len(set(values)), int(actual)


def updated_count(values):
    import pandas as pd
    import noweda  # noqa: F401

    frame = pd.DataFrame({"score": pd.array(values, dtype="Int8")})
    frame.report_eda()
    frame.loc[0, "score"] = 0 if values[0] is None else None
    actual = frame.report_eda()["results"]["stats"]["score"]["count"]
    return int(frame["score"].count()), int(actual)


def csv_preview(values):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    import pandas as pd
    import noweda

    expected = pd.DataFrame({"row": range(len(values)), "score": values})
    with TemporaryDirectory() as folder:
        path = Path(folder) / "scores.csv"
        expected.to_csv(path, index=False)
        preview = noweda.read_eda(path, mode="large").head(len(values))
        actual = preview.astype("Int64").reset_index(drop=True)
        return True, actual.equals(expected.astype("Int64"))


def scaling(values):
    import pandas as pd
    from noweda.ml_utils import get_scaling_recommendation

    data = pd.Series([n for n in values if n is not None], dtype="int8")
    wide = get_scaling_recommendation(data.astype("int64"))
    narrow = get_scaling_recommendation(data)
    return wide.startswith("scale"), narrow.startswith("scale")


def class_labels(values):
    import matplotlib.pyplot as plt
    import pandas as pd
    import noweda  # noqa: F401

    prefix = "customer_segment_version"
    classes = [prefix + "2"] * 3 + [prefix + " 2"] * 2
    frame = pd.DataFrame({"score": values[:5], "group": classes})
    fig = frame.viz_eda(target="group", max_plots=1)["figures"][0]
    labels = [label.get_text() for label in fig.axes[0].get_xticklabels()]
    plt.close(fig)
    return len(set(classes)), len(set(labels))


@dataclass(frozen=True)
class Check:
    probe: Callable
    title: str
    area: str
    measure: str
    impact: str
    source: str
    related: str


ANALYSIS = "Statistics or data comparison"
CHECKS = {
    "missing-count": Check(
        missing_count, "missing_eda returns the wrong number of missing integers",
        ANALYSIS, "Missing rows", "An incorrect count can hide gaps in a measurement.",
        "noweda/accessor.py", r"missing_eda.{0,24}(?:miscount|integer|wrong)|missing (?:integer|value) counts?"),
    "duplicate-count": Check(
        repeated_rows, "report_eda miscounts duplicate rows with nullable integers",
        "Reports or command line", "Duplicate rows after the first occurrence",
        "A cleanup decision based on this report could discard valid rows.",
        "noweda/plugins/duplicates.py", r"(?:miscount|incorrect|wrong).{0,20}duplicat|duplicat.{0,45}(?:nullable|int8)"),
    "stale-report-count": Check(
        updated_count, "report_eda shows a stale count after editing a nullable integer",
        ANALYSIS, "Non-missing rows after the edit",
        "A second report can give the wrong impression that an edit had no effect.",
        "noweda/accessor.py", r"(?:cached?|stale|refresh).*nullable|nullable.*(?:cached?|stale|refresh)"),
    "csv-preview": Check(
        csv_preview, "Large-mode CSV preview changes numeric rows",
        "Reading files or large mode", "Preview matches the original rows and columns",
        "A preview should preserve the order, values and missing entries in this CSV.",
        "noweda/large.py", r"(?:csv|large.mode).{0,30}(?:numeric (?:rows|values)|nullable integers)"),
    "integer-scaling": Check(
        scaling, "Integer width changes the scaling advice for identical numbers",
        "Model guidance", "Scaling recommended for int64 (expected) and int8 (actual)",
        "Storing the same measurements in a smaller integer type changes the modeling advice.",
        "noweda/ml_utils.py", r"scaling.{0,65}(?:integer|int8|overflow)|(?:integer|int8|overflow).{0,65}scaling"),
    "class-labels": Check(
        class_labels, "Different long class names look identical on the target chart",
        "Charts", "Distinct class labels",
        "Readers cannot tell which bar belongs to which group.",
        "noweda/visualization.py", r"long class (?:names|labels)|(?:truncat|identical).{0,40}class labels"),
}


def valid_values(values):
    return (type(values) is list and 5 <= len(values) <= 12
            and all(n is None or (type(n) is int and -128 <= n <= 127) for n in values)
            and sum(n is not None for n in values) >= 3)


def cases(day, suggestions=""):
    rng = random.Random(day)
    rows = [[-100, -50, 0, 50, 100], [None, 0, 0, None, 127], [-128, 127, -128, 1, 1]]
    for size in range(5, 13):
        pool = [rng.randint(-128, 127) for _ in range(4)]
        rows.append(pool[:3] + rng.choices(pool + [None], k=size - 3))
    if suggestions:
        extra = json.loads(suggestions)["cases"]
        if type(extra) is not list or len(extra) > 5 or not all(map(valid_values, extra)):
            raise ValueError("Invalid synthetic cases")
        rows.extend(extra)
    return rows


def scan(rows):
    findings = {}
    for key, check in CHECKS.items():
        for values in rows:
            expected, actual = check.probe(values.copy())
            if actual == expected:
                continue
            if check.probe(values.copy()) != (expected, actual):
                raise RuntimeError("Inconsistent result from " + key)
            findings[key] = [values, expected, actual]
            break
    return findings


def main():
    import duckdb
    import matplotlib
    import pandas as pd
    import noweda

    day = date.today().isoformat()
    try:
        rows = cases(day, os.getenv("CODEX_CASES"))
    except (ValueError, KeyError, TypeError, RecursionError):
        print("::warning::Ignoring invalid optional inputs and running the built-in cases.")
        rows = cases(day)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        findings = scan(rows)
    print(f"Checked {len(CHECKS)} behaviors with up to {len(rows)} inputs each.")
    print("Repeated differences:", ", ".join(findings) or "none")
    report = {
        "versions": [platform.python_version(), noweda.__version__, pd.__version__,
                     matplotlib.__version__, duckdb.__version__],
        "findings": findings,
    }
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
            print("report=" + json.dumps(report), file=stream)
    else:
        print(json.dumps(report))


if __name__ == "__main__":
    main()
