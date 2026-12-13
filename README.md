<div align="center">

# 3d-print-proposal

**Describe a thing you want to print. Get a reviewed design and a one-page proposal you can check *before* you waste a spool.**

A [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) plugin that turns an idea into a parametric CadQuery model, audits it with a 3D-printing expert agent, and writes a single self-contained HTML proposal with a real print estimate, ISO drawings, a minimal test piece and a verification table.

<img src="docs/img/glasses-hero.png" alt="A finished proposal: replacement glasses, with title, one-line summary and 3D render" width="820">

<sub>The page above is generated, not designed by hand. Light and dark mode, no build step, one file you can email.</sub>

</div>

---

## Contents

[What you get](#what-you-get) · [How it works](#how-it-works) · [Examples](#examples) · [Setup guide](#setup-guide) · [Using it](#using-it) · [Configuration](#configuration) · [Troubleshooting](#troubleshooting) · [Repo layout](#repo-layout)

---

## What you get

Every proposal has the same five numbered sections, in the same order, so you always know where to look. Below: real output from the example proposals in this repo.

### 01 · Summary: how long, how much, how many plates

Plates, print time and filament come from **actually slicing your parts in Bambu Studio**, never from a guess. Without Bambu Studio the numbers are flagged "rough".

<img src="docs/img/glasses-summary.png" alt="Summary section: pieces, plates, print time, grams" width="760">

### 02 · Parts: a 3D viewer and an ISO drawing for every part

Drag to rotate each part in its **print orientation**. Switch to *Drawing* for a first-angle ISO 5456-2 sheet with dimensions, tolerances and a title block, generated straight from the STL.

<img src="docs/img/glasses-parts-3d.png" alt="Parts section with 3D viewer" width="760">

<img src="docs/img/glasses-parts-drawing.png" alt="ISO drawing sheet of the glasses front" width="760">

### 03 · Assembly: one sentence and one picture per step

<img src="docs/img/music_stand-assembly.png" alt="Assembly steps with an image per step" width="760">

A separate agent checks that every image matches its sentence before the page ships.

### 04 · Unknowns & tests: say what you don't know, and test only that

Every assumed value is an amber **§** with the script variable that controls it. A small test piece (one real feature at its drawing size, never a menu of sizes) settles the fits that measuring can't.

<img src="docs/img/partition_shelf-unknowns.png" alt="Unknowns table with a 17 g test print" width="760">

### 05 · Verification: a checklist for after printing

Blank *measured* and *result* columns for you to fill in with calipers in hand: test pieces close the §s, part rows come from the drawings.

<img src="docs/img/partition_shelf-verification.png" alt="Verification table" width="760">

<details>
<summary>Dark mode</summary>

<img src="docs/img/glasses-hero-dark.png" alt="The same proposal in dark mode" width="760">

</details>

---

## How it works

```mermaid
flowchart LR
    A([Your idea]) --> B["Setup check<br/>(first run only)"]
    B --> C["CadQuery model<br/>+ STL export"]
    C --> D{"print-expert<br/>audit"}
    D -- "findings: fix, re-export" --> C
    D -- "OK (max 3 rounds)" --> E["Render images,<br/>ISO drawings,<br/>real slice estimate"]
    E --> F[["proposal.html"]]
    F --> G(["Print test piece,<br/>measure, update §,<br/>print the real thing"])
```

1. **First-run setup.** The first time, it asks for your printer, build volume, nozzle and default material and saves them to a small config file. After that it never asks again.
2. **Parametric model.** The part is a CadQuery script, so every dimension is a variable you can edit. STLs are exported next to it, inside your build volume.
3. **The `print-expert` audit.** A read-only agent reviews every part and the whole design, up to three rounds, and you get a straight account of what was fixed, what was declined and why.
4. **The proposal.** Everything above is assembled into one HTML file.

### What the print-expert checks

| Area | Looks at |
|---|---|
| Orientation | Bed contact, overhang area, supports, stability, first-layer quality on mating faces |
| Overhangs & bridges | Anything past ~45° or bridging more than ~10 mm; teardrop holes; redesign before supports |
| Strength | The load path against the layer direction; snap hooks, pegs and cantilevers that would split layers |
| Features & tolerances | Minimum walls, small holes, fit clearances, elephant foot, fillets at load points |
| Warp & adhesion | Large flat footprints, long thin parts, brim or mouse ears |
| **Filament & time savings** | Hollowing non-load-bearing bulk, over-thick walls, supports and purge that a better orientation avoids, nesting parts on a plate. **Strength comes first**: a saving that weakens a load path is not a saving |

A real excerpt, from a test run that designed a desk-edge cable clip:

| Round | Finding | Outcome |
|---|---|---|
| 1 | Snap probably too stiff (opening 5.0 mm, wall 2.0 mm) | Resolved: opening 5.3, wall 1.6 |
| 1 | Lead-in chamfer declared but never built | Resolved |
| 1 | Elephant foot narrows the gate | Declined on the part: it is a slicer setting, reported to the user |
| 2 | Chamfer too steep (64°) to ease insertion | Resolved: ~35° ramps |
| 3 | Fixes held; orientation in the table matches the drawing | Done |

Anything the agent can't settle by analysis becomes a **§ unknown** with a test piece, so the proposal never pretends to know what only a print can tell you.

---

## Examples

Four finished proposals, each with the STL files for its printed parts and its test pieces. GitHub shows `.html` files as source, so **download a `proposal.html` and open it in your browser** (the 3D viewer is embedded; it loads three.js from a CDN, so you need a connection).

<table>
<tr>
<td width="50%" valign="top">

**[Replacement glasses](examples/glasses/proposal.html)**<br>
<sub>3 parts · 1 plate · PETG. A frame for the original lenses: snap-in lens fit, built-in nose pads, pin hinges, a heat-bent bridge. Test coupons for the lens fit, nose and hinge. · [`stl/`](examples/glasses/stl) · [`tests/`](examples/glasses/tests)</sub>

<a href="examples/glasses/proposal.html"><img src="docs/img/glasses-hero.png" alt="Glasses proposal"></a>

</td>
<td width="50%" valign="top">

**[Robot-vacuum ramp](examples/robot_ramp/proposal.html)**<br>
<sub>5 pieces + 7 pins, hollowed with printable pockets, joined with pins so it can be stored. · [`stl/`](examples/robot_ramp/stl) · [`tests/`](examples/robot_ramp/tests)</sub>

<a href="examples/robot_ramp/proposal.html"><img src="docs/img/robot_ramp-hero.png" alt="Robot ramp proposal"></a>

</td>
</tr>
<tr>
<td width="50%" valign="top">

**[Music stand](examples/music_stand/proposal.html)**<br>
<sub>9 distinct parts, 16 pieces. Printed fittings that turn two pine boards into a stand that hangs from a piano's bolts. · [`stl/`](examples/music_stand/stl) · [`tests/`](examples/music_stand/tests)</sub>

<a href="examples/music_stand/proposal.html"><img src="docs/img/music_stand-hero.png" alt="Music stand proposal"></a>

</td>
<td width="50%" valign="top">

**[Partition plant shelf](examples/partition_shelf/proposal.html)**<br>
<sub>One part, one 17 g test slice. A tray that clips onto a fabric cubicle partition. · [`stl/`](examples/partition_shelf/stl) · [`tests/`](examples/partition_shelf/tests)</sub>

<a href="examples/partition_shelf/proposal.html"><img src="docs/img/partition_shelf-hero.png" alt="Partition shelf proposal"></a>

</td>
</tr>
</table>

They were designed for a Bambu Lab A1 Mini. Yours will use whatever printer you configure.

---

## Setup guide

About ten minutes, most of it the CadQuery download.

### What you need

| | Required? | Why |
|---|---|---|
| [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) | **Yes** | Runs the plugin. Follow its install page, then run `claude` once to log in |
| Python 3.10 or newer | **Yes** | Runs the model, drawing and estimate scripts (developed on 3.12) |
| `numpy`, `cadquery` | **Yes** | Drawings need numpy; CadQuery builds the models |
| `pillow`, `trimesh` | Recommended | Image handling in the page build; STL inspection for the audit |
| [Bambu Studio](https://bambulab.com/en/download/studio) | Optional | Real plate / time / gram estimates. Without it you get rough ones |
| A web browser | **Yes** | To read the proposals |

### 1. Create a folder and a Python environment

Pick a folder where you want your models to live. The proposals, scripts and STLs for each design go in subfolders there.

```bash
mkdir my-prints && cd my-prints
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install numpy pillow trimesh cadquery
```

Leave the `.venv` inside this folder. The plugin finds it by itself and records it in your config.

### 2. Install the plugin

Inside Claude Code (start it with `claude` in your folder):

```
/plugin marketplace add FinnHB/AI_3D_Printing
/plugin install 3d-print-proposal@3d-print-proposal
```

Restart Claude Code if the skill doesn't show up straight away.

### 3. Run it

```
/3d-print-proposal:3d-print-proposal I need a hook for a pegboard that holds a 2 kg tool bag
```

Plugin skills are namespaced, so type `/3d-print` and pick it from the list. For the short `/3d-print-proposal` command, copy `skills/3d-print-proposal/` to `~/.claude/skills/` and `agents/print-expert.md` to `~/.claude/agents/` instead of installing the plugin.

### 4. Answer the setup questions (first run only)

Because there is no config yet, it will detect your machine and ask a grouped question, roughly:

> Which printer should I use? Bambu Studio found these profiles: A1, A1 mini, P1S, X1 Carbon, ... If yours isn't listed, tell me its name, build volume X×Y×Z mm, nozzle size, and whether it's enclosed. And what is your default material: PLA, PETG, ABS, ASA or TPU?

If you picked a detected Bambu printer, the build volume and slicer profiles are filled in for you. Then it writes `3d-print-proposal.json` into your folder and carries on with your design. To change printer later, edit that file or delete it to be asked again.

### 5. Review the proposal

When it finishes you get a path like `my-prints/<design>/proposal/proposal.html`. Open it in a browser, check the **§ unknowns**, print the test piece, measure it, tell Claude the results, and it updates the model and the page.

### Optional: let it screenshot the page

The skill can check the finished page in a headless browser, including the Drawing tab. This is also what makes the screenshots in this README (`docs/make_screenshots.py`):

```bash
pip install playwright && playwright install chromium
```

---

## Using it

Ask for things the way you'd say them out loud. Include whatever you know: sizes of what it mounts on, the load, the material. It will state any default it picks.

```
/3d-print-proposal:3d-print-proposal A desk-edge cable clip that grips a 20 mm desk and snaps in one 6 mm cable
/3d-print-proposal:3d-print-proposal A wall-mount for my router; the stud spacing is 400 mm
/3d-print-proposal:3d-print-proposal Audit this existing part for printability: ./stl/bracket.stl
```

Each design gets its own folder:

```
<design>/scripts/    CadQuery model, render and proposal build scripts
<design>/stl/        printed parts only
<design>/tests/      test pieces
<design>/proposal/   proposal.html and the renders it was built from
```

---

## Configuration

`3d-print-proposal.json` is looked up in your working folder and its parents, then `~/.3d-print-proposal.json`. It is listed in `.gitignore`, so it won't be committed by accident.

```json
{
  "printer": { "name": "Bambu Lab A1 mini", "build_volume_mm": [180, 180, 180], "nozzle_mm": 0.4, "enclosed": false },
  "default_material": "PETG",
  "python": "/path/to/my-prints/.venv/bin/python",
  "slicer": { "type": "bambu_studio", "root": "/Applications/BambuStudio.app/Contents",
              "machine_profile": "Bambu Lab A1 mini 0.4 nozzle", "process_profile": "0.20mm Standard @BBL A1M" }
}
```

| Key | Meaning |
|---|---|
| `printer.build_volume_mm` | Every part is kept inside this, and the audit checks it |
| `printer.enclosed` | Whether ABS/ASA warp is a concern |
| `default_material` | PLA, PETG, ABS, ASA or TPU. Sets density and the filament profile for estimates |
| `python` | The interpreter that has numpy and cadquery. Found automatically from a `.venv` |
| `slicer.type` | `bambu_studio` for real estimates, `none` for rough ones |

**Estimates.** With `bambu_studio`, parts are auto-arranged and sliced by its command line (macOS, Windows and Linux install locations are checked). With `none`, the estimate comes from volume and is marked rough on the page. Other slicers aren't supported yet.

**Other printers.** Choose "not listed" at setup and enter the name, volume and nozzle. The audit and build-volume checks work for any FDM printer; only the estimate needs Bambu Studio.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| The command isn't in the list | Run `/plugin` and check it is installed and enabled; restart Claude Code |
| `No module named 'numpy'` or `'cadquery'` | Claude is using a different Python than your venv. Put the venv's path in the config's `python` key |
| CadQuery won't install | Use Python 3.10 to 3.12 in a fresh venv. Newer or older versions may lack a wheel |
| Estimates say "rough" | Bambu Studio wasn't found or isn't configured. Install it, then delete the config and run setup again, or set `slicer.root` to its install folder |
| 3D viewer is blank | The page loads three.js from a CDN: you need an internet connection when opening it |
| It asks the setup questions again | The config isn't in your working folder or a parent. Run from the same folder, or copy it to `~/.3d-print-proposal.json` |

---

## Repo layout

```
.claude-plugin/              plugin and marketplace manifests
agents/print-expert.md       the printability and strength auditor
skills/3d-print-proposal/
  SKILL.md                   the workflow Claude follows
  template/                  page template, ISO drawing generator, renderer,
                             estimator, config, reference build script
examples/<name>/             proposal.html, stl/ (printed parts), tests/ (test pieces)
docs/                        README screenshots and the script that makes them
```

## License

MIT, see [LICENSE](LICENSE).
