"""The one design-drawing generator for proposals: an ISO technical drawing sheet built straight from a part's STL.

  ISO 5456-2  first-angle projection (front view, view from the LEFT to its right, top view BELOW), symbol on the sheet
  ISO 128     thick outlines, thin dimension / extension lines
  ISO 129-1   dimensions: closed arrowheads, text above the line (vertical text reads from the right), mm, each feature once
  ISO 5455    a view may be drawn enlarged; its scale is written under it relative to the other views
  ISO 5457 / 7200  sheet frame and title block (title, document no., sheet, scale, unit, general tolerance, material, date)
  ISO 2768-m  general tolerance note

auto_svg(stl, title, feats=(), notes=(), unk=(), res=()) -> inline <svg>
  feats  dimensions placed on the views, read from the geometry. Coordinates are in mm from the part's lowest corner (print orientation):
         dict(v="Front"|"Left"|"Top", d="h"|"v", a=, b=, ref=, side="above"|"below"|"left"|"right", lvl=1)
         d="h": a..b span the view's horizontal axis, ref is the height of the feature edge the extension lines start from (ref2: the b end, if different);
         d="v": a..b span the vertical axis, ref is the horizontal position (ref2: the b end). lvl 1, 2, ... stacks further out (0 is the overall size).
         Front: horizontal x, vertical z.  Left: horizontal y (reversed), vertical z.  Top: horizontal x, vertical y.
  notes  (label, value, section number or None) rows printed on the sheet for values that are not a distance between two edges
         (hole diameters, mating parts, loads). A section number links to the open-measurements row; amber if still open.
  unk    (label, section) amber boxes under the sheet for assumed values.

  Worked example, a block 40 (x) by 20 (y) by 10 (z) mm with a 12 mm wide slot 5 mm from its left end, cut from the top, 6 mm deep:
    feats=[dict(v="Front", d="h", a=0, b=40, ref=10, side="above", lvl=0),     # overall width x, above the front view
           dict(v="Front", d="v", a=0, b=10, ref=0, side="left", lvl=0),       # overall height z, left of the front view
           dict(v="Front", d="h", a=5, b=17, ref=10, side="above", lvl=1),     # slot width, stacked one level further out
           dict(v="Front", d="v", a=4, b=10, ref=17, side="right", lvl=1)]     # slot depth: from its floor (z=4) to the top (z=10)
    notes=[("Slot fits", "12.4 clearance", 2)]   # § 2 links to the unknowns row
"""
import struct, textwrap
from pathlib import Path
import numpy as np

SNAP = (1, 2, 4, 5, 10)


def load_stl(path):
    b = Path(path).read_bytes(); k = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + k * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return a["v"].reshape(-1, 3, 3).astype(float)


def _snap(r):
    return max([k for k in SNAP if k <= r + 1e-9] or [1])


