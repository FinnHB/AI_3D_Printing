# 3d-print-proposal

A Claude Code plugin that takes a 3D-print idea through the same careful workflow every time:

1. **First-run setup.** Asks for your printer, build volume, nozzle and default material, and saves them to `3d-print-proposal.json`. Detects Bambu Studio if installed.
2. **Parametric model.** CadQuery scripts, so every dimension stays editable. STLs export alongside.
3. **`print-expert` audit.** A printability agent reviews every part and the whole design: orientation, overhangs and bridges, layer lines against load paths, thin features, tolerances, warp, part split, and filament or time savings that keep strength. It loops up to three rounds.
4. **Proposal page.** One minimal, self-contained HTML file: summary with a real plate/time/gram estimate, a 3D viewer and an ISO drawing for every part, assembly steps, a short list of unknowns (§) with one small test piece, and a verification table you fill in after printing.

## Examples

Four finished proposals, each with the STL files for its printed parts and test pieces. Download a `proposal.html` and open it in a browser (the 3D viewer is embedded).

| Example | What it is | Files |
|---|---|---|
| [Piano riser](examples/piano_riser/proposal.html) | Keyboard riser with two end-opening drawers | [`stl/`](examples/piano_riser/stl), [`tests/`](examples/piano_riser/tests) |
| [Music stand](examples/music_stand/proposal.html) | Printed fittings that turn two boards into a music stand | [`stl/`](examples/music_stand/stl), [`tests/`](examples/music_stand/tests) |
| [Platter and bowl rack](examples/dish_rack/proposal.html) | Hooks and a deck block for a dish rack | [`stl/`](examples/dish_rack/stl), [`tests/`](examples/dish_rack/tests) |
| [Partition plant shelf](examples/partition_shelf/proposal.html) | Clip-on tray for a cubicle partition | [`stl/`](examples/partition_shelf/stl), [`tests/`](examples/partition_shelf/tests) |

They were designed for a Bambu Lab A1 Mini. Your own proposals use whatever printer you configure.

## Install

```
/plugin marketplace add FinnHB/AI_3D_Printing
/plugin install 3d-print-proposal@3d-print-proposal
```

Or install from a local clone: `/plugin marketplace add ./AI_3D_Printing`.

Plugin skills are namespaced, so start it with `/3d-print-proposal:3d-print-proposal` (type `/3d-print` and pick it from the list). To get the short `/3d-print-proposal` command instead, copy `skills/3d-print-proposal/` into `~/.claude/skills/` and `agents/print-expert.md` into `~/.claude/agents/`.

## Use

In the folder where you keep your models, start Claude Code and run the skill, then describe what you want to make. The first time, it asks the setup questions. After that it reuses the config.

Python needs `numpy` for the drawings and `cadquery` to design. `pip install -r requirements.txt` covers everything. The skill checks for them and offers to install.

## Config

`3d-print-proposal.json`, found in the working folder (or any parent), else `~/.3d-print-proposal.json`:

```json
{
  "printer": { "name": "Bambu Lab A1 mini", "build_volume_mm": [180, 180, 180], "nozzle_mm": 0.4, "enclosed": false },
  "default_material": "PETG",
  "python": "/path/to/your/.venv/bin/python",
  "slicer": { "type": "bambu_studio", "root": "/Applications/BambuStudio.app/Contents",
              "machine_profile": "Bambu Lab A1 mini 0.4 nozzle", "process_profile": "0.20mm Standard @BBL A1M" }
}
```

Delete the file to run setup again.

## Estimates

With `slicer.type` set to `bambu_studio`, plate count, print time and filament grams come from slicing your parts in Bambu Studio's command line (macOS, Windows and Linux install locations are checked). Without it, the estimate is volume-based and the proposal marks it as rough. Other slicers are not supported yet.

## Layout

```
.claude-plugin/        plugin and marketplace manifests
agents/print-expert.md the printability auditor
skills/3d-print-proposal/
  SKILL.md             the workflow
  template/            page template, ISO drawings, renderer, estimator, config, reference build
examples/<name>/        finished proposal.html, stl/ (printed parts), tests/ (test pieces)
```

## License

MIT, see [LICENSE](LICENSE).
