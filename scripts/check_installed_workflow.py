"""Check an installed NowEDA wheel from the terminal and a Jupyter kernel."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from ipykernel.kernelspec import install
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager
import nbformat
from nbclient import NotebookClient
import pandas as pd

import noweda


def check_cli(folder):
    orders = pd.DataFrame({"order_id": range(100, 112), "total": range(20, 32)})
    csv_path = folder / "注文 data.csv"
    xlsx_path = folder / "注文 data.xlsx"
    orders.to_csv(csv_path, index=False)
    orders.to_excel(xlsx_path, index=False)

    executable = Path(sys.executable).with_name("noweda.exe" if os.name == "nt" else "noweda")
    assert executable.is_file(), "The wheel did not install the NowEDA command"
    # Model redirected Windows output with a legacy code page. Reports still use UTF-8.
    environment = dict(os.environ, PYTHONIOENCODING="cp1252")
    for source, options, analyzed_rows in (
        (csv_path, ["--mode", "large", "--sample", "5"], 5),
        (xlsx_path, [], 12),
    ):
        html_path = folder / f"{source.suffix[1:]} review.html"
        json_path = html_path.with_suffix(".json")
        console_path = html_path.with_suffix(".log")
        with console_path.open("wb") as output:
            subprocess.run(
                [str(executable), str(source), *options,
                 "--html", str(html_path), "--json", str(json_path)],
                cwd=folder, stdout=output, env=environment, check=True, timeout=90,
            )
        console = console_path.read_text(encoding="cp1252")
        html = html_path.read_text(encoding="utf-8")
        report = json.loads(json_path.read_text(encoding="utf-8"))
        assert "Findings to review" in console and "Findings to review" in html
        assert report["dimensions"] == {"rows": analyzed_rows, "columns": 2}
        if options:
            assert "Analyzed: 5 rows (sample-based findings)" in console
            assert "sample of 5 of 12 rows" in html
            assert report["large_mode"]["rows"] == 12
            assert report["large_mode"]["sample_rows"] == 5


def run_chart_notebook(notebook, manager, folder):
    setup = nbformat.v4.new_code_cell(
        "%matplotlib inline\n"
        "import os, sys\n"
        f"assert os.path.samefile(sys.executable, {sys.executable!r})"
    )
    notebook.cells.insert(0, setup)
    client = NotebookClient(notebook, km=manager, timeout=90,
                            resources={"metadata": {"path": str(folder)}})
    client.execute(cleanup_kc=True)
    chart_count = sum("image/png" in output.get("data", {})
                      for cell in notebook.cells for output in cell.get("outputs", []))
    assert chart_count >= 2, f"Expected two inline charts, got {chart_count}"


def check_notebooks(repository, folder):
    sample = repository / "examples/customers.csv"
    shutil.copyfile(sample, folder / "customers.csv")
    tutorial = (repository / "docs/examples/basic-eda.md").read_text(encoding="utf-8")
    examples = re.findall(r"^```python\n(.*?)^```", tutorial, re.M | re.S)
    assert examples, "Could not find runnable examples in the beginner tutorial"
    notebook = nbformat.v4.new_notebook(
        cells=[nbformat.v4.new_code_cell(example) for example in examples]
    )
    kernel_name = "noweda-wheel-smoke"
    kernel_path = Path(install(prefix=str(folder / "kernel"), kernel_name=kernel_name))
    specs = KernelSpecManager(kernel_dirs=[str(kernel_path.parent)])
    manager = KernelManager(kernel_name=kernel_name, kernel_spec_manager=specs)
    run_chart_notebook(notebook, manager, folder)
    html = (folder / "customer-review.html").read_text(encoding="utf-8")
    assert "4,975 rows and 5 columns analyzed" in html

    (folder / "examples").mkdir()
    shutil.copyfile(sample, folder / "examples/customers.csv")
    notebook = nbformat.read(repository / "playground.ipynb", as_version=4)
    manager = KernelManager(kernel_name=kernel_name, kernel_spec_manager=specs)
    run_chart_notebook(notebook, manager, folder)
    print("Passed the beginner playground from the built wheel.")


def check_browser(chrome_driver, report):
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By

    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    with webdriver.Chrome(service=Service(str(chrome_driver)), options=options) as browser:
        browser.set_page_load_timeout(30)
        browser.get(report.as_uri())
        assert browser.title == "NowEDA Report"
        findings = browser.find_element(By.ID, "findings")
        assert findings.is_displayed() and "Findings to review" in findings.text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome-driver", type=Path, help="Check the exported HTML in Chrome")
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    assert Path(noweda.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), (
        "Run this check in the environment where the wheel was installed"
    )
    with TemporaryDirectory(prefix="noweda wheel ") as directory:
        folder = Path(directory)
        check_cli(folder)
        print("Passed CSV and Excel, Unicode paths, redirected CLI output, and report exports.")
        check_notebooks(repository, folder)
        print("Passed all tutorial cells, inline chart rendering, and HTML export.")
        if args.chrome_driver is not None:
            check_browser(args.chrome_driver, folder / "customer-review.html")
            print("Passed opening the exported tutorial report in Chrome.")


if __name__ == "__main__":
    main()
