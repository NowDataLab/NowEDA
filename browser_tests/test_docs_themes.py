"""Check rendered colors, saved preferences and mobile chart access."""
import re
from pathlib import Path
from urllib.parse import urljoin

import pytest

pytest.importorskip("pytest_playwright")
from playwright.sync_api import expect


def contrast(foreground, background):
    def luminance(css):
        rgb = [float(n) / 255 for n in re.findall(r"\d+", css)[:3]]
        linear = [v / 12.92 if v <= 0.04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
        return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))
    low, high = sorted((luminance(foreground), luminance(background)))
    return (high + .05) / (low + .05)


def check_colors(page, selector):
    colors = page.locator(selector).evaluate_all("""nodes => nodes.map(node => {
        let p = node;
        while (p.parentElement && getComputedStyle(p).backgroundColor === 'rgba(0, 0, 0, 0)')
            p = p.parentElement;
        return [node.className, getComputedStyle(node).color, getComputedStyle(p).backgroundColor];
    })""")
    assert colors
    for name, foreground, background in set(map(tuple, colors)):
        assert contrast(foreground, background) >= 4.5, (name, foreground, background)


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("width", [375, 1280])
def test_docs_themes(page, sandbox_url, mode, width):
    home = urljoin(sandbox_url, "../")
    page.set_viewport_size({"width": width, "height": 850})
    page.emulate_media(color_scheme=mode, reduced_motion="reduce")
    page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
        const style = document.createElement('style');
        style.textContent = '* { transition: none !important }';
        document.head.appendChild(style);
    })""")
    page.goto(home, wait_until="domcontentloaded")
    body = page.locator("body")
    schemes = {"light": "default", "dark": "slate"}
    expect(body).to_have_attribute("data-md-color-scheme", schemes[mode])
    check_colors(page, ".ndl-actions .md-button")
    # A web font can reflow the buttons between separate browser calls.
    boxes = page.locator(".ndl-actions .md-button").evaluate_all("""async buttons => {
        await document.fonts.ready;
        return buttons.map(button => button.getBoundingClientRect().toJSON());
    }""")
    assert len(boxes) == 3
    assert all(box["width"] > 0 and box["height"] > 0 for box in boxes)
    for first, second in zip(boxes, boxes[1:]):
        assert (second["x"] > first["x"] + first["width"]
                or second["y"] > first["y"] + first["height"])
    for path in ("examples/basic-eda/", "tutorials/explore-customer-churn/"):
        page.goto(urljoin(home, path), wait_until="domcontentloaded")
        expect(body).to_have_attribute("data-md-color-scheme", schemes[mode])
        check_colors(page, ".highlight :is(.kn,.nn,.mi,.mf,.k,.nf,.s1,.s2)")
        image = page.locator("img.ndl-chart:visible")
        expect(image).to_have_attribute("src", re.compile(f"churn-chart-{mode}.png#"))
        for variant in schemes:
            link = page.get_by_role("link", name=f"Open the full-size chart in {variant} mode")
            expect(link).to_be_visible()
            assert link.get_attribute("href").endswith(f"/churn-chart-{variant}.png")
        assert image.evaluate("async img => { await img.decode(); return img.naturalWidth }") >= 1200
        if path.startswith("examples"):
            mode = "light" if mode == "dark" else "dark"
            page.locator(f'label[title="Switch to {mode} mode"]').click()
            expect(image).to_have_attribute("src", re.compile(f"churn-chart-{mode}.png#"))
            page.reload(wait_until="domcontentloaded")
            expect(body).to_have_attribute("data-md-color-scheme", schemes[mode])


@pytest.mark.parametrize("mode,canvas", [("dark", "rgb(13,17,23)"), ("light", "rgb(255,255,255)")])
def test_wordmark_without_picture_sources(page, sandbox_url, mode, canvas):
    page.emulate_media(color_scheme=mode)
    page.goto(sandbox_url + "../", wait_until="domcontentloaded")
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text()
    picture = re.search(r"<picture>.*?</picture>", readme, re.S).group()
    fallback = re.sub(r"<source[^>]*>", "", picture).replace("./docs/assets/", "assets/")
    page.locator("main").evaluate("(node, html) => node.innerHTML = html", fallback)
    ink, alpha = page.locator("main picture img").evaluate("""async img => {
        await img.decode();
        const ctx = Object.assign(document.createElement('canvas'), {width:660, height:212}).getContext('2d');
        ctx.drawImage(img, 0, 0, 660, 212);
        const pixels = ctx.getImageData(200, 50, 450, 115).data;
        for (let i = 0; i < pixels.length; i += 4) {
            if (pixels[i+3] === 255)
                return ['rgb(' + pixels.slice(i, i+3).join(',') + ')', ctx.getImageData(0,0,1,1).data[3]];
        }
    }""")
    assert alpha == 0
    # The 39px bold fallback must work even when embedded SVG media queries are ignored.
    assert contrast(ink, canvas) >= 4.0
