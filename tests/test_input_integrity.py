import os
import sys

import pytest

from noweda import cli, read_eda


@pytest.mark.parametrize("alias", ["relative", "same", "symlink", "hardlink", "outputs", "json"])
def test_export_collision_preserves_files(tmp_path, monkeypatch, capsys, alias):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "data.csv"
    source.write_text("x\n1\n")
    output = tmp_path / "report"
    html = str(output)
    if alias == "relative":
        html = "./data.csv"
    elif alias == "same":
        html = str(source)
    elif alias == "symlink":
        try:
            output.symlink_to(source)
        except OSError:
            pytest.skip("Symlink privileges unavailable")
    elif alias == "hardlink":
        os.link(source, output)
    json_path = "report" if alias == "outputs" else "other.json"
    if alias == "json":
        json_path = str(source)
    monkeypatch.setattr(sys, "argv", ["noweda", str(source), "--html", html, "--json", json_path])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 2
    assert "same file" in capsys.readouterr().err
    assert source.read_text() == "x\n1\n"
    if alias != "json":
        assert not (tmp_path / json_path).exists()
    else:
        assert not output.exists()


def test_distinct_paths(tmp_path, monkeypatch):
    source = tmp_path / "data.csv"
    source.write_text("x\n1\n")
    html, report = tmp_path / "report.html", tmp_path / "report.json"
    monkeypatch.setattr(sys, "argv", ["noweda", str(source), "--html", str(html), "--json", str(report)])
    cli.main()
    assert source.read_text() == "x\n1\n"
    assert "NowEDA" in html.read_text(encoding="utf-8")
    assert "dimensions" in report.read_text(encoding="utf-8")


@pytest.mark.parametrize("replace", [False, True])
def test_large_mode_refuses_stale_source(tmp_path, replace):
    source = tmp_path / "data.csv"
    source.write_text("x\n1\n2\n")
    data = read_eda(source, mode="large")
    assert data.shape == (2, 1)
    assert data.report_eda()["dimensions"]["rows"] == 2
    assert data.head()["x"].tolist() == [1, 2]
    updated = tmp_path / "new.csv" if replace else source
    updated.write_text("y\n3\n4\n" if replace else "y\n3\n4\n5\n")
    if replace:
        updated.replace(source)
    for check in (data.head, data.report_eda, lambda: data.shape, lambda: data.columns):
        with pytest.raises(ValueError, match="Reopen"):
            check()
    assert "y" in read_eda(source, mode="large").columns
