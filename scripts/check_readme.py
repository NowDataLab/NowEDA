"""Prepare and check the README used as the PyPI project description."""

import argparse
from html import escape
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
RAW_REPOSITORY = "https://raw.githubusercontent.com/NowDataLab/NowEDA/main/"
DOWNLOADS_COLOR = "7858b2"
DOWNLOADS_IMAGE = f"https://img.shields.io/pepy/dt/noweda?color={DOWNLOADS_COLOR}"
README_BADGES = (
    ("pypi version", f"{RAW_REPOSITORY}docs/assets/pypi-version.svg",
     "https://pypi.org/project/noweda/", "NowEDA version on PyPI"),
    ("downloads", DOWNLOADS_IMAGE,
     "https://pepy.tech/projects/noweda", "Total NowEDA downloads from PyPI"),
    ("python", f"{RAW_REPOSITORY}docs/assets/python-versions.svg",
     "https://nowdatalab.github.io/NowEDA/installation/", "Supported Python versions"),
    ("license", f"{RAW_REPOSITORY}docs/assets/package-license.svg",
     "https://github.com/NowDataLab/NowEDA/blob/main/LICENSE", "Package license"),
)
SVG_NAMESPACE = "{http://www.w3.org/2000/svg}"


def use_public_links(text):
    text = text.replace("](./assets/", f"]({RAW_REPOSITORY}assets/")
    for attribute in ("src", "srcset"):
        text = text.replace(f'{attribute}="./docs/assets/', f'{attribute}="{RAW_REPOSITORY}docs/assets/')
    return text


def check_readme_badges(html):
    paragraphs = re.findall(r"<p\b[^>]*>(.*?)</p>", use_public_links(html), flags=re.DOTALL)
    sources = [src for _, src, _, _ in README_BADGES]
    badge_row = next((paragraph for paragraph in paragraphs if any(src in paragraph for src in sources)), "")
    badges = re.findall(r"<a\b([^>]*)>\s*<img\b([^>]*)>\s*</a>", badge_row)
    assert len(badges) == len(README_BADGES), "Keep the four badges together in the README badge row."
    for (link, image), (label, src, href, alt) in zip(badges, README_BADGES):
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


def check_readme(text, site, site_url):
    from generate_badges import badge_contents
    from readme_renderer.markdown import render

    html = render(text)
    assert html is not None, "Could not render the README as PyPI Markdown"
    images = (
        "noweda-wordmark-fallback.svg",
        "readme-report-preview-light.png",
        "churn-chart-light.png",
        *badge_contents(ROOT),
    )
    for image in images:
        assert f'src="{RAW_REPOSITORY}docs/assets/{image}"' in html, image
        assert (site / "assets" / image).is_file(), image
    check_readme_badges(html)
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
        args.readme.write_text(use_public_links(text), encoding="utf-8")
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
        check_readme(text, args.site_dir or Path(config.site_dir), config.site_url)
        print("Verified the PyPI README images, links, and formatting.")


if __name__ == "__main__":
    main()
