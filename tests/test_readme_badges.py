from pathlib import Path
from xml.etree import ElementTree

import pytest

from scripts.check_readme import README_BADGES, check_badge_svg, check_readme_badges, use_public_links


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def readme():
    return (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_badges_survive_pypi_url_rewriting(readme):
    check_readme_badges(readme)
    check_readme_badges(use_public_links(readme))


@pytest.mark.parametrize("badge", README_BADGES, ids=[badge[0] for badge in README_BADGES])
@pytest.mark.parametrize(("attribute", "message"), [
    ("src", "Invalid image"),
    ("href", "Invalid link"),
    ("alt", "Invalid alternative text"),
])
def test_readme_check_rejects_bad_badge_fields(readme, badge, attribute, message):
    label, src, href, alt = badge
    values = {"src": src, "href": href, "alt": alt}
    correct = f'{attribute}="{values[attribute]}"'
    prepared = use_public_links(readme)
    assert correct in prepared
    with pytest.raises(AssertionError, match=message):
        check_readme_badges(prepared.replace(correct, f'{attribute}="invalid-{label}"', 1))


def test_readme_check_rejects_reordered_badges(readme):
    lines = readme.splitlines()
    downloads = next(i for i, line in enumerate(lines) if "/pepy/dt/noweda" in line)
    python = next(i for i, line in enumerate(lines) if "python-versions.svg" in line)
    lines[downloads], lines[python] = lines[python], lines[downloads]
    with pytest.raises(AssertionError, match="position for the downloads badge"):
        check_readme_badges("\n".join(lines))


@pytest.mark.parametrize("total", ["0", "11k", "1.2M"])
def test_downloads_svg_accepts_numeric_totals(total):
    check_badge_svg(
        "downloads",
        f'<svg xmlns="http://www.w3.org/2000/svg" aria-label="downloads: {total}">'
        f'<path fill="#7858b2"/><text>downloads</text><text>{total}</text></svg>'
    )


@pytest.mark.parametrize(("total", "color", "message"), [
    ("invalid", "#7858b2", "numeric total"),
    ("11k", "#007ec6", "lavender"),
])
def test_downloads_svg_rejects_a_service_error_or_wrong_color(total, color, message):
    with pytest.raises(AssertionError, match=message):
        check_badge_svg(
            "downloads",
            f'<svg xmlns="http://www.w3.org/2000/svg" aria-label="downloads: {total}">'
            f'<path fill="{color}"/><text>downloads</text><text>{total}</text></svg>'
        )


@pytest.mark.parametrize(("label", "filename"), [
    ("pypi version", "pypi-version.svg"),
    ("python", "python-versions.svg"),
    ("license", "package-license.svg"),
])
def test_metadata_svg_check_requires_the_expected_badge_and_value(label, filename):
    check_badge_svg(label, (ROOT / "docs/assets" / filename).read_bytes())
    with pytest.raises(AssertionError, match=f"Missing value on the {label} badge"):
        check_badge_svg(label, f'<svg xmlns="http://www.w3.org/2000/svg"><title>{label}</title></svg>')


@pytest.mark.parametrize(("label", "value"), [
    ("pypi version", "0.3.6"), ("python", "3.8 - 3.13"), ("license", "MIT"), ("downloads", "11k"),
])
def test_svg_check_rejects_values_that_exist_only_in_metadata(label, value):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" aria-label="{label}: {value}">'
        f'<title>{label} {value}</title><path fill="#7858b2"/></svg>'
    )
    with pytest.raises(AssertionError, match="must display"):
        check_badge_svg(label, svg)


def test_python_version_badge_uses_blue():
    badge = ElementTree.parse(ROOT / "docs/assets/python-versions.svg").getroot()
    assert any(element.get("fill") == "#0079bd" for element in badge.iter())
