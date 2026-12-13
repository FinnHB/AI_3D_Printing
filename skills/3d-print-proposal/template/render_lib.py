"""Small numpy z-buffer renderer for the hero and assembly-step images. No GPU, no extra viewer: numpy + Pillow only.

    import sys; sys.path.insert(0, "<T>")
    from render_lib import stl, box, cq_mesh, place, render
    part  = stl("stl/hook.stl", "print")                        # the printed part, from the real STL
    wall  = box((-60, -10, -200), (60, 0, 0), "context")        # stand-in for what it mounts on (boards, wall, shelf ...)
    render([wall, part], az=-38, el=18, W=1600, H=1100, path="proposal/renders/hero.jpg")

A mesh is (vertices Nx3, faces Mx3, colour). Colour is a name from COLORS or an (r, g, b) tuple of 0..1.
World frame: Z up. az rotates the camera about Z (0 = looking along +Y), el is its elevation, both in degrees.
focus=(lo, hi) frames that world box instead of all meshes. It crops: anything outside the box is cut off, so size it to include
every mesh you want to see. Position a part with `rot` (degrees about X, Y, Z, applied in that order about the origin) and then
`offset`, e.g. stl(path, rot=(0, 0, 90), offset=(10, 0, 5)). Use the same helper to show a part mid-motion in an assembly step.
Keep the palette: the printed part in the accent colour, everything else muted; the page shows images in grey anyway.
"""
import math, re, struct
from pathlib import Path
import numpy as np
from PIL import Image

COLORS = {"print": (0.05, 0.50, 0.50), "context": (0.55, 0.57, 0.60), "wood": (0.65, 0.50, 0.32), "dark": (0.22, 0.23, 0.26),
          "metal": (0.70, 0.72, 0.75), "accent": (0.78, 0.45, 0.30)}


def _color(c):
    return np.array(COLORS[c] if isinstance(c, str) else c, float)


def _read_stl(path):
    data = Path(path).read_bytes()
    n = struct.unpack("<I", data[80:84])[0] if len(data) >= 84 else -1
    if len(data) == 84 + 50 * n:                      # binary STL
        rec = np.frombuffer(data[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n)
        tri = rec["v"].astype(float).reshape(-1, 3)
    else:                                              # ASCII STL
        tri = np.array([[float(x) for x in m] for m in re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data)], float)
    # weld identical vertices so the mesh is indexed
    v, inv = np.unique(np.round(tri, 5), axis=0, return_inverse=True)
    return v, inv.reshape(-1, 3)


def place(mesh, rot=(0, 0, 0), offset=(0, 0, 0)):
    """Rotate a mesh (degrees about X, then Y, then Z, about the origin) and move it."""
    v, f, col = mesh
    rx, ry, rz = (math.radians(a) for a in rot)
    X = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Y = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Z = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    return v @ (Z @ Y @ X).T + np.array(offset, float), f, col


def stl(path, color="print", rot=(0, 0, 0), offset=(0, 0, 0)):
    v, f = _read_stl(path)
    return place((v, f, color), rot, offset)


def box(lo, hi, color="context"):
    """An axis-aligned box from two corners: a quick stand-in for boards, walls, shelves."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    f = np.array([t for a, b, c, d in q for t in ((a, b, c), (a, c, d))])
    return v, f, color


def cq_mesh(shape, color="context", rot=(0, 0, 0), offset=(0, 0, 0), tol=0.25):
    """A CadQuery Workplane or Shape as a mesh (needs cadquery)."""
    s = shape.val() if hasattr(shape, "val") else shape
    v, f = s.tessellate(tol, 0.3)
    return place((np.array([[p.x, p.y, p.z] for p in v]), np.array(f), color), rot, offset)


def _normals(v, f):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    n = np.cross(b - a, c - a)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def render(meshes, az=-38, el=18, W=1400, H=900, ss=2, path=None, focus=None, margin=0.92):
    az, el = math.radians(az), math.radians(el)
    d = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])   # towards the camera
    right = np.cross([0, 0, 1], d); right /= np.linalg.norm(right)
    up = np.cross(d, right)
    fr = np.vstack([m[0] for m in meshes])
    if focus:
        lo, hi = map(np.array, focus)
        fr = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    ctr = (fr.min(0) + fr.max(0)) / 2
    p = np.c_[(fr - ctr) @ right, (fr - ctr) @ up]
    scale = min(W * ss * margin / max(np.ptp(p[:, 0]), 1e-6), H * ss * margin / max(np.ptp(p[:, 1]), 1e-6))
    w, h = W * ss, H * ss
    img = np.zeros((h, w, 3)); zb = np.full((h, w), -1e9)
    img[:] = np.linspace(0.97, 0.86, h)[:, None, None] * np.array([0.93, 0.95, 0.97])
    l1 = d * 0.6 + up * 0.7 - right * 0.4; l1 /= np.linalg.norm(l1)
    l2 = d * 0.3 + right * 0.8 + up * 0.2; l2 /= np.linalg.norm(l2)
    for v, f, col in meshes:
        base = _color(col); n = _normals(v, f)
        n = np.where(((n @ d) < 0)[:, None], -n, n)
        shade = 0.42 + 0.55 * np.clip(n @ l1, 0, 1) + 0.20 * np.clip(n @ l2, 0, 1)
        sx = (v - ctr) @ right * scale + w / 2; sy = h / 2 - (v - ctr) @ up * scale; sz = (v - ctr) @ d
        for t in range(len(f)):
            i0, i1, i2 = f[t]
            x0, y0, x1, y1, x2, y2 = sx[i0], sy[i0], sx[i1], sy[i1], sx[i2], sy[i2]
            xmin, xmax = int(max(0, math.floor(min(x0, x1, x2)))), int(min(w - 1, math.ceil(max(x0, x1, x2))))
            ymin, ymax = int(max(0, math.floor(min(y0, y1, y2)))), int(min(h - 1, math.ceil(max(y0, y1, y2))))
            if xmax < xmin or ymax < ymin:
                continue
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-9:
                continue
            X, Y = np.meshgrid(np.arange(xmin, xmax + 1) + 0.5, np.arange(ymin, ymax + 1) + 0.5)
            a = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den
            b = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den
            c = 1 - a - b
            m = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
            if not m.any():
                continue
            Z = a * sz[i0] + b * sz[i1] + c * sz[i2]
            sub = zb[ymin:ymax + 1, xmin:xmax + 1]; upd = m & (Z > sub); sub[upd] = Z[upd]
            img[ymin:ymax + 1, xmin:xmax + 1][upd] = np.clip(base * shade[t], 0, 1)
    im = Image.fromarray((img * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        im.save(path, quality=88, optimize=True)
    return im
