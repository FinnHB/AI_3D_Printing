"""REFERENCE BUILD, copy and edit per project: shows the shape of each section's data (PARTS, STEPS, OPEN, TESTS, VERIFY).
The values below are from a finished example (a music stand); replace all of them, never reuse the wording.
Plates / time / grams come from slice_estimate.py (a real Bambu Studio slice when configured, else flagged rough).

Copy this file to <project>/scripts/, edit the data blocks, then run (T = the skill's template folder):
    PROPOSAL_TEMPLATE_DIR=T  python  scripts/build_template.py <project_dir>
(Run in place without the variable and it uses its own folder.)
    <project_dir>/stl/                 printed parts
    <project_dir>/tests/               test pieces
    <project_dir>/proposal/renders/    hero + step images (jpg/png)
    writes <project_dir>/proposal/proposal.html
"""
import base64, json, os, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(os.environ.get("PROPOSAL_TEMPLATE_DIR") or Path(__file__).parent)   # holds template.html, config.py, iso_drawing.py ...
if not (HERE / "template.html").is_file():
    sys.exit(f"template.html not found in {HERE}: set PROPOSAL_TEMPLATE_DIR to the skill's template folder")
MS = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
STL, PROP = MS / "stl", MS / "proposal"
sys.path.insert(0, str(HERE))
import config as CFG
import iso_drawing as ISO
from slice_estimate import estimate, fmt_time
CONF = CFG.load() or CFG.DEFAULTS
PRINTER = CONF["printer"].get("name") or "3D printer"

def b64(p): return base64.b64encode(Path(p).read_bytes()).decode()
def jpg(name, px):                                   # downscaled data URI: keeps the page light
    out = Path(tempfile.mkdtemp()) / (Path(name).stem + ".jpg")
    src = PROP / "renders" / name
    try:
        from PIL import Image
        im = Image.open(src).convert("RGB"); im.thumbnail((px, px)); im.save(out, "JPEG", quality=62)
    except ImportError:                              # no Pillow: macOS sips, else embed the file as is
        r = subprocess.run(["sips", "-Z", str(px), "-s", "format", "jpeg", "-s", "formatOptions", "62", str(src), "--out", str(out)], capture_output=True)
        if r.returncode: out = src
    return "data:image/jpeg;base64," + b64(out)

TITLE, SUBTITLE = "Nord Piano music stand", f"Printed fittings that turn two pine boards into a 600 × 277 mm stand. {PRINTER}, PETG."
DATE, MATERIAL, WHY = "19 Oct 2026", "PETG", "softens at 55 °C"
HARDWARE = "Pine boards ×2 · Bolts ×2 · Felt strip ×4 (optional)"

# ---------- printed parts: (id, name, qty, size, stl, orientation, one-sentence purpose, notes for the drawing) ----------
PARTS = [
    ("seam_key", "Seam key", 2, "28 × 104 × 23", "seam_key.stl", "Head down", "T-blade through each end slot; joins the two boards.", [("Slot in the board", "12.5 × 88.5 (measured)", None)]),
    ("seam_cotter", "Cotter wedge", 3, "46 × 34 × 7", "seam_cotter.stl", "Flat", "Tapped through the key's window to lock it. Includes one spare.", []),
    ("ledge", "Plain ledge", 2, "59 × 32 × 150", "ledge.stl", "On end", "U-jaw gripping the bottom edge of the board, with a shelf for the pages.", [("Jaw gap / depth", "12.1 / 18", None), ("Crush-rib fit", "0.5", 3)]),
    ("ledge_left", "Left ledge", 1, "61 × 42 × 150", "pin_ledge_left_button.stl", "On end", "Plain ledge plus a block carrying the left bolt.", [("Bolt shaft hole", "Ø5.3 + 0.3", None), ("Head pocket", "Ø11.8 × 4", None)]),
    ("ledge_right", "Right ledge", 1, "74 × 42 × 150", "pin_ledge_right_button.stl", "As saved, do not rotate", "As the left ledge, plus a groove for the power slider.", [("Groove mouth / width", "4.6 / 5.6", None)]),
    ("slider", "Slider", 1, "86 × 67 × 14", "power_slider.stl", "Flat face down", "Snaps into the right ledge; its knob presses the power button.", [("Travel", "3", None), ("Button below hole opening", "25 (measured)", None)]),
    ("sleeve", "Sleeve", 2, "10 × 10 × 50", "sleeve.stl", "Upright, spigot down", "Tube over the exposed bolt; carries the weight.", [("Outer Ø / bore", "10 / 6.5", None), ("Piano hole", "Ø6 × 30", 1)]),
]
RES = {3}                                            # § that are resolved
comps = [dict(id=i, name=n, qty=q, size=s, stl=f, orient=o, what=w,
              stl64=b64(STL / f), auto=ISO.auto_svg(STL / f, n, notes=[(l, v, p) for l, v, p in notes], res=RES, date="2026-10-19"))
         for i, n, q, s, f, o, w, notes in PARTS]
comp_rows = "".join(f'<tr data-i="{i}" tabindex="0"><td>{c["name"]}</td><td>{c["qty"]}</td><td>{c["size"]}</td><td>{c["orient"]}</td></tr>' for i, c in enumerate(comps))

