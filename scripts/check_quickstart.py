"""Run the published quick starts against an installed NowEDA wheel."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def run_examples():
    pandas_compare = pd.DataFrame.compare
    import noweda

    assert Path(noweda.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), (
        "Run this check in the environment where the wheel was installed"
    )
    assert pd.DataFrame.compare is pandas_compare
    df = pd.DataFrame({"email": ["example@example.org"]})
    assert df.summary_eda()["pii"]["email"]["email"] == 1
    measurements = pd.DataFrame({
        "input": [float(i) for i in range(80)],
        "result": [2 * i + 13 * (i % 7) for i in range(80)],
    })
    charts = measurements.viz_eda(target="result", max_plots=3)
    assert charts["figures"] and charts["diagnostic_models"]
    assert noweda.__version__

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quick_start = readme.split("## Quick start\n", 1)[1].split("\n## ", 1)[0]
    readme_examples = re.findall(r"^```python\n(.*?)^```", quick_start, re.MULTILINE | re.DOTALL)
    assert len(readme_examples) == 3
    notebook = {}
    for example in readme_examples:
        exec(compile(example, "README.md Quick start", "exec"), notebook)

    guide = (ROOT / "docs/quickstart.md").read_text(encoding="utf-8")
    example, = re.findall(r"^```python\n(.*?)^```", guide, re.MULTILINE | re.DOTALL)
    exec(compile(example, "docs/quickstart.md", "exec"), {})

    tutorial_path = "docs/examples/basic-eda.md"
    tutorial = (ROOT / tutorial_path).read_text(encoding="utf-8")
    lesson = {}
    for example in re.findall(r"^```python\n(.*?)^```", tutorial, re.MULTILINE | re.DOTALL):
        exec(compile(example, tutorial_path, "exec"), lesson)
    assert lesson["cleaned"].shape == (4975, 5)
    assert lesson["cleaned"]["last_login_timestamp"].isna().sum() == 262
    assert lesson["charts"]["plots_generated"] == 2
    assert any(
        diagnostic["model"] == "logistic_regression"
        for diagnostic in lesson["charts"]["diagnostic_models"]
    )
    assert "<html" in Path("customer-review.html").read_text(encoding="utf-8")

    executable = Path(sys.executable).with_name("noweda.exe" if os.name == "nt" else "noweda")
    subprocess.run([str(executable), "customers.csv", "--html", "report.html"], check=True)
    assert "<html" in Path("report.html").read_text(encoding="utf-8")


def main():
    original_directory = Path.cwd()
    with TemporaryDirectory(prefix="noweda-quickstart-") as folder:
        shutil.copyfile(ROOT / "examples/customers.csv", Path(folder) / "customers.csv")
        os.chdir(folder)
        try:
            run_examples()
        finally:
            os.chdir(original_directory)
    print("Verified the README quick start, docs quick start, and customer tutorial.")


if __name__ == "__main__":
    main()
