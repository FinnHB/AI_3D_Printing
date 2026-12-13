<div align="center">

# 3d-print-proposal

**Turn a 3D-print idea into a checked design and a one-page proposal, before you print anything.**

A [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) plugin. You describe what you want to make; it designs it, has a printing expert review it, and hands you a single HTML file to check.

<img src="docs/img/glasses-hero.png" alt="A generated proposal: replacement glasses" width="760">

</div>

## What it does

1. **Designs** the part as a parametric [CadQuery](https://cadquery.readthedocs.io) script, so every dimension stays editable, and exports STLs that fit your printer.
2. **Audits** it with a `print-expert` agent: orientation, overhangs, strength against layer lines, tolerances, and where you can save filament without losing strength.
3. **Writes the proposal**: one self-contained HTML page you can open, share or print.

A proposal has five sections: **Summary** (plates, time and grams from a real slice), **Parts** (a 3D viewer and an ISO drawing for each), **Assembly** (a picture per step), **Unknowns & tests** (what is assumed, and the smallest test print that settles it) and **Verification** (a checklist for after printing).

<img src="docs/img/glasses-parts-drawing.png" alt="The ISO drawing of a part, inside a proposal" width="760">

## Quick start

You need [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) and Python 3.10 or newer. [Bambu Studio](https://bambulab.com/en/download/studio) is optional: with it, print time and filament are real, without it they are marked "rough".

**1. Make a folder for your models, with a Python environment**

```bash
mkdir my-prints && cd my-prints
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install numpy pillow trimesh cadquery
```

**2. Install the plugin** (start `claude` in that folder)

```
/plugin marketplace add FinnHB/AI_3D_Printing
/plugin install 3d-print-proposal@3d-print-proposal
```

**3. Ask for something**

```
/3d-print-proposal:3d-print-proposal A desk-edge cable clip that grips a 20 mm desk and snaps in one 6 mm cable
```

The first time, it asks which printer and material you use and saves the answer to `3d-print-proposal.json`, so you are never asked again. Then it designs, audits and builds. You get `<design>/proposal/proposal.html`: open it in a browser, print the small test piece, measure it, and tell Claude the results.

## Examples

Download a `proposal.html` and open it in your browser. GitHub only shows the source. Each folder also has the STL files.

| Example | What it is | Files |
|---|---|---|
| [Replacement glasses](examples/glasses/proposal.html) | Snap-in lens frame with built-in nose pads and pin hinges | [`stl`](examples/glasses/stl) · [`tests`](examples/glasses/tests) |
| [Robot-vacuum ramp](examples/robot_ramp/proposal.html) | Five pinned, hollowed pieces that bridge a 50 mm ledge | [`stl`](examples/robot_ramp/stl) · [`tests`](examples/robot_ramp/tests) |
| [Music stand](examples/music_stand/proposal.html) | Printed fittings that turn two boards into a stand | [`stl`](examples/music_stand/stl) · [`tests`](examples/music_stand/tests) |
| [Partition plant shelf](examples/partition_shelf/proposal.html) | A clip-on tray for a cubicle partition | [`stl`](examples/partition_shelf/stl) · [`tests`](examples/partition_shelf/tests) |

All four were designed for a Bambu Lab A1 Mini.

<details>
<summary><b>Configuration</b></summary>

<br>

`3d-print-proposal.json` is looked up in your working folder and its parents, then `~/.3d-print-proposal.json`. Edit it by hand, or delete it to be asked again.

```json
{
  "printer": { "name": "Bambu Lab A1 mini", "build_volume_mm": [180, 180, 180], "nozzle_mm": 0.4, "enclosed": false },
  "default_material": "PETG",
  "python": "/path/to/my-prints/.venv/bin/python",
  "slicer": { "type": "bambu_studio", "root": "/Applications/BambuStudio.app/Contents",
              "machine_profile": "Bambu Lab A1 mini 0.4 nozzle", "process_profile": "0.20mm Standard @BBL A1M" }
}
```

- `printer`: every part is kept inside the build volume. Any FDM printer works; choose "not listed" at setup and enter its size.
- `default_material`: PLA, PETG, ABS, ASA or TPU.
- `python`: the interpreter with numpy and cadquery. Found automatically from a `.venv` in your folder.
- `slicer.type`: `bambu_studio` for real estimates, `none` for rough ones. Other slicers are not supported yet.

</details>

<details>
<summary><b>Troubleshooting</b></summary>

<br>

| Symptom | Fix |
|---|---|
| The command isn't listed | Run `/plugin` to check it is installed and enabled, then restart Claude Code |
| `No module named 'numpy'` or `'cadquery'` | Claude is using a different Python. Put your venv's path in the config's `python` key |
| CadQuery won't install | Use Python 3.10 to 3.12 in a fresh venv |
| Estimates say "rough" | Bambu Studio wasn't found. Install it, then delete the config and run setup again |
| 3D viewer is blank | Proposals load three.js from the internet. Open them while online |
| It asks the setup questions again | Run from the same folder, or copy the config to `~/.3d-print-proposal.json` |

For a short `/3d-print-proposal` command, copy `skills/3d-print-proposal/` into `~/.claude/skills/` and `agents/print-expert.md` into `~/.claude/agents/` instead of installing the plugin.

</details>

<details>
<summary><b>Repo layout</b></summary>

<br>

```
.claude-plugin/              plugin and marketplace manifests
agents/print-expert.md       the printability and strength auditor
skills/3d-print-proposal/    SKILL.md (the workflow) and template/ (page, drawings, renderer, estimator)
examples/<name>/             proposal.html, stl/ (printed parts), tests/ (test pieces)
docs/                        README images and the script that makes them
```

</details>

## License

MIT, see [LICENSE](LICENSE).
