import gzip
import subprocess
import sys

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


@pytest.mark.parametrize("suffix", [".json", ".jsonl"])
@pytest.mark.parametrize("limit, expected_sizes", [
    (1, [1]), (1.0, [1]), (3, [2, 1]), (4, [2, 2]), (10, [2, 2, 1]),
])
def test_chunked_json_respects_row_limit(tmp_path, suffix, limit, expected_sizes):
    path = tmp_path / ("events" + suffix)
    path.write_text("".join('{"x":%d}\n' % value for value in range(5)))
    expected = read_eda(path, lines=True, nrows=limit)
    stream = read_chunked_eda(path, chunksize=2, nrows=limit, concat=False)

    chunks = list(stream)

    assert [len(chunk) for chunk in chunks] == expected_sizes
    pd.testing.assert_frame_equal(pd.concat(chunks, ignore_index=True), expected)
    pd.testing.assert_frame_equal(read_chunked_eda(path, chunksize=2, nrows=limit), expected)


def test_chunked_json_row_limit_stays_lazy(tmp_path, monkeypatch):
    path = tmp_path / "events.jsonl"
    path.write_text('{"x":0}\n{"x":1}\n{"x":2}\n{"x":3}\n')
    opened = []
    original = pd.read_json

    def tracked_reader(*args, **kwargs):
        opened.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(pd, "read_json", tracked_reader)
    stream = read_chunked_eda(path, chunksize=2, nrows=1, concat=False)
    assert not opened
    assert next(stream)["x"].tolist() == [0]
    assert opened
    with pytest.raises(StopIteration):
        next(stream)


def test_chunked_json_zero_row_limit(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text('{"x":1}\n{"x":2}\n')
    assert read_chunked_eda(path, chunksize=2, nrows=0).empty
    assert list(read_chunked_eda(path, chunksize=2, nrows=0, concat=False)) == []


def test_streamed_json_row_limit_counts_rows_before_yield(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text("".join('{"x":%d}\n' % value for value in range(5)))
    stream = read_chunked_eda(path, chunksize=2, nrows=3, concat=False)
    first = next(stream)
    assert len(first) == 2
    first.drop(first.index, inplace=True)
    assert [chunk["x"].tolist() for chunk in stream] == [[2]]
