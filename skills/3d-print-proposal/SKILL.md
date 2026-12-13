---
name: 3d-print-proposal
description: Workflow for any new 3D-printed design. Sets up the user's printer on first run, then builds a parametric CadQuery model, audits it with the print-expert agent (orientation, overhangs, strength, filament savings), and produces a single minimal HTML proposal with a real print estimate, ISO drawings, test piece and verification table. Use before printing anything new, or when asked for a proposal, design write-up, or test/verification plan.
---

# 3D print proposal

Make a single self-contained HTML proposal for the user to review **before printing**. Parts are CadQuery scripts; STLs are exported from them. Everything printer-specific comes from the user's config file, never from assumptions.

Paths: `T` = `${CLAUDE_SKILL_DIR}/template` (the scripts and page template shipped with this skill). `PY` = the config's `python` if set, else a `.venv` python found in the working folder or a parent, else `python3`. Run every script below with `PY` (`config.py` itself needs only the standard library). The packages must be importable by `PY`.

## Step 0: setup check (every run)
1. Run `python3 T/config.py show`. If it prints a config, read the printer, build volume, nozzle and default material from it, tell the user in one line which printer you are using, and continue to the workflow. Never print the setup questions again.
2. If it prints `MISSING`, run first-time setup:
   1. Run `python3 T/config.py detect`. It lists Bambu Studio if installed (with each printer profile, build volume and default process profile), the python interpreter it will use (a project `.venv` if it finds one) and which packages that interpreter has.
   2. Ask the user, in one grouped question where possible: **printer** (offer the detected profiles; otherwise ask name, build volume X×Y×Z mm, nozzle mm, enclosed yes/no), **default material** (PLA, PETG, ABS, ASA, TPU). If Bambu Studio was found and the printer is among the detected profiles, take the build volume from there instead of asking.
   3. Build the config and write it with `python3 T/config.py write '<json>'` in the user's working folder (the project root they run Claude from). Schema:
      ```json
      {
        "printer": {"name": "Bambu Lab A1 mini", "build_volume_mm": [180, 180, 180], "nozzle_mm": 0.4, "enclosed": false},
        "default_material": "PETG",
        "slicer": {"type": "bambu_studio", "root": "<detected root>", "machine_profile": "Bambu Lab A1 mini 0.4 nozzle", "process_profile": "0.20mm Standard @BBL A1M"}
      }
      ```
      If `detect` found a venv python, add `"python": "<that path>"` to the config. With no Bambu Studio, use `"slicer": {"type": "none"}`. Then estimates are rough and the proposal says so. Tell the user they can install Bambu Studio and re-run setup for real estimates.
   4. If `numpy` or `cadquery` is missing for that interpreter, offer to create a project venv (`python3 -m venv .venv`, then `.venv/bin/pip install numpy pillow trimesh cadquery`; on Windows use `.venv\Scripts\pip`) and set `python` in the config to it. The drawings need `numpy`; designing needs `cadquery`. `pillow` and `trimesh` are recommended, not required.
   5. Tell the user the config path and that they can edit it by hand, or delete it to run setup again.

## Workflow
1. **Design.** Write the parametric CadQuery model in `<project>/scripts/`. Keep every part inside the configured build volume. Export STLs to `<project>/stl/` in print orientation. Printed parts only in `stl/`.
2. **Printability audit** (below), looping until clean.
3. **Render** the hero and one image per assembly step with `T/render_lib.py` (numpy + Pillow, reads the real STLs; use `box()` for stand-ins such as boards or a wall) into `<project>/proposal/renders/`. Keep the render script in `<project>/scripts/render.py`.
4. **Build the proposal** with `T/build_template.py` as the reference: copy it into `<project>/scripts/`, replace its data blocks, run `PROPOSAL_TEMPLATE_DIR=T PY <project>/scripts/build_template.py <project>`. Output: `<project>/proposal/proposal.html`. `T/iso_drawing.py` documents the `feats` coordinates with a worked example.
5. **Hand over** with a short reply: what was built, any open audit findings and the trade-offs, the § unknowns, and the test piece to print first.
6. **After printing**, the user measures the test piece and edits the § values; update the scripts, STLs and page.

