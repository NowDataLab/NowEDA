"""Prepare and check the README used as the PyPI project description."""

import argparse
from html import escape
from pathlib import Path
from urllib.parse import urljoin

from generate_badges import badge_contents


ROOT = Path(__file__).resolve().parents[1]
RAW_REPOSITORY = "https://raw.githubusercontent.com/NowDataLab/NowEDA/main/"


def use_public_links(text):
    text = text.replace("](./assets/", f"]({RAW_REPOSITORY}assets/")
    for attribute in ("src", "srcset"):
        text = text.replace(f'{attribute}="./docs/assets/', f'{attribute}="{RAW_REPOSITORY}docs/assets/')
    return text


def check_readme(text, site, site_url):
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
    parser.add_argument("--prepare", action="store_true", help="Rewrite local image links for PyPI")
    parser.add_argument("--readme", type=Path, default=ROOT / "README.md")
    parser.add_argument("--site-dir", type=Path, help="Location of the built MkDocs site")
    args = parser.parse_args()
    text = args.readme.read_text(encoding="utf-8")
    if args.prepare:
        args.readme.write_text(use_public_links(text), encoding="utf-8")
    else:
        from mkdocs.config import load_config

        config = load_config(config_file=str(ROOT / "mkdocs.yml"))
        check_readme(text, args.site_dir or Path(config.site_dir), config.site_url)
        print("Verified the PyPI README images, links, and formatting.")


if __name__ == "__main__":
    main()
