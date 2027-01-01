from pathlib import Path
import shutil

import pandas as pd
import pytest

from scripts import check_doc_examples as examples


def test_published_examples_leave_local_data_untouched(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    orders = tmp_path / "orders.csv"
    orders.write_text("existing orders", encoding="utf-8")
    examples.main()
    assert Path.cwd() == tmp_path.resolve()
    assert orders.read_text(encoding="utf-8") == "existing orders"


def test_run_selects_only_requested_python_and_starts_fresh(tmp_path):
    page = tmp_path / "example.md"
    page.write_text(
        "## First\n```python\nvalue = 7\n```\n"
        "## Second\n```bash\nexit 1\n```\n"
        "```python\nprint(globals().get('value', 'fresh'))\n```\n"
        "## Other\n```python\nraise RuntimeError\n```\n",
        encoding="utf-8",
    )
    lesson = {}
    examples.run(page, "First", lesson)
    assert examples.run(page, "Second", lesson)[1] == "7"
    assert examples.run(page, "Second")[1] == "fresh"


@pytest.mark.parametrize("count", [0, 2])
def test_missing_or_ambiguous_example_fails_before_execution(tmp_path, count):
    page = tmp_path / "example.md"
    page.write_text(
        "## Example\n" + "```python\nraise RuntimeError\n```\n" * count,
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="example.md.*Example.*python"):
        examples.run(page, "Example")


@pytest.mark.parametrize(("name", "old", "stale"), [
    ("correlation", "# ~0.77", "# ~0.87"),
    ("duplicates", "'duplicate_rows': 1", "'duplicate_rows': 2"),
    ("schema", "→ datetime", "→ numeric"),
])
def test_plugin_output_drift_identifies_the_guide(tmp_path, monkeypatch, name, old, stale):
    plugins = tmp_path / "plugins"
    shutil.copytree(examples.DOCS / "plugins", plugins)
    page = plugins / f"{name}.md"
    page.write_text(page.read_text(encoding="utf-8").replace(old, stale), encoding="utf-8")
    monkeypatch.setattr(examples, "DOCS", tmp_path)
    with pytest.raises(AssertionError, match=page.name):
        examples.check_plugins()


def test_plugin_explanation_before_output_is_not_part_of_expected_dictionary(tmp_path, monkeypatch):
    plugins = tmp_path / "plugins"
    shutil.copytree(examples.DOCS / "plugins", plugins)
    page = plugins / "duplicates.md"
    source = page.read_text(encoding="utf-8")
    page.write_text(source.replace("print(result)", "# Inspect duplicate rows\nprint(result)"), encoding="utf-8")
    monkeypatch.setattr(examples, "DOCS", tmp_path)
    examples.check_plugins()


def test_csv_tutorial_reads_the_published_sample(tmp_path, monkeypatch):
    tutorials = tmp_path / "tutorials"
    tutorials.mkdir()
    page = tutorials / "check-a-csv.md"
    source = (examples.DOCS / "tutorials" / page.name).read_text(encoding="utf-8")
    page.write_text(source.replace("103,,web", "103,12,web"), encoding="utf-8")
    monkeypatch.setattr(examples, "DOCS", tmp_path)
    with pytest.raises(AssertionError, match="check-a-csv.md.*missing finding"):
        examples.check_csv_tutorial()


@pytest.mark.parametrize(("data", "expected"), [
    (pd.DataFrame(columns=["qty"]), ["qty                  unavailable"]),
    (pd.DataFrame({0: [1, None, 3]}), ["0                    33.3%  ██████"]),
    (pd.DataFrame({"id": [1, 2], "email": [None, "a@example.org"]}), [
        "email                50.0%  ██████████", "id                    0.0%",
    ]),
])
def test_missing_guide_draws_bars_for_empty_and_numbered_tables(data, expected):
    page = examples.DOCS / "plugins" / "missing.md"
    _, output = examples.run(page, "How to Use the Results", {"df": data})
    assert [line.rstrip() for line in output.splitlines()][-len(expected):] == expected