Reference files in `T` (read, copy from, never copy example wording):
- `template.html`: the page (CSS, viewer JS, `%%PLACEHOLDERS%%`).
- `build_template.py`: fills it. Its data blocks (PARTS, STEPS, OPEN, TESTS, VERIFY) show the shape of each section.
- `slice_estimate.py`: plate count, print time and grams (Bambu Studio CLI when configured, otherwise flagged rough).
- `iso_drawing.py`: the ISO drawing generator.
- `render_lib.py`: renders the hero and step images from STLs.
- `check_proposal.py`: optional headless-browser check of the finished page.
- `config.py`: reads and writes the user config.
- `${CLAUDE_SKILL_DIR}/../../examples/glasses/proposal.html`: a finished proposal (three more beside it). Open one to see the target look, and its `stl/` and `tests/` folders for the matching files. If the skill was copied to `~/.claude/skills/` without the examples, skip this.

## Design principles: minimal, blueprint-like
- **Fewer words.** One short line per idea. No captions, hints, eyebrows, repeated notes, badges. If a fact is already in a table or drawing, do not say it again.
- **Grayscale + one accent.** Paper `#f4f4f2` / ink `#161616` / grey for secondary text and rules; dark mode charcoal `#1b1b1b`. The only colour is **amber** for open § unknowns. Renders and step images are shown in grey (CSS filter). No green, red, teal, tinted fills, pills or shadows.
- **No gridded background.** Structure comes from hairline rules, not boxes.
- **Two typefaces:** IBM Plex Sans (text), IBM Plex Mono (numbers, labels, drawings). Labels are small uppercase mono, one size.
- **One chip style:** plain amber `[§2]`. One table style: hairline rules, mono numerals, no fills.
- Hero has drawing-style corner ticks. Section headers: number + title in mono caps, `+ / −` to collapse. Page width 980 px, 24 px side gutter, 48 px between sections.
- Drawings (ISO sheets) use the same ink and grey as the page, in light and dark.

## Folder layout per project
```
<project>/scripts/    CadQuery + render + proposal build scripts
<project>/stl/        printed parts only
<project>/tests/      test pieces (retired ones in tests/superseded/)
<project>/proposal/   proposal.html, renders/, figs/
```

## Sections, in order
Title and hero come first, unnumbered. Then five numbered sections.

0. **Title + hero.** Plain name; **one-line subtitle** (what is made, printer, material). Under it the hero render: best 3/4 view of the whole assembled object (in context if it mounts on something), rendered from the real STL, never a sketch. No caption. There is no separate Summary paragraph: the subtitle is the summary.
1. **Summary**: a four-cell table. Pieces (and distinct parts); Plates; Print time (total, per-plate underneath); Plastic grams (with material and the reason in a few words). **Plates, time and grams must come from `slice_estimate.estimate(parts, material)`**. Never hand-estimate or count plates by guess. When `estimate` returns `rough: True` (no Bambu Studio), say the figures are rough. Date goes in the footer.
2. **Parts**: one viewer. Top row is the **part bar** (one button per part, fixed, never moves), under it the 3D / Drawing toggle with prev/next, then the 3D view in print orientation (**drag only, no auto-rotation**) or the drawing. Under it: one sentence on what the part does, and the file name. Then one table (part, qty, size, orientation); clicking a row selects the part. A single line **Not printed** lists boards, bolts, felt etc. (mark optional ones).
   **Every part has a drawing**, none clipped, to the drawing standard below. Unknown dimensions are amber § placeholders.