# ---------- real estimate ----------
est = estimate([(STL / p[4], p[2]) for p in PARTS], MATERIAL)
tile = lambda k, b, s: f"<div><label>{k}</label><b>{b}</b><small>{s}</small></div>"
tiles = (tile("Pieces", est["pieces"], f"{len(PARTS)} distinct")
         + tile("Plates", est["plates_n"], "rough guess" if est.get("rough") else "auto-arranged")
         + tile("Print time", fmt_time(est["time_s"]), " · ".join(fmt_time(p["time_s"]) for p in est["plates"]))
         + tile("Plastic", f"≈ {round(est['grams'], -1):.0f} g", f"{MATERIAL}: {WHY}" + (" · rough estimate" if est.get("rough") else "")))

# ---------- assembly: one sentence each ----------
STEPS = [("render_back.jpg", "Butt the boards. Drop a seam key into each end slot, head on the front, and tap a cotter through its window."),
         ("step_ledges.jpg", "Press the four ledges onto the bottom edge: bolt ledges at the ends, groove ledge on the right."),
         ("step_bolt.jpg", "Drop a bolt through each end ledge, head into its pocket."),
         ("step_sleeve.jpg", "Slide a sleeve up over each bolt from below."),
         ("render_button_back.jpg", "Press the slider up into the groove in the right ledge."),
         ("render_front.jpg", "Lower the stand so the sleeves drop into the piano's holes, 422 mm apart.")]
steps = "".join(f'<li><img src="{jpg(n, 520)}" alt="Step {k}"><div><b>{k:02d}</b><p>{t}</p></div></li>' for k, (n, t) in enumerate(STEPS, 1))

# ---------- unknowns: (§, item, script variable, assumed, resolved by, final value or None) ----------
OPEN = [(1, "Piano hole depth", "HOLE_DEPTH", "30", "Fit coupon", None),
        (2, "Button height below the hole opening", "BTN_DZ", "25", "Measure", None),
        (3, "Jaw crush-rib fit", "CRUSH", "0.5", "Printed and tried", "0.5")]
orow = ""
for n, item, var, assumed, how, final in OPEN:
    if final: orow += f'<tr class="done" id="q{n}"><td>§{n}</td><td>{item}<span class="v">{var}</span></td><td>{final}</td><td>Resolved</td></tr>'
    else: orow += f'<tr id="q{n}"><td><a class="amb" href="#q{n}">§{n}</a></td><td>{item}<span class="v">{var}</span></td><td class="amb">{assumed}</td><td>{how}</td></tr>'

# ---------- test pieces: one real feature at design size, as few as possible; grams from a slice ----------
TESTS = [("Fit coupon", "20 mm slice of the bolt ledge and one mini seam key", [1], MS / "tests" / "fit_coupon.stl")]
trow = ""
for name, what, refs, f in TESTS:
    g = estimate([(f, 1)], MATERIAL)["grams"] if f.exists() else None
    trow += f'<tr><td>{name}</td><td>{what}</td><td class="amb">{" ".join(f"§{r}" for r in refs)}</td><td>{f"{g:.0f} g" if g else "—"}</td></tr>'
tests = f'<div class="sub2">Test print</div><table><tbody>{trow}</tbody></table>'

# ---------- verification: after printing, by the person holding the parts ----------
VERIFY = [("Fit coupon", "Bolt drops into head pocket and hangs straight", "By hand, no rocking"),
          ("Fit coupon", "Mini key in a 12.5 × 88.5 slot", "Snug"),
          ("Seam key", "Head, calipers", "27.7 × 103.7 ± 0.3"),
          ("Sleeve", "Bolt slides in; bolt end enters the piano hole", "No turning, no wobble"),
          ("Plain ledge", "Jaw gap, calipers", "12.1 ± 0.3"),
          ("Stand", "Push the top edge with 10 N", "Seam holds")]
vrows = "".join(f'<tr><td>{p}</td><td>{c}</td><td>{e}</td><td class="blank"></td><td class="blank"></td></tr>' for p, c, e in VERIFY)

html = ((HERE / "template.html").read_text()
        .replace("%%TITLE%%", TITLE).replace("%%SUBTITLE%%", SUBTITLE).replace("%%DATE%%", DATE)
        .replace("%%HERO%%", jpg("render_front.jpg", 1600)).replace("%%TILES%%", tiles)
        .replace("%%COMP_ROWS%%", comp_rows).replace("%%HW%%", HARDWARE).replace("%%STEPS%%", steps)
        .replace("%%OPEN_ROWS%%", orow).replace("%%TESTS%%", tests).replace("%%VERIFY_ROWS%%", vrows)
        .replace("%%COMP_JSON%%", json.dumps([{k: c[k] for k in ("id", "name", "what", "stl", "stl64", "auto")} for c in comps])))
(PROP / "proposal.html").write_text(html)
print("wrote", PROP / "proposal.html", f"{len(html)/1e6:.2f} MB", est["plates_n"], "plates", fmt_time(est["time_s"]))
