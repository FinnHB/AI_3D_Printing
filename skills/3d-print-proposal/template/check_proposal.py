"""Check a finished proposal.html in a headless browser (optional: needs `pip install playwright && playwright install chromium`).

    python check_proposal.py <proposal.html> [--shots <dir>]

Reports, per part: drawing text running past the sheet frame, overlapping drawing labels, and a missing 3D view; plus any
unreplaced %%PLACEHOLDERS%%, and the section list. With --shots it also saves a screenshot of the hero and of each part's drawing.
Exit code 1 when a problem is found. Set CHROMIUM=/path/to/chrome to use a browser Playwright did not install.
"""
import os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

JS = """() => { const svg = document.querySelector('#draw svg'); if (!svg) return null;
  const fr = svg.getBoundingClientRect(), k = fr.width / 860; const past = [];
  const ts = [...svg.querySelectorAll('text')].map(t => [t.getBoundingClientRect(), t.textContent]);
  ts.forEach(([r, s]) => { if (r.right > fr.right - 8 * k || r.left < fr.left + 8 * k) past.push(s.slice(0, 40)); });
  let ov = 0; for (let i = 0; i < ts.length; i++) for (let j = i + 1; j < ts.length; j++) { const a = ts[i][0], b = ts[j][0];
    if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 3 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 3) ov++; }
  return [past, ov]; }"""


def main(path, shots=None):
    path = Path(path).resolve(); bad = 0
    raw = path.read_text(errors="ignore")
    left = re.findall(r"%%\w+%%", raw)
    if left: print("UNREPLACED placeholders:", left); bad += 1
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
        b = p.chromium.launch(**kw); pg = b.new_page(viewport={"width": 1100, "height": 900})
        pg.goto(path.as_uri()); pg.wait_for_timeout(2500)
        print("title:", pg.title(), "| sections:", [s.replace("\n", " ") for s in pg.locator("section h2").all_inner_texts()])
        if shots: Path(shots).mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(Path(shots) / "hero.png"))
        if pg.locator("#stage canvas").count() == 0: print("3D VIEW: no canvas (offline, or three.js failed to load)"); bad += 1
        pg.click("#bdr"); pg.wait_for_timeout(400)
        for i in range(pg.locator("#thumbs button").count()):
            btn = pg.locator("#thumbs button").nth(i); btn.click(); pg.wait_for_timeout(250)
            r = pg.evaluate(JS); name = btn.inner_text()
            if r is None: print(f"  {name}: NO DRAWING"); bad += 1; continue
            past, ov = r
            print(f"  {name}: {'ok' if not past and not ov else 'PROBLEM'}" + (f" | past frame: {past[:3]}" if past else "") + (f" | {ov} overlapping label pairs" if ov else ""))
            bad += bool(past or ov)
            if shots: pg.locator("#draw").screenshot(path=str(Path(shots) / f"drawing-{i + 1}.png"))
        b.close()
    print("RESULT:", "problems found" if bad else "clean"); return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    sys.exit(1 if main(a[0], a[a.index("--shots") + 1] if "--shots" in a else None) else 0)