3. **Assembly**: numbered steps, **one sentence each**, with an image of that moment. Before shipping, a **verification pass by a separate agent** (spawn a general-purpose agent, give it each step's image file and sentence, ask for match / mismatch with the reason) confirms each image matches its text; fix or re-render mismatches and re-check those images. This pass is internal: show no badges or notes from it. No part chips, no Check lines (checks live in Verification).
4. **Unknowns & tests**: one table: §, item (script variable underneath in mono), assumed value (amber), resolved by (test piece / measure / resolved). IDs **§1, §2, …** (never M-numbers). Resolved items stay, greyed, with the final value. Below it, **Test print**: minimal, one piece or at most two. A test piece only checks that the design fits: one small copy of the real feature at its drawing size, never a menu of sizes, no ladders, no 0.1 mm steps. If it is wrong the user measures it, edits the script variable and reprints that one feature. Test only fundamental fits and tolerances; what measurement settles is not tested. Row: name, contents, § resolved, grams (from `estimate`; flag over ~30 g). No test render, no extra commentary. Whatever a print can't answer stays "measure only".
5. **Verification**: done **after printing**, by the person holding the parts. One table for test-piece rows (they close §s), part rows (from the drawings) and a final row for the assembled object: part, check, expect ± tolerance, measured (blank), result (blank: pass / adjust and reprint / accept).

Footer: "Designed <date>".

## Drawing standard (Parts): one standard only
Every part has exactly one drawing: an ISO sheet from `T/iso_drawing.py` (`auto_svg(stl, title, feats, notes, unk, res, date=...)`). **No separate hand-made detail drawings and no separate key-dimensions table.** Every relevant measurement is on the sheet:
- `feats`: distances between two edges (walls, gaps, positions, lengths, diameters in a circular view), read from the geometry in mm from the part's lowest corner. Stack further dimensions with `lvl` 2, 3.
- `notes`: everything else (hole sizes seen end-on, mating parts, loads, overhang, open § values). A § value links to the unknowns row, amber while open.
- Projection: first angle, ISO 5456-2, symbol on the sheet; front view, view from the left to its right, top view below. Print orientation. An enlarged view says so under its name.
- Lines ISO 128; dimensions ISO 129-1 (closed arrowheads, text above the line, each feature once, mm without unit symbol); lettering ISO 3098.
- Frame and title block ISO 5457 / 7200: title, document no. (STL name), sheet n/N, scale, unit, material, date; general tolerance ISO 2768-m. Scale reads NTS on screen.
- Check each sheet: nothing clipped, dimension texts do not overlap (move one to a higher `lvl`).

## Printability audit (every proposal, before shipping)
Run the `print-expert` agent (this plugin's agent; its full name is `3d-print-proposal:print-expert`) as an audit loop. Give it the project folder, the printer config (paste the output of `config.py show`), and the round number. It is read-only; you make the edits.
1. **Design stage**, once the parametric model exists and before the page is built. It reviews the overall concept and every part: orientation, overhangs/bridges, layer lines against load paths, thin features, tolerances, warp, part split, and filament or time savings that keep strength.
2. **Fix and re-audit.** Apply its recommendations to the scripts, re-export the STLs, and run the agent again on the changed design. Repeat until every part and the overall design are OK, or **three audit rounds** have run, whichever comes first.
3. **Final pass** on the finished parts and test pieces, to confirm the fixes held and that orientations in the Parts table and drawings match its recommendation. This counts as the last round if the loop has not already ended.
Loop rules:
- Each round, list each finding as resolved, deliberately declined (with the reason, e.g. a trade-off the design needs), or still open. Re-audits check only that status plus any new issues the fixes introduced.
- Do not repeat a fix that did not work; try a different one. A finding the agent re-raises after a declined decision is closed unless it gives new evidence.
- After round three, anything still open is not hidden: tell the user in the reply which findings remain, why, and the risk. Blocking findings still open at that point stop the proposal until the user decides.
Rules:
- Every printed part is audited, including test pieces. Skipping a part is not allowed.
- Blocking findings must be fixed before the proposal is shown. For "change recommended" items, including filament savings, fix or tell the user the trade-off in the reply, not on the page.
- Questions it cannot settle by analysis become § unknowns with a test piece or a measurement.
- The audit is internal: no badges or notes on the page. The Parts table orientation column and the drawings reflect the outcome.

## Rules
- Every numbered section is collapsible (click the heading); the template JS does this.
- Table cells wrap, never overlap.
- Generic: no references to other projects' scripts or wording in the output; the proposal must stand alone.
- Models are parametric CadQuery; STLs in `stl/`, within the configured build volume.
- Test pieces do not need a drawing; they are one small copy of a feature already drawn on its part.
- Check the finished page with `PY T/check_proposal.py <proposal.html> --shots <dir>` when Playwright is installed (offer `pip install playwright && playwright install chromium` once). It flags drawing text past the frame, overlapping labels and a missing 3D view, and saves screenshots to look at. Without it, say the page was not viewed.
- Check the finished page: every part has an uncut drawing, § references resolve, assembly images match text, the subtitle is one line, no grid background, no colour other than amber.
- If unsure about the template, ask the user; they iterate on it with you.
