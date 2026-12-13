"""Regenerate the README screenshots from the example proposals.

    pip install playwright && playwright install chromium     # once
    python docs/make_screenshots.py [example ...]             # default: every folder in examples/

Writes docs/img/<example>-<view>.png. The 3D viewer loads three.js from a CDN, so this needs a connection.
Set CHROMIUM=/path/to/chrome if Playwright's own browser is not installed.
"""
import os, sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "img"; OUT.mkdir(parents=True, exist_ok=True)
W = 1100


def save(png, name, max_w=1100):
    p = OUT / f"{name}.png"
    im = Image.open(png).convert("RGB")
    if im.width > max_w: im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    im.save(p, optimize=True); png.unlink()
    print(f"  {p.name}  {im.width}x{im.height}  {p.stat().st_size // 1024} KB")


def shoot(browser, name):
    pg = browser.new_page(viewport={"width": W, "height": 900}, device_scale_factor=1)
    pg.goto((ROOT / "examples" / name / "proposal.html").as_uri()); pg.wait_for_timeout(2500)   # let three.js build the 3D view
    tmp = OUT / "_tmp.png"
    # hero: title, subtitle, render
    pg.locator("header").first.evaluate("e => e.scrollIntoView()")
    box = pg.evaluate("() => { const f = document.querySelector('figure.hero').getBoundingClientRect(); return f.bottom + scrollY }")
    pg.screenshot(path=str(tmp), full_page=True, clip={"x": 0, "y": 0, "width": W, "height": box + 24}); save(tmp, f"{name}-hero")
    pg.locator("#s-summary").screenshot(path=str(tmp)); save(tmp, f"{name}-summary")
    # parts: part bar + viewer + one-line description + table (without the long print-settings block), then the ISO sheet alone
    top, bottom = pg.evaluate("() => [document.querySelector('#s-parts').getBoundingClientRect().top + scrollY, document.querySelector('#ctable').getBoundingClientRect().bottom + scrollY]")
    pg.screenshot(path=str(tmp), full_page=True, clip={"x": 84, "y": top, "width": W - 168, "height": bottom - top + 8}); save(tmp, f"{name}-parts-3d")
    pg.click("#bdr"); pg.wait_for_timeout(600)
    pg.locator("#draw").screenshot(path=str(tmp)); save(tmp, f"{name}-parts-drawing")
    for sec, v in (("#s-assembly", "assembly"), ("#s-open", "unknowns"), ("#s-verify", "verification")):
        pg.locator(sec).screenshot(path=str(tmp)); save(tmp, f"{name}-{v}")
    pg.click("#b3d"); pg.click("#theme"); pg.wait_for_timeout(800)          # dark mode
    pg.screenshot(path=str(tmp), full_page=True, clip={"x": 0, "y": 0, "width": W, "height": box + 24}); save(tmp, f"{name}-hero-dark")
    pg.close()


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(p.name for p in (ROOT / "examples").iterdir() if (p / "proposal.html").is_file())
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
        b = p.chromium.launch(**kw)
        for n in names:
            print(n); shoot(b, n)
        b.close()
