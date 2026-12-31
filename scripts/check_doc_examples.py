"""Run selected offline documentation examples against the active NowEDA install.

These snippets execute as Python tests. Only select self-contained sections
with deterministic data, and run this check in an unprivileged job.
"""

from ast import literal_eval
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory


DOCS = Path(__file__).resolve().parents[1] / "docs"
STANDALONE = "Using This Plugin Standalone"


def block(page, heading, language="python"):
    """Require one matching fence under an explicitly selected level-two heading."""
    text = page.read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    sections = [body for title, body in zip(parts[1::2], parts[2::2]) if title == heading]
    if len(sections) != 1:
        raise ValueError(f"{page}: expected one section {heading!r}, found {len(sections)}")
    fences = re.findall(r"^```([^\n]*)\n(.*?)^```[ \t]*$", sections[0], re.M | re.S)
    matches = [body for tag, body in fences if tag.strip() == language]
    if len(matches) != 1 or not matches[0].strip():
        raise ValueError(f"{page} [{heading}]: expected one nonempty {language!r} block")
    return matches[0]


def run(page, heading, namespace=None):
    source = block(page, heading)
    output = StringIO()
    with redirect_stdout(output):
        exec(compile(source, f"{page} [{heading}]", "exec"), {} if namespace is None else namespace)
    return source, output.getvalue().strip()


def check_installation():
    page = DOCS / "installation.md"
    session = {}
    _, output = run(page, "Verify Installation", session)
    assert session["noweda"].__version__ in output.splitlines(), f"{page}: missing version"
    assert "Findings to review" in output, f"{page}: missing statistical report"


def check_plugins():
    for name in ("duplicates", "missing", "outliers", "pii"):
        page = DOCS / "plugins" / f"{name}.md"
        source, output = run(page, STANDALONE)
        # These examples show the printed dictionary in trailing comment lines.
        comments = []
        for line in reversed(source.rstrip().splitlines()):
            if not line.startswith("# "):
                break
            comments.append(line[2:])
        try:
            expected = literal_eval("\n".join(reversed(comments)))
            actual = literal_eval(output)
        except (SyntaxError, ValueError) as exc:
            raise ValueError(f"{page}: expected a printed dictionary and matching comments") from exc
        assert actual == expected, f"{page}: documented {expected!r}, got {actual!r}"

    page = DOCS / "plugins/schema.md"
    _, output = run(page, STANDALONE)
    expected = block(page, STANDALONE, language="")
    assert output.split() == expected.split(), f"{page}: unexpected column roles\n{output}"

    page = DOCS / "plugins/correlation.md"
    source, output = run(page, STANDALONE)
    # Compare the coefficients at the precision shown beside the print calls.
    expected = re.findall(r"^print\(.*\)\s*# ~?(-?\d+\.\d+)$", source, re.MULTILINE)
    assert len(expected) == 2, f"{page}: expected two annotated coefficients"
    actual = [float(line) for line in output.splitlines()]
    assert len(actual) == 2, f"{page}: expected two coefficients, got {output!r}"
    for value, label in zip(actual, expected):
        precision = len(label.split(".")[1])
        assert f"{value:.{precision}f}" == label, f"{page}: documented {label}, got {value}"


def check_csv_tutorial():
    page = DOCS / "tutorials/check-a-csv.md"
    sample = block(page, "1. Save the sample and install NowEDA", "csv")
    inspect = "2. Inspect the data"
    session = {}  # The two cells form one lesson.
    original = Path.cwd()
    with TemporaryDirectory(prefix="noweda-orders-") as folder:
        os.chdir(folder)
        try:
            Path("orders.csv").write_text(sample, encoding="utf-8")
            _, before = run(page, inspect, session)
            _, after = run(page, "3. Verify a cleanup", session)
        finally:
            os.chdir(original)
    for finding in block(page, inspect, "text").strip().splitlines():
        assert finding in before, f"{page}: missing finding {finding!r}"
    cleaned = session["cleaned_orders"]
    assert cleaned["order_id"].tolist() == [101, 102, 103], f"{page}: unexpected orders"
    assert "'total' is missing in 1 of 3 rows" in after, f"{page}: incorrect cleanup report"


def main():
    check_installation()
    check_plugins()
    check_csv_tutorial()
    print("Verified the installation example, six standalone plugins, and the CSV tutorial.")


if __name__ == "__main__":
    main()
