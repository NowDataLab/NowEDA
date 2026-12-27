"""Verify the light and dark images shipped in the docs and README."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urljoin, urlsplit


DOCS_PAIRS = (
    ("index.html", "assets/noweda-monogram-light.svg", "assets/noweda-monogram.svg"),
    ("index.html", "assets/noweda-wordmark-light.svg", "assets/noweda-wordmark-dark.svg"),
    (
        "tutorials/index.html",
        "tutorials/assets/nowdatalab-avatar-light.svg",
        "tutorials/assets/nowdatalab-avatar.png",
    ),
    (
        "examples/basic-eda/index.html",
        "assets/churn-chart-light.png",
        "assets/churn-chart-dark.png",
    ),
    (
        "tutorials/explore-customer-churn/index.html",
        "assets/churn-chart-light.png",
        "assets/churn-chart-dark.png",
    ),
)

# In the README, the img is also the fallback for renderers that strip source.
README_PAIRS = (
    (
        "",
        "docs/assets/noweda-wordmark-light.svg",
        "docs/assets/noweda-wordmark-dark.svg",
        "docs/assets/noweda-wordmark-fallback.svg",
    ),
    (
        "",
        "docs/assets/churn-chart-light.png",
        "docs/assets/churn-chart-dark.png",
        "docs/assets/churn-chart-light.png",
    ),
    (
        "",
        "docs/assets/readme-report-preview-light.png",
        "docs/assets/readme-report-preview-dark.png",
        "docs/assets/readme-report-preview-light.png",
    ),
    (
        "(max-width: 560px) and ",
        "docs/assets/readme-report-preview-mobile-light.png",
        "docs/assets/readme-report-preview-mobile-dark.png",
        "docs/assets/readme-report-preview-light.png",
    ),
)

LOCAL_ASSETS_ONLY = (
    '<meta http-equiv="Content-Security-Policy" '
    'content="default-src file: data: \'unsafe-inline\'">'
)

MEASURE_VISIBILITY = """<script>
const original = document.body.dataset.mdColorScheme;
for (const [mode, scheme] of [["light", "default"], ["dark", "slate"]]) {
  document.body.dataset.mdColorScheme = scheme;
  for (const image of document.images) {
    image.dataset[mode + "Visible"] = getComputedStyle(image).display !== "none";
  }
}
document.body.dataset.mdColorScheme = original;
</script>"""


class Images(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.images = []
        self.pictures = []
        self.picture = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "picture":
            self.picture = {}
        elif tag == "source" and self.picture is not None and "srcset" in attrs:
            self.picture[attrs.get("media")] = attrs["srcset"]
        elif tag == "img" and "src" in attrs:
            self.images.append(attrs)
            if self.picture is not None:
                self.picture["fallback"] = attrs["src"]

    def handle_endtag(self, tag):
        if tag == "picture" and self.picture is not None:
            self.pictures.append(self.picture)
            self.picture = None


def verify_files(root, light, dark):
    assert (root / light).is_file(), f"Missing light image: {light}"
    assert (root / dark).is_file(), f"Missing dark image: {dark}"
    assert (root / light).read_bytes() != (root / dark).read_bytes(), (
        f"Light and dark images have identical contents: {light}, {dark}"
    )


def load_docs_page(path, chrome):
    source = path.read_text(encoding="utf-8")
    if chrome is None:
        return Images(source)

    # Keep the fixture beside the page so local stylesheets and images resolve.
    source = source.replace("<head>", f"<head>\n{LOCAL_ASSETS_ONLY}", 1)
    source = source.replace("</body>", f"{MEASURE_VISIBILITY}</body>", 1)
    profile = tempfile.mkdtemp(prefix="noweda-theme-chrome-")
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix=".html", dir=path.parent
        ) as fixture:
            fixture.write(source)
            fixture.flush()
            result = subprocess.run(
                [
                    chrome, "--headless", "--no-sandbox", "--disable-background-networking",
                    "--no-first-run", f"--user-data-dir={profile}", "--dump-dom",
                    Path(fixture.name).resolve().as_uri(),
                ],
                capture_output=True, text=True, timeout=30, check=True,
            )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Chrome timed out while checking light and dark assets in {path}") from exc
    finally:
        # A timed-out Chrome subprocess can briefly retain files in the profile.
        shutil.rmtree(profile, ignore_errors=True)
    return Images(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, default=Path("site"))
    parser.add_argument("--chrome", help="Chrome executable for checking rendered visibility")
    args = parser.parse_args()
    site = args.site_dir
    repository = Path(__file__).resolve().parents[1]
    pages = {}
    for page, light, dark in DOCS_PAIRS:
        if page not in pages:
            pages[page] = load_docs_page(site / page, args.chrome)
        image_paths = {}
        for image in pages[page].images:
            url = urlsplit(urljoin(f"/{page}", image["src"]))
            if not url.netloc:
                image_paths.setdefault((url.path.lstrip("/"), url.fragment), []).append(image)
        for mode, asset, opposite in (("light", light, "dark"), ("dark", dark, "light")):
            images = image_paths.get((asset, f"only-{mode}"))
            assert images, f"{page} does not show {asset} in {mode} mode"
            if args.chrome:
                assert all(
                    image.get(f"data-{mode}-visible") == "true"
                    and image.get(f"data-{opposite}-visible") == "false"
                    for image in images
                ), f"{page} does not switch {asset} correctly"
        verify_files(site, light, dark)

    pictures = Images((repository / "README.md").read_text(encoding="utf-8")).pictures
    for media_prefix, light, dark, fallback in README_PAIRS:
        matching = [picture for picture in pictures if picture.get("fallback") == f"./{fallback}"]
        assert len(matching) == 1, f"README needs one picture with the fallback {fallback}"
        picture = matching[0]
        dark_source = picture.get(f"{media_prefix}(prefers-color-scheme: dark)")
        light_source = picture.get(f"{media_prefix}(prefers-color-scheme: light)", picture["fallback"])
        assert dark_source == f"./{dark}", f"README dark image: {dark}"
        assert light_source == f"./{light}", f"README light image: {light}"
        verify_files(repository, light, dark)
        assert (repository / fallback).is_file(), f"Missing README fallback: {fallback}"

    print(f"Verified {len(DOCS_PAIRS)} docs image pairs and {len(README_PAIRS)} README image pairs.")


if __name__ == "__main__":
    main()
