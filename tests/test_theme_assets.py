from pathlib import Path
import subprocess
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pytest

from scripts import check_theme_assets


def test_theme_check_sets_local_asset_policy_before_loading_resources(tmp_path, monkeypatch):
    page = tmp_path / "index.html"
    page.write_text(
        '<html><head><link rel="stylesheet" href="assets/theme.css"></head>'
        '<body><img src="https://example.com/image.png"></body></html>',
        encoding="utf-8",
    )

    def run_chrome(command, **kwargs):
        fixture = Path(url2pathname(urlsplit(command[-1]).path))
        assert fixture.parent.resolve() == tmp_path.resolve()
        source = fixture.read_text(encoding="utf-8")
        assert source.index(check_theme_assets.LOCAL_ASSETS_ONLY) < source.index("assets/theme.css")
        assert source.index(check_theme_assets.MEASURE_VISIBILITY) < source.index("</body>")
        return subprocess.CompletedProcess(command, 0, '<img src="assets/dark.svg">')

    monkeypatch.setattr(subprocess, "run", run_chrome)
    assert check_theme_assets.load_docs_page(page, "chrome").images == [{"src": "assets/dark.svg"}]


def test_theme_check_timeout_names_the_page(tmp_path, monkeypatch):
    page = tmp_path / "index.html"
    page.write_text("<html><head></head><body></body></html>", encoding="utf-8")

    def run_chrome(command, **kwargs):
        raise subprocess.TimeoutExpired(command, timeout=kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", run_chrome)
    with pytest.raises(RuntimeError, match="Chrome timed out.*index.html"):
        check_theme_assets.load_docs_page(page, "chrome")
