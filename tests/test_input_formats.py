import gzip
import sys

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
