"""User config for the 3d-print-proposal workflow: printer, material, slicer.

    python3 config.py show      print the active config as JSON, or MISSING
    python3 config.py detect    print what this machine offers (Bambu Studio path, printer profiles, python packages)
    python3 config.py write '<json>'   validate and write ./3d-print-proposal.json
    python3 config.py check     list missing python packages

Lookup order: ./3d-print-proposal.json (searched upward from the cwd), then ~/.3d-print-proposal.json.
"""
import json, os, platform, subprocess, sys
from pathlib import Path

NAME = "3d-print-proposal.json"
DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21}   # g/cm3
DEFAULTS = {
    "printer": {"name": "", "build_volume_mm": [180, 180, 180], "nozzle_mm": 0.4, "enclosed": False},
    "default_material": "PLA",
    "slicer": {"type": "none"},    # "bambu_studio" gives real plate / time / gram estimates; "none" gives rough ones
    "python": "",                  # interpreter that has numpy / cadquery (a project venv); empty = system python3
}


def find_config(start=None):
    p = Path(start or Path.cwd()).resolve()
    for d in [p, *p.parents]:
        if (d / NAME).is_file():
            return d / NAME
    home = Path.home() / ("." + NAME)
    return home if home.is_file() else None


def load(start=None):
    """Active config merged over DEFAULTS, or None when the user has not run setup yet."""
    f = find_config(start)
    if not f:
        return None
    cfg = json.loads(f.read_text())
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    for k, v in cfg.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    out["_path"] = str(f)
    return out


def bambu_candidates():
    s = platform.system()
    if s == "Darwin":
        return [Path("/Applications/BambuStudio.app/Contents"), Path.home() / "Applications/BambuStudio.app/Contents"]
    if s == "Windows":
        pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
        return [Path(p) / "Bambu Studio" for p in pf]
    return [Path("/opt/BambuStudio"), Path.home() / "BambuStudio", Path("/usr/share/BambuStudio")]


def bambu_layout(root):
    """(executable, profiles dir) for an install root, or None."""
    root = Path(root)
    for exe, prof in [("MacOS/BambuStudio", "Resources/profiles/BBL"), ("bambu-studio.exe", "resources/profiles/BBL"),
                      ("bambu-studio", "resources/profiles/BBL"), ("bin/bambu-studio", "resources/profiles/BBL")]:
        if (root / exe).is_file() and (root / prof).is_dir():
            return root / exe, root / prof
    return None


def flatten(prof_dir, kind, name):
    """The Bambu CLI cannot resolve `inherits`: merge the chain base -> child into one settings dict."""
    d = json.loads((Path(prof_dir) / kind / f"{name}.json").read_text())
    base = flatten(prof_dir, kind, d["inherits"]) if d.get("inherits") else {}
    base.update({k: v for k, v in d.items() if k != "inherits"})
    return base


def _volume(prof_dir, name):
    d = flatten(prof_dir, "machine", name)
    xs = [float(p.split("x")[0]) for p in d.get("printable_area", [])]
    ys = [float(p.split("x")[1]) for p in d.get("printable_area", [])]
    h = float(d.get("printable_height", 0) or 0)
    if not xs or not h:
        return None
    return [round(max(xs) - min(xs)), round(max(ys) - min(ys)), round(h)], d.get("default_print_profile", "")


def find_venv_python(start=None):
    """First .venv python found in the cwd or a parent folder, else None."""
    p = Path(start or Path.cwd()).resolve()
    for d in [p, *p.parents]:
        for rel in (".venv/bin/python", ".venv/Scripts/python.exe"):
            if (d / rel).is_file():
                return str(d / rel)
    return None


def detect():
    py = (load() or {}).get("python") or find_venv_python() or sys.executable
    info = {"os": platform.system(), "python": py, "bambu_studio": None, "printers": [], "packages": {}}
    for root in bambu_candidates():
        lay = bambu_layout(root)
        if lay:
            exe, prof = lay
            info["bambu_studio"] = {"root": str(root)}
            for f in sorted((prof / "machine").glob("*.json")):
                if f.stem.endswith("0.4 nozzle") and "template" not in f.stem:
                    try:
                        v = _volume(prof, f.stem)
                    except Exception:
                        v = None
                    if v:
                        info["printers"].append({"machine_profile": f.stem, "build_volume_mm": v[0], "process_profile": v[1]})
            break
    info["packages"] = check(py)
    return info


def check(py=None):
    """Which packages the given interpreter (default: the config's `python`, a project venv, or this one) can import."""
    py = py or (load() or {}).get("python") or find_venv_python() or sys.executable
    need = {"numpy": "iso drawings (required)", "PIL": "image downscaling in the page build (pillow, recommended)",
            "trimesh": "print-expert STL inspection (recommended)", "cadquery": "writing the parametric models (required to design)"}
    code = "import importlib.util,json;print(json.dumps({m: importlib.util.find_spec(m) is not None for m in %r}))" % list(need)
    try:
        have = json.loads(subprocess.run([py, "-c", code], capture_output=True, text=True, timeout=60).stdout)
    except Exception:
        have = {}
    return {m: {"installed": bool(have.get(m)), "for": why} for m, why in need.items()}


def write(cfg_json, dest=None):
    cfg = json.loads(cfg_json)
    p = cfg.get("printer", {})
    vol = p.get("build_volume_mm")
    if not (isinstance(vol, list) and len(vol) == 3 and all(isinstance(v, (int, float)) and v > 0 for v in vol)):
        raise SystemExit("printer.build_volume_mm must be [x, y, z] in mm")
    if not p.get("name"):
        raise SystemExit("printer.name is required")
    if cfg.get("default_material", "PLA").upper() not in DENSITY:
        raise SystemExit(f"default_material must be one of {sorted(DENSITY)}")
    cfg["default_material"] = cfg.get("default_material", "PLA").upper()
    f = Path(dest) if dest else Path.cwd() / NAME
    f.write_text(json.dumps(cfg, indent=2) + "\n")
    return f


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "show":
        c = load()
        print(json.dumps(c, indent=2) if c else "MISSING")
    elif cmd == "detect":
        print(json.dumps(detect(), indent=2))
    elif cmd == "check":
        print(json.dumps(check(), indent=2))
    elif cmd == "write":
        print("wrote", write(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
