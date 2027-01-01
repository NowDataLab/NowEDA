"""Prepare and check the README used as the PyPI project description."""

import argparse
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree


if __package__:
    from .changelog import current_version
else:
    from changelog import current_version


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_FILES = "https://raw.githubusercontent.com/NowDataLab/NowEDA/"
RAW_REPOSITORY = f"{REPOSITORY_FILES}main/"
DOCS_ASSETS = "https://nowdatalab.github.io/NowEDA/assets/"
LOCAL_ASSET = r"(?:\./)?((?:docs/assets|assets|examples)/)"
ASSET_LINK = re.compile(r"""(\]\(|\b(?:src|href)\s*=\s*['"])""" + LOCAL_ASSET, re.IGNORECASE)
SRCSET = re.compile(r"""(\bsrcset\s*=\s*)(['"])(.*?)\2""", re.IGNORECASE | re.DOTALL)
SRCSET_CANDIDATE = re.compile(r"^(\s*)" + LOCAL_ASSET)
DOWNLOADS_COLOR = "7858b2"
DOWNLOADS_IMAGE = f"https://img.shields.io/pepy/dt/noweda?color={DOWNLOADS_COLOR}"
LIVE_BADGE = f"{DOCS_ASSETS}pypi-version.svg"
README_BADGES = (
    ("pypi version", LIVE_BADGE,
     "https://pypi.org/project/noweda/", "NowEDA version on PyPI"),
    ("downloads", DOWNLOADS_IMAGE,
     "https://pepy.tech/projects/noweda", "Total NowEDA downloads from PyPI"),
    ("python", f"{RAW_REPOSITORY}docs/assets/python-versions.svg",
     "https://nowdatalab.github.io/NowEDA/installation/", "Supported Python versions"),
    ("license", f"{RAW_REPOSITORY}docs/assets/package-license.svg",
     "https://github.com/NowDataLab/NowEDA/blob/main/LICENSE", "Package license"),
)
README_IMAGES = (
    "noweda-wordmark-fallback.svg",
    "readme-report-preview-light.png",
    "churn-chart-light.png",
    *(src.rsplit("/", 1)[-1] for _, src, _, _ in README_BADGES if src.startswith(RAW_REPOSITORY)),
)
SVG_NAMESPACE = "{http://www.w3.org/2000/svg}"


def package_version():
    return ".".join(map(str, current_version(ROOT)))


def badge_url(asset_root):
    if asset_root == RAW_REPOSITORY:
        return LIVE_BADGE
    return f"https://nowdatalab.github.io/NowEDA/badges/{package_version()}.svg"


def use_public_links(text, asset_root=RAW_REPOSITORY):
    def pin_path(match):
        return f"{match[1]}{asset_root}{match[2]}"

    def pin_srcset(match):
        paths = ",".join(SRCSET_CANDIDATE.sub(pin_path, candidate) for candidate in match[3].split(","))
        return f"{match[1]}{match[2]}{paths}{match[2]}"

    text = text.replace(RAW_REPOSITORY, asset_root)
    text = text.replace(DOCS_ASSETS, f"{asset_root}docs/assets/")
    text = text.replace(f"{asset_root}docs/assets/pypi-version.svg", badge_url(asset_root))
    return SRCSET.sub(pin_srcset, ASSET_LINK.sub(pin_path, text))


def release_assets():
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=ROOT, text=True,
    ).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("The PyPI README needs a full Git commit SHA.")
    tracked = subprocess.check_output(
        ["git", "ls-tree", "-rz", "--name-only", revision], cwd=ROOT, text=True,
    ).split("\0")
    return f"{REPOSITORY_FILES}{revision}/", set(tracked) - {""}


class ReadmeAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()
        self.images = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"img", "source"}:
            if attributes.get("src"):
                self.urls.add(attributes["src"])
                if tag == "img":
                    self.images.add(attributes["src"])
            for candidate in (attributes.get("srcset") or "").split(","):
                if candidate.strip():
                    self.urls.add(candidate.split()[0])
            if tag == "img" and not (attributes.get("src") or attributes.get("srcset")):
                self.urls.add("")
        elif tag == "a" and (attributes.get("href") or "").startswith((REPOSITORY_FILES, DOCS_ASSETS)):
            self.urls.add(attributes["href"])


def check_asset_urls(source, rendered, asset_root, tracked):
    source_assets = ReadmeAssets()
    rendered_assets = ReadmeAssets()
    # PyPI can strip the picture sources. Check those as well as rendered Markdown images.
    source_assets.feed(source)
    rendered_assets.feed(rendered)
    for url in sorted((source_assets.urls | rendered_assets.urls) - {DOWNLOADS_IMAGE}):
        if url.startswith("https://nowdatalab.github.io/NowEDA/badges/") and url == badge_url(asset_root):
            continue
        if not url.startswith(asset_root):
            raise ValueError(f"PyPI README asset must use the release commit URL: {url!r}")
        relative = unquote(urlsplit(url[len(asset_root):]).path)
        if relative not in tracked:
            raise ValueError(f"PyPI README asset is missing from the release commit: {relative!r}")
    return rendered_assets.images


def check_required_images(images, asset_root):
    missing = [name for name in README_IMAGES if f"{asset_root}docs/assets/{name}" not in images]
    if missing:
        raise ValueError(f"Missing required PyPI README images: {', '.join(missing)}.")


