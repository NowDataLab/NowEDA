import gzip
import subprocess
import sys
from zipfile import ZipFile

import pandas as pd
import pytest

from noweda import cli, read_chunked_eda, read_eda


def test_cli_xml(tmp_path, monkeypatch, capsys):
    source = tmp_path / "data.xml"
    output = tmp_path / "export.json"
    monkeypatch.setattr(sys, "argv", ["noweda", str(source), "--json", str(output)])
    source.write_text("<data><row></data>")
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 2
    assert not output.exists()
    message = capsys.readouterr().err
    assert str(source) in message
    assert "Invalid XML" in message and "line 1" in message and "Traceback" not in message
    source.write_text("<data><row><x>12</x></row></data>")
    cli.main()
    assert output.is_file()


def test_cli_zip_without_workbook(tmp_path, monkeypatch, capsys):
    source = tmp_path / "orders.xlsx"
    with ZipFile(source, "w") as archive:
        archive.writestr("readme.txt", "no workbook")
    output = tmp_path / "result.json"
    output.write_text("previous report")
    html = tmp_path / "result.html"
    monkeypatch.setattr(sys, "argv", ["noweda", str(source), "--json", str(output), "--html", str(html)])

    with pytest.raises(SystemExit) as exit_info:
        cli.main()

    assert exit_info.value.code == 2
    message = capsys.readouterr().err
    assert repr(str(source)) in message
    assert "not a valid workbook" in message
    assert "Traceback" not in message and "io.excel.zip.reader" not in message
    assert output.read_text() == "previous report"
    assert not html.exists()


def test_excel_keeps_unrelated_option_errors(tmp_path, monkeypatch):
    def invalid_option(*args, **kwargs):
        raise pd.errors.OptionError("No such keys(s): 'io.excel.xlsx.reader'")

    source = tmp_path / "orders.xlsx"
    source.touch()
    monkeypatch.setattr(pd, "read_excel", invalid_option)
    with pytest.raises(pd.errors.OptionError, match="io.excel.xlsx.reader"):
        read_eda(source)


def test_excel_keeps_converter_key_error(tmp_path):
    source = tmp_path / "orders.xlsx"
    pd.DataFrame({"amount": [12]}).to_excel(source, index=False)

    def convert(value):
        raise KeyError("zip")

    with pytest.raises(KeyError, match="zip"):
        read_eda(source, converters={"amount": convert})


def test_cli_truncated_excel(tmp_path):
    valid = tmp_path / "valid.xlsx"
    damaged = tmp_path / "cut.xlsx"
    output = tmp_path / "result.json"
    pd.DataFrame({"amount": [12, 24]}).to_excel(valid, index=False)
    damaged.write_bytes(valid.read_bytes()[:-16])

    command = [sys.executable, "-c", "from noweda.cli import main; main()"]
    result = subprocess.run(
        [*command, str(damaged), "--json", str(output)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 2, result.stderr
    assert repr(str(damaged)) in result.stderr
    assert "Could not analyze" in result.stderr
    assert "Traceback" not in result.stderr
    assert not output.exists()

    result = subprocess.run(
        [*command, str(valid), "--json", str(output)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert output.is_file()


@pytest.mark.parametrize("name", ["data.json", "data.jsonl"])
def test_chunked_json_contract(tmp_path, name):
    path = tmp_path / name
    for blank in ("", " \n \t"):
        path.write_text(blank)
        assert read_chunked_eda(path).empty
        assert list(read_chunked_eda(path, concat=False)) == []
    path.write_text(" " * 5000 + '[{"x":1},{"x":2}]')
    with pytest.raises(ValueError, match="read_eda"):
        read_chunked_eda(path)
    with pytest.raises(ValueError, match="read_eda"):
        list(read_chunked_eda(path, concat=False))
    assert read_eda(path, lines=False)["x"].tolist() == [1, 2]
    path.write_text('{"x":1}\n{"x":2}\n')
    assert read_chunked_eda(path, chunksize=1)["x"].tolist() == [1, 2]
    assert len(list(read_chunked_eda(path, concat=False, chunksize=1))) == 2


def test_chunked_json_respects_compression(tmp_path):
    path = tmp_path / "compressed.jsonl"
    path.write_bytes(gzip.compress(b'{"x":1}\n{"x":2}\n'))
    assert read_chunked_eda(path, chunksize=1, compression="gzip")["x"].tolist() == [1, 2]
    reader = read_chunked_eda(path, chunksize=1, concat=False, compression="gzip")
    assert [chunk["x"].iloc[0] for chunk in reader] == [1, 2]

    path.write_bytes(gzip.compress(b' [{"x":1}]'))
    with pytest.raises(ValueError, match="read_eda"):
        read_chunked_eda(path, compression="gzip")

    path.write_bytes(gzip.compress(b" "))
    assert read_chunked_eda(path, compression="gzip").empty
