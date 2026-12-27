from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest


SITE_PREFIX = "/NowEDA/"


class DocsRequestHandler(SimpleHTTPRequestHandler):
    def send_head(self):
        if not self.path.startswith(SITE_PREFIX):
            self.send_error(404)
            return None
        self.path = self.path[len(SITE_PREFIX) - 1:]
        return super().send_head()


def pytest_addoption(parser):
    parser.addoption("--site-dir", type=Path, default=Path("site"), help="Path to the built MkDocs site")


@pytest.fixture(scope="session")
def sandbox_url(pytestconfig):
    site = pytestconfig.getoption("--site-dir").resolve()
    if not (site / "try-noweda" / "index.html").is_file():
        pytest.fail(f"Build the MkDocs site before running the browser tests. Missing demo in {site}.")

    handler = partial(DocsRequestHandler, directory=site)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{SITE_PREFIX}try-noweda/"
        finally:
            server.shutdown()
            thread.join()