def _visible_runs(P2, W, tris2, tw, ss=4, tol=0.6):
    """Hidden-line removal for one view. P2: (n,2,2) edge end points in px, W: (n,2) their depth toward the viewer (mm),
    tris2/tw: front-facing triangles in px (m,3,2) and depth (m,3). Returns the visible stretches as (n_edge, p0, p1) in px."""
    allp = tris2.reshape(-1, 2)
    x0, y0 = allp.min(0) - 2
    w = int((allp[:, 0].max() - x0 + 2) * ss) + 2; h = int((allp[:, 1].max() - y0 + 2) * ss) + 2
    zb = np.full((h, w), -1e9)
    for t, z in zip(tris2, tw):
        q = (t - [x0, y0]) * ss
        xa, xb = int(max(0, np.floor(q[:, 0].min()))), int(min(w - 1, np.ceil(q[:, 0].max())))
        ya, yb = int(max(0, np.floor(q[:, 1].min()))), int(min(h - 1, np.ceil(q[:, 1].max())))
        den = (q[1, 1] - q[2, 1]) * (q[0, 0] - q[2, 0]) + (q[2, 0] - q[1, 0]) * (q[0, 1] - q[2, 1])
        if xb < xa or yb < ya or abs(den) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(xa, xb + 1) + .5, np.arange(ya, yb + 1) + .5)
        l0 = ((q[1, 1] - q[2, 1]) * (X - q[2, 0]) + (q[2, 0] - q[1, 0]) * (Y - q[2, 1])) / den
        l1 = ((q[2, 1] - q[0, 1]) * (X - q[2, 0]) + (q[0, 0] - q[2, 0]) * (Y - q[2, 1])) / den
        l2 = 1 - l0 - l1
        m = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        sub = zb[ya:yb + 1, xa:xb + 1]; Z = l0 * z[0] + l1 * z[1] + l2 * z[2]
        sub[m & (Z > sub)] = Z[m & (Z > sub)]
    out = []
    for i, ((a, b), (wa, wb)) in enumerate(zip(P2, W)):
        n = max(2, int(np.hypot(*(b - a)) * ss / 2))
        u = np.linspace(0, 1, n + 1)[:, None]
        pts = a + (b - a) * u; wd = wa + (wb - wa) * u[:, 0]
        ix = np.clip(((pts[:, 0] - x0) * ss).astype(int), 0, w - 1); iy = np.clip(((pts[:, 1] - y0) * ss).astype(int), 0, h - 1)
        # the nearest cell may sit just outside the silhouette; a point is hidden only if the buffer is clearly closer in all 3x3 neighbours
        near = np.minimum.reduce([zb[np.clip(iy + dy, 0, h - 1), np.clip(ix + dx, 0, w - 1)] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
        vis = ~(near > wd + tol)
        j = 0
        while j < len(vis):
            if vis[j]:
                k = j
                while k + 1 < len(vis) and vis[k + 1]: k += 1
                if k > j: out.append((i, pts[j], pts[k]))
                j = k + 1
            else:
                j += 1
    return out


def auto_svg(path, title="", feats=(), notes=(), unk=(), res=(), material="PETG", date="2026-10-18"):
    T = load_stl(path)
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); L = np.linalg.norm(N, axis=1); keep = L > 1e-9
    T, N = T[keep], N[keep] / L[keep, None]
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); ext = hi - lo
    ids = np.unique(np.round(T.reshape(-1, 3), 3), axis=0, return_inverse=True)[1].reshape(-1, 3)
    edges = {}
    for f, (a, b, c) in enumerate(ids):
        for e in ((a, b), (b, c), (c, a)):
            edges.setdefault((min(e), max(e)), []).append(f)
    pts = {}
    for f, tri in enumerate(T):
        for j in range(3): pts[ids[f][j]] = tri[j]

    # views, ISO 5456-2 first angle: toward-viewer vector, horizontal STL axis, its sign, vertical STL axis, width cap, height cap (px)
    V = {"Front": (np.array([0, -1, 0.]), 0, 1, 2, 320, 240), "Left": (np.array([-1, 0, 0.]), 1, -1, 2, 320, 240), "Top": (np.array([0, 0, 1.]), 0, 1, 1, 560, 300)}
    size = {n: (ext[v[1]], ext[v[3]]) for n, v in V.items()}
    fit = {n: min(10.0, V[n][4] / size[n][0], V[n][5] / size[n][1]) for n in V}
    s0 = min(fit.values())
    k = {n: _snap(fit[n] / s0) for n in V}
    sc = {n: s0 * k[n] for n in V}
    wpx = {n: size[n][0] * sc[n] for n in V}; hpx = {n: size[n][1] * sc[n] for n in V}

    F = [dict(f) for f in feats]
    def lv(view, sides): return max([f["lvl"] for f in F if f["v"] == view and f["side"] in sides] + [0])
    off = lambda l: 22 + 22 * l
    ox = 26 + off(max(lv("Front", ("left",)), lv("Top", ("left",))))
    oy = 24 + off(max(lv("Front", ("above",)), lv("Left", ("above",))))
    top_above = off(lv("Top", ("above",))) + 6 if (k["Top"] != k["Front"] or lv("Top", ("above",))) else 0
    has_below = any(f["side"] == "below" and f["v"] in ("Front", "Left") for f in F)
    g = max(44, 30 + top_above + (off(max(lv("Front", ("below",)), lv("Left", ("below",)))) if has_below else 0))
    rowh = max(hpx["Front"], hpx["Left"])
    pos = {"Front": (ox, oy), "Left": (ox + wpx["Front"] + g, oy), "Top": (ox, oy + rowh + g)}

    o = []
    def hdim(xa, xb, y, yfrom, txt, yfrom_b=None):
        yfrom_b = yfrom if yfrom_b is None else yfrom_b
        sgn = 1 if y > yfrom else -1
        e1, e2, e1b = yfrom + 2 * sgn, y + 4 * sgn, yfrom_b + 2 * sgn
        o.append(f'<line class="ext" x1="{xa:.1f}" y1="{e1:.1f}" x2="{xa:.1f}" y2="{e2:.1f}"/><line class="ext" x1="{xb:.1f}" y1="{e1b:.1f}" x2="{xb:.1f}" y2="{e2:.1f}"/>'
                 f'<line class="dl" x1="{xa:.1f}" y1="{y:.1f}" x2="{xb:.1f}" y2="{y:.1f}"/>'
                 f'<text class="b" x="{(xa + xb) / 2:.1f}" y="{y - 4:.1f}" text-anchor="middle" style="font-size:11px">{txt}</text>')
    def vdim(ya, yb, x, xfrom, txt, xfrom_b=None):
        xfrom_b = xfrom if xfrom_b is None else xfrom_b
        sgn = 1 if x > xfrom else -1
        e1, e2, e1b = xfrom + 2 * sgn, x + 4 * sgn, xfrom_b + 2 * sgn
        o.append(f'<line class="ext" x1="{e1:.1f}" y1="{ya:.1f}" x2="{e2:.1f}" y2="{ya:.1f}"/><line class="ext" x1="{e1b:.1f}" y1="{yb:.1f}" x2="{e2:.1f}" y2="{yb:.1f}"/>'
                 f'<line class="dl" x1="{x:.1f}" y1="{ya:.1f}" x2="{x:.1f}" y2="{yb:.1f}"/>'
                 f'<text class="b" transform="translate({x - 4:.1f} {(ya + yb) / 2:.1f}) rotate(-90)" text-anchor="middle" style="font-size:11px">{txt}</text>')
    fmt = lambda v: f"{v:.1f}"

    for name, (d, ax, sg, ay, _, _) in V.items():
        x0, y0 = pos[name]; s = sc[name]; w, h = wpx[name], hpx[name]
        px = (lambda p, ax=ax, x0=x0, s=s: x0 + (p[ax] - lo[ax]) * s) if sg > 0 else (lambda p, ax=ax, x0=x0, s=s: x0 + (hi[ax] - p[ax]) * s)
        py = lambda p, ay=ay, y0=y0, s=s: y0 + (hi[ay] - p[ay]) * s
        front = N @ d > 1e-6
        fill = "".join(f"M{px(t[0]):.1f} {py(t[0]):.1f}L{px(t[1]):.1f} {py(t[1]):.1f}L{px(t[2]):.1f} {py(t[2]):.1f}Z" for t in T[front])
        cand = []
        for (a, b), fs in edges.items():
            if len(fs) != 2: continue
            f1, f2 = fs; s1, s2 = front[f1], front[f2]
            if (N[f1] @ N[f2] < 0.9 and (s1 or s2)) or s1 != s2:
                cand.append((a, b))
        # ISO 128: hidden edges are not drawn. Keep only the stretches of each edge that no nearer surface covers.
        P2 = np.array([[[px(pts[a]), py(pts[a])], [px(pts[b]), py(pts[b])]] for a, b in cand]).reshape(-1, 2, 2)
        Wd = np.array([[pts[a] @ d, pts[b] @ d] for a, b in cand]).reshape(-1, 2)
        tri2 = np.array([[[px(v), py(v)] for v in t] for t in T[front]]); triw = T[front] @ d
        lines = [f"M{p0[0]:.1f} {p0[1]:.1f}L{p1[0]:.1f} {p1[1]:.1f}" for _, p0, p1 in _visible_runs(P2, Wd, tri2, triw)]
        o.append(f'<g opacity=".18"><path d="{fill}" fill="var(--accent)" stroke="var(--accent)" stroke-width=".6"/></g>')
        o.append(f'<path d="{"".join(lines)}" fill="none" stroke="var(--fg)" stroke-width="1.6" stroke-linejoin="round"/>')
        sc_txt = "" if k[name] == 1 else f" · scale ×{k[name]} against the other views"
        o.append(f'<text x="{x0:.0f}" y="{y0 + h + 14:.0f}" style="font-size:10px">{name} view{sc_txt}</text>')
        X = lambda c, x0=x0, s=s, sg=sg, ax=ax: x0 + (c * s if sg > 0 else (ext[ax] - c) * s)
        Y = lambda c, y0=y0, s=s, ay=ay: y0 + (ext[ay] - c) * s
        W_, H_ = size[name]
        if name == "Front":
            hdim(x0, x0 + w, y0 - off(0), y0, fmt(W_)); vdim(y0, y0 + h, x0 - off(0), x0, fmt(H_))
        elif name == "Left":
            hdim(x0, x0 + w, y0 - off(0), y0, fmt(W_))
            if k["Left"] != k["Front"]: vdim(y0, y0 + h, x0 + w + off(0), x0 + w, fmt(H_))
        else:
            vdim(y0, y0 + h, x0 - off(0), x0, fmt(H_))
            if k["Top"] != k["Front"]: hdim(x0, x0 + w, y0 - off(0), y0, fmt(W_))
        for f in (f for f in F if f["v"] == name):
            lab = f.get("label") or fmt(abs(f["b"] - f["a"]))
            if f["d"] == "h":
                yl = (y0 - off(f["lvl"])) if f["side"] == "above" else (y0 + h + off(f["lvl"]) + 6)
                hdim(X(f["a"]), X(f["b"]), yl, Y(f["ref"]), lab, Y(f["ref2"]) if "ref2" in f else None)
            else:
                xl = (x0 - off(f["lvl"])) if f["side"] == "left" else (x0 + w + off(f["lvl"]))
                vdim(Y(f["a"]), Y(f["b"]), xl, X(f["ref"]), lab, X(f["ref2"]) if "ref2" in f else None)

    # notes: values that are not a distance between two edges
    below_top = any(f["side"] == "below" and f["v"] == "Top" for f in F)
    yb = pos["Top"][1] + hpx["Top"] + 38 + (off(lv("Top", ("below",))) if below_top else 0)
    if notes:
        o.append(f'<text class="b" x="20" y="{yb:.0f}" style="font-size:11px">Further dimensions and notes (mm)</text>')
        # two columns while every note is short; otherwise one full-width column. Long values wrap, nothing runs off the sheet.
        CH = 6.5                                           # px per character (mono) at 10.5 px, rounded up so nothing runs off the sheet
        two = all(len(lab) + len(str(val)) + 6 <= 400 / CH for lab, val, n in notes)
        cap = int((400 if two else 810) / CH)
        half = (len(notes) + 1) // 2 if two else len(notes)
        ycol, rows = [yb + 16, yb + 16], 0
        for i, (lab, val, n) in enumerate(notes):
            col = 0 if (not two or i < half) else 1
            cx, cy = (20 if col == 0 else 440), ycol[col]
            cls = "b" if n is None else ("b ok-t" if n in res else "b unk-t")
            suffix = f" §{n}" if n is not None else ""
            prefix = f"{lab}: "
            lines = textwrap.wrap(str(val) + suffix, width=max(20, cap - len(prefix)), break_long_words=True) or [""]
            if len(lines) > 1:                              # continuation lines are indented under the value
                lines = [lines[0]] + textwrap.wrap(" ".join(lines[1:]), width=max(20, cap - 2), break_long_words=True)
            for j, ln in enumerate(lines):
                if j == 0: t = f'<text x="{cx}" y="{cy:.0f}" style="font-size:10.5px">{prefix}<tspan class="{cls}">{ln}</tspan></text>'
                else: t = f'<text x="{cx + 12}" y="{cy:.0f}" style="font-size:10.5px"><tspan class="{cls}">{ln}</tspan></text>'
                o.append(f'<a href="#q{n}">{t}</a>' if n is not None else t)
                cy += 13 if j < len(lines) - 1 else 15
            ycol[col] = cy
        yb = max(ycol) + 2

    # title block (ISO 7200, simplified) in a frame (ISO 5457), projection symbol (ISO 5456-2)
    tb_y, tb_h = yb + 10, 62
    Ht = tb_y + tb_h + 10
    cells = [("Title", title, 0, 0, 330, 34), ("Document no.", Path(path).stem, 330, 0, 160, 34), ("Sheet", "1 / 1", 490, 0, 70, 34),
             ("Scale", "NTS (on screen)", 0, 34, 120, 28), ("Unit", "mm", 120, 34, 50, 28), ("General tolerance", "ISO 2768-m", 170, 34, 120, 28),
             ("Material", material, 290, 34, 120, 28), ("Date", date, 410, 34, 150, 28)]
    tb = [f'<rect x="10" y="10" width="840" height="{Ht - 20:.0f}" fill="none" stroke="var(--fg)" stroke-width="1.6"/>']
    bx = 850 - 560
    tb.append(f'<rect x="{bx}" y="{tb_y:.0f}" width="560" height="{tb_h}" fill="none" stroke="var(--fg)" stroke-width="1.2"/>')
    for lab, val, cx, cy, cw, ch in cells:
        tb.append(f'<rect x="{bx + cx}" y="{tb_y + cy:.0f}" width="{cw}" height="{ch}" fill="none" stroke="var(--fg)" stroke-width=".7"/>'
                  f'<text x="{bx + cx + 4}" y="{tb_y + cy + 9:.0f}" style="font-size:8px">{lab}</text>'
                  f'<text class="b" x="{bx + cx + 6}" y="{tb_y + cy + ch - 6:.0f}" style="font-size:{14 if lab == "Title" else 11}px">{val}</text>')
    sx, sy = 40, tb_y + 30
    tb.append(f'<g stroke="var(--fg)" stroke-width="1.2" fill="none"><path d="M{sx} {sy - 9}L{sx + 26} {sy - 15}L{sx + 26} {sy + 15}L{sx} {sy + 9}Z"/>'
              f'<circle cx="{sx + 52}" cy="{sy}" r="15"/><circle cx="{sx + 52}" cy="{sy}" r="9"/>'
              f'<path d="M{sx - 6} {sy}H{sx + 32}M{sx + 32} {sy}H{sx + 72}" stroke-dasharray="6 2 1 2" stroke-width=".6"/></g>'
              f'<text x="{sx + 80}" y="{sy - 4}" style="font-size:9px">ISO 5456-2</text><text x="{sx + 80}" y="{sy + 8}" style="font-size:9px">first angle</text>')
    if unk:
        xa, ya = 20, Ht + 4
        for label, n in unk:
            wbox = 14 + 6.6 * (len(label) + 4)
            if xa + wbox > 850: xa, ya = 20, ya + 28
            o.append(f'<a href="#q{n}"><rect class="unk-box" x="{xa:.0f}" y="{ya:.0f}" width="{wbox:.0f}" height="22" rx="3"/>'
                     f'<text class="unk-t" x="{xa + 8:.0f}" y="{ya + 15:.0f}">{label} ? §{n}</text></a>')
            xa += wbox + 8
        Ht = ya + 32
    return (f'<svg viewBox="0 0 860 {Ht:.0f}" role="img" aria-label="ISO drawing of {title}: first-angle projection, dimensions in mm, title block">'
            + "".join(tb) + "".join(o) + "</svg>")
