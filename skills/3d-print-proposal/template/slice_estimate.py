"""Print estimate for a set of STLs: plate count, time and grams.

    from slice_estimate import estimate
    est = estimate([(Path("stl/a.stl"), 2), (Path("stl/b.stl"), 1)], material="PETG")   # optional: layer=..., wall_loops="3", ...
    est -> dict(plates=[dict(time_s, grams)], plates_n, time_s, grams, pieces, rough)

With slicer.type "bambu_studio" in the config, the parts are auto-arranged and sliced by Bambu Studio's CLI (real figures,
rough=False). Otherwise a volume-based guess is returned (rough=True): the proposal must then say the figures are rough.
Rotation is off: STLs are saved in print orientation.
"""
import json, math, re, struct, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config as C

_ASCII_V = re.compile(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)")


def _hms(s):
    t = {u: int(n) for n, u in re.findall(r"(\d+)([dhms])", s)}
    return t.get("d", 0) * 86400 + t.get("h", 0) * 3600 + t.get("m", 0) * 60 + t.get("s", 0)


def _grams(gcode, dia, dens):
    """Net filament = sum of every relative E move (retractions cancel their un-retracts)."""
    e = 0.0
    for ln in gcode.read_text().splitlines():
        if ln.startswith("G1") and " E" in ln:
            m = re.search(r" E(-?[\d.]+)", ln)
            if m:
                e += float(m.group(1))
    return e * math.pi * (dia / 2) ** 2 * dens / 1000


def stl_volume_mm3(path):
    """Signed volume of a closed STL (binary or ASCII)."""
    data = Path(path).read_bytes()
    tris = []
    if len(data) >= 84 and 84 + 50 * struct.unpack("<I", data[80:84])[0] == len(data):
        n = struct.unpack("<I", data[80:84])[0]
        for i in range(n):
            v = struct.unpack("<12fH", data[84 + 50 * i:134 + 50 * i])
            tris.append((v[3:6], v[6:9], v[9:12]))
    else:
        vs = [tuple(float(x) for x in m) for m in _ASCII_V.findall(data)]
        tris = [tuple(vs[i:i + 3]) for i in range(0, len(vs) - 2, 3)]
    vol = 0.0
    for a, b, c in tris:
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return abs(vol)


def rough_estimate(parts, material, volume_plates=None):
    """Volume x density x ~0.5 (walls + infill) for grams, ~8 g/h for time. Plates by build-area guess."""
    dens = C.DENSITY.get(material, 1.25)
    grams = sum(stl_volume_mm3(p) / 1000 * dens * 0.5 * q for p, q in parts)
    n = sum(q for _, q in parts)
    plates = max(1, math.ceil(n / 4))
    per = [dict(time_s=round(grams / plates / 8 * 3600), grams=grams / plates) for _ in range(plates)]
    return dict(plates=per, plates_n=plates, pieces=n, time_s=sum(p["time_s"] for p in per), grams=grams, rough=True)


def _filament_profile(prof, material, code, nozzle):
    """Find 'Bambu <material> Basic @BBL <code> ...' for this printer; None when the install has no match."""
    d = prof / "filament"
    for pat in (f"Bambu {material} Basic @BBL {code} {nozzle} nozzle", f"Bambu {material} Basic @BBL {code}"):
        if (d / f"{pat}.json").is_file():
            return pat
    hits = sorted(d.glob(f"Bambu {material} Basic @BBL {code}*.json"))
    return hits[0].stem if hits else None


def estimate(parts, material=None, layer=None, **process):
    """process: overrides for the process profile, e.g. wall_loops="3", outer_wall_speed=["150"]."""
    cfg = C.load() or dict(C.DEFAULTS)
    material = (material or cfg.get("default_material", "PLA")).upper()
    sl = cfg.get("slicer", {})
    parts = [(Path(p), q) for p, q in parts]
    if sl.get("type") != "bambu_studio":
        return rough_estimate(parts, material)
    lay = C.bambu_layout(sl.get("root", ""))
    if not lay:
        print("Bambu Studio not found at the configured path: using a rough estimate", file=sys.stderr)
        return rough_estimate(parts, material)
    exe, prof = lay
    layer = layer or sl["process_profile"]
    code = layer.split("@BBL")[-1].strip()
    fname = _filament_profile(prof, material, code, f"{cfg['printer'].get('nozzle_mm', 0.4)}")
    if not fname:
        print(f"No Bambu filament profile for {material} on {code}: using a rough estimate", file=sys.stderr)
        return rough_estimate(parts, material)
    dens = C.DENSITY.get(material, 1.25)
    out = Path(tempfile.mkdtemp(prefix="slice_"))
    fil = C.flatten(prof, "filament", fname); fil["filament_density"] = [str(dens)]
    fil_path = out / "filament.json"; fil_path.write_text(json.dumps(fil))
    # the machine and process profiles inherit too: flatten them, or the CLI silently falls back to its own defaults
    mach_path = out / "machine.json"; mach_path.write_text(json.dumps(C.flatten(prof, "machine", sl["machine_profile"])))
    proc = C.flatten(prof, "process", layer); proc.update(process)
    proc_path = out / "process.json"; proc_path.write_text(json.dumps(proc))
    stls = [str(p) for p, q in parts for _ in range(q)]
    cmd = [str(exe), "--arrange", "1", "--slice", "0", "--curr-bed-type", "Textured PEI Plate", "--outputdir", str(out),
           "--load-settings", f"{mach_path};{proc_path}", "--load-filaments", str(fil_path), *stls]
    subprocess.run(cmd, capture_output=True, timeout=1800)
    plates = []
    for g in sorted(out.glob("plate_*.gcode"), key=lambda p: int(re.search(r"\d+", p.stem).group())):
        txt = g.read_text()
        t = re.search(r"total estimated time: ([\dhmsd ]+)", txt)
        dia = float(re.search(r"; filament_diameter = ([\d.]+)", txt).group(1))
        plates.append(dict(time_s=_hms(t.group(1)), grams=_grams(g, dia, dens)))
    if not plates:
        print("Bambu Studio produced no plates: using a rough estimate", file=sys.stderr)
        return rough_estimate(parts, material)
    return dict(plates=plates, plates_n=len(plates), pieces=len(stls), rough=False,
                time_s=sum(p["time_s"] for p in plates), grams=sum(p["grams"] for p in plates))


def fmt_time(s):
    h, m = divmod(round(s / 60), 60)
    return f"{h} h {m:02d} m" if h else f"{m} m"


if __name__ == "__main__":
    stl = Path(sys.argv[1])
    print(estimate([(stl, int(sys.argv[2]) if len(sys.argv) > 2 else 1)]))