def render_pypi_readme(text, asset_root, tracked):
    from readme_renderer.markdown import render

    html = render(text)
    assert html is not None, "Could not render the README as PyPI Markdown"
    images = check_asset_urls(text, html, asset_root, tracked)
    check_required_images(images, asset_root)
    check_readme_badges(html, asset_root)
    return html


def check_readme_badges(html, asset_root=RAW_REPOSITORY):
    paragraphs = re.findall(r"<p\b[^>]*>(.*?)</p>", use_public_links(html, asset_root), flags=re.DOTALL)
    sources = [badge_url(asset_root) if src == LIVE_BADGE else src.replace(RAW_REPOSITORY, asset_root)
               for _, src, _, _ in README_BADGES]
    badge_row = next((paragraph for paragraph in paragraphs if any(src in paragraph for src in sources)), "")
    badges = re.findall(r"<a\b([^>]*)>\s*<img\b([^>]*)>\s*</a>", badge_row)
    assert len(badges) == len(README_BADGES), "Keep the four badges together in the README badge row."
    for (link, image), (label, _, href, alt), src in zip(badges, README_BADGES, sources):
        assert f' src="{src}"' in image, f"Invalid image or position for the {label} badge."
        assert f' href="{href}"' in link, f"Invalid link for the {label} badge."
        assert f' alt="{alt}"' in image, f"Invalid alternative text for the {label} badge."


def check_badge_svg(label, svg):
    badge = ElementTree.fromstring(svg)
    assert badge.tag == f"{SVG_NAMESPACE}svg", f"The {label} badge must be an SVG image."
    displayed_text = {"".join(text.itertext()).strip() for text in badge.iter(f"{SVG_NAMESPACE}text")}
    if label != "downloads":
        title = badge.findtext(f"{SVG_NAMESPACE}title", default="")
        prefix = f"{label} "
        value = title[len(prefix):].strip()
        assert title.startswith(prefix) and value, f"Missing value on the {label} badge."
        assert {label, value} <= displayed_text, f"The {label} badge must display its label and value."
        return

    accessible_label = badge.get("aria-label", "")
    count = re.fullmatch(r"downloads: (\d+(?:[.,]\d+)*[kMGTPE]?)", accessible_label, flags=re.IGNORECASE)
    assert count, (
        f"The downloads badge did not report a numeric total: {accessible_label!r}."
    )
    assert {"downloads", count[1]} <= displayed_text, "The downloads badge must display its label and total."
    assert any(element.get("fill") == f"#{DOWNLOADS_COLOR}" for element in badge.iter()), (
        "The downloads badge must use lavender for the count."
    )


def check_readme(text, site, site_url, asset_root, tracked):
    html = render_pypi_readme(text, asset_root, tracked)
    latest = (site / "assets/pypi-version.svg").read_bytes()
    assert latest == (site / "badges" / f"{package_version()}.svg").read_bytes()
    check_badge_svg("pypi version", latest)
    for image in README_IMAGES:
        assert (site / "assets" / image).is_file(), image
    for page in ("tutorials", "examples/basic-eda", "try-noweda"):
        assert f'href="{urljoin(site_url, f"{page}/")}"' in html, page
        assert (site / page / "index.html").is_file(), page

    sandbox = site / "try-noweda" / "index.html"
    assert 'id="sandbox-run"' in sandbox.read_text(encoding="utf-8")
    assert (site / "assets/javascripts/sandbox-worker.js").is_file()
    assert 'href="https://github.com/NowDataLab/NowEDA/blob/main/CODE_OF_CONDUCT.md"' in html
    assert (ROOT / "CODE_OF_CONDUCT.md").is_file()

    preview_path = "tutorials/assets/customers-report.html"
    assert f'href="{urljoin(site_url, preview_path)}"' in html
    preview = (site / preview_path).read_text(encoding="utf-8")
    assert "5,000 rows and 5 columns analyzed" in preview
    assert "Before and after cleanup" in preview and "Customer satisfaction scores" in preview
    for label in ("Findings to review", "Use your own CSV"):
        assert f"<strong>{escape(label)}</strong>" in html, label


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Rewrite local image links for PyPI")
    mode.add_argument("--live-badges", action="store_true", help="Verify the four public README badge SVGs")
    parser.add_argument("--readme", type=Path, default=ROOT / "README.md")
    parser.add_argument("--site-dir", type=Path, help="Location of the built MkDocs site")
    args = parser.parse_args()
    text = args.readme.read_text(encoding="utf-8")
    if args.prepare:
        asset_root, tracked = release_assets()
        prepared = use_public_links(text, asset_root)
        render_pypi_readme(prepared, asset_root, tracked)
        args.readme.write_text(prepared, encoding="utf-8")
    elif args.live_badges:
        check_readme_badges(text)
        for label, src, _, _ in README_BADGES:
            print(f"Checking the {label} badge at {src}", flush=True)
            svg = subprocess.check_output([
                "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
                "--retry-all-errors", "--retry-max-time", "20", "--max-time", "8", src,
            ])
            check_badge_svg(label, svg)
        print("Verified the four public README badge SVGs.")
    else:
        from mkdocs.config import load_config

        config = load_config(config_file=str(ROOT / "mkdocs.yml"))
        check_readme(text, args.site_dir or Path(config.site_dir), config.site_url, *release_assets())
        print("Verified the PyPI README images, links, and formatting.")


if __name__ == "__main__":
    main()
