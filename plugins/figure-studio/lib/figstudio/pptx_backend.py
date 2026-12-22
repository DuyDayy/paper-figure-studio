"""Write matplotlib figures to PowerPoint as editable vector shapes.

Every line, marker set, patch and text of the figure becomes a native PowerPoint object:
paths become freeform shapes (custGeom), text becomes text boxes with real fonts, images
stay pictures. Artists are grouped the way matplotlib draws them (figure > axes > axis,
lines, legend) and groups are named after labels, so a person can open the slide, click
"Legend" or "Line: Ours" and restyle it.

One figure is one slide whose size equals the figure size, so the slide prints at exactly
the size the figure was designed for.
"""
import hashlib
import io
import re
from xml.sax.saxutils import escape

import numpy as np
from matplotlib import rcParams
from matplotlib.backend_bases import RendererBase
from matplotlib.backends.backend_agg import RendererAgg
from matplotlib.backends.backend_mixed import MixedModeRenderer
from matplotlib.path import Path
from matplotlib.transforms import Affine2D

EMU = 12700  # EMU per point
NS = ('xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')

OFFICE_SANS = {"Arial", "Helvetica", "Helvetica Neue", "Calibri", "Segoe UI", "Verdana", "Tahoma", "Aptos"}
OFFICE_SERIF = {"Times New Roman", "Times", "Georgia", "Cambria", "Garamond", "Palatino Linotype", "Book Antiqua"}
GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
    "eta": "η", "theta": "θ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ",
    "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π",
    "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω", "times": "×", "cdot": "·", "pm": "±", "leq": "≤",
    "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "approx": "≈", "sim": "∼", "infty": "∞", "rightarrow": "→",
    "to": "→", "leftarrow": "←", "partial": "∂", "nabla": "∇", "sum": "Σ", "prod": "Π", "int": "∫",
    "circ": "°", "degree": "°", "propto": "∝", "in": "∈", "ell": "ℓ", "prime": "′", "%": "%", ",": " ",
    ";": " ", "!": "", " ": " ", "quad": " ", "mathrm": "", "mathbf": "", "mathit": "", "text": "",
    "mathcal": "", "rm": "", "bf": "", "it": "", "left": "", "right": "", "log": "log", "exp": "exp",
    "max": "max", "min": "min",
}


def _hex(rgb):
    return "%02X%02X%02X" % tuple(int(round(max(0.0, min(1.0, float(v))) * 255)) for v in rgb[:3])


def _color_xml(rgb, alpha=1.0):
    a = "" if alpha >= 0.999 else f'<a:alpha val="{int(round(alpha * 100000))}"/>'
    return f'<a:srgbClr val="{_hex(rgb)}">{a}</a:srgbClr>'


def mathtext_runs(s):
    """Turn simple mathtext ('$\\alpha^{2}_i$ (ms)') into [(text, baseline)] runs; baseline in %·1000."""
    out, i, base = [], 0, 0
    parts = re.split(r"(?<!\\)\$", s)
    for k, part in enumerate(parts):
        if k % 2 == 0:
            if part:
                out.append((part.replace(r"\$", "$"), 0))
            continue
        i, n = 0, len(part)
        buf = ""

        def flush(b, bl):
            if b:
                out.append((b, bl))
        while i < n:
            ch = part[i]
            if ch == "\\":
                m = re.match(r"\\([A-Za-z]+|.)", part[i:])
                name = m.group(1)
                buf += GREEK.get(name, name if len(name) == 1 else "")
                i += len(m.group(0))
            elif ch in "^_":
                flush(buf, base)
                buf = ""
                bl = 30000 if ch == "^" else -25000
                i += 1
                if i < n and part[i] == "{":
                    depth, j = 1, i + 1
                    while j < n and depth:
                        depth += {"{": 1, "}": -1}.get(part[j], 0)
                        j += 1
                    sub = part[i + 1:j - 1]
                    i = j
                else:
                    sub = part[i:i + 1]
                    i += 1
                sub_runs = mathtext_runs("$" + sub + "$")
                out.extend((t, bl) for t, _ in sub_runs)
            elif ch in "{}":
                i += 1
            else:
                buf += "\u2212" if ch == "-" else ch
                i += 1
        flush(buf, base)
    return out or [("", 0)]


class _Node:
    __slots__ = ("kind", "name", "children")

    def __init__(self, kind, name):
        self.kind, self.name, self.children = kind, name, []


class RendererPPTX(RendererBase):
    """Collects drawing calls into a tree of shapes; `slide_xml()` serialises it."""

    def __init__(self, width_pt, height_pt, image_dpi=300):
        super().__init__()
        self.width, self.height = width_pt, height_pt
        self.image_dpi = image_dpi
        self._agg = RendererAgg(10, 10, 720)  # text metrics only; high dpi avoids per-glyph rounding
        self.root = _Node("root", "Figure")
        self._stack = [self.root]
        self.images = []  # (key, png bytes)

    # -- renderer protocol ---------------------------------------------------
    def flipy(self):
        return False

    def get_canvas_width_height(self):
        return self.width, self.height

    def get_text_width_height_descent(self, s, prop, ismath):
        return tuple(v / 10 for v in self._agg.get_text_width_height_descent(s, prop, ismath))

    def option_image_nocomposite(self):
        return True

    def option_scale_image(self):
        return False

    def get_image_magnification(self):
        return self.image_dpi / 72.0

    def open_group(self, s, gid=None):
        node = _Node(s, gid or s)
        self._stack[-1].children.append(node)
        self._stack.append(node)

    def close_group(self, s):
        if len(self._stack) > 1:
            self._stack.pop()

    def _add(self, item):
        self._stack[-1].children.append(item)

    # -- paths ---------------------------------------------------------------
    @staticmethod
    def _stroke(gc):
        lw = gc.get_linewidth()
        rgba = gc.get_rgb()
        if lw <= 0 or rgba is None or (len(rgba) > 3 and rgba[3] == 0):
            return None
        offset, dashes = gc.get_dashes()
        return dict(w=lw, rgb=tuple(rgba[:3]), a=rgba[3] if len(rgba) > 3 else 1.0,
                    dash=tuple(dashes) if dashes else None, cap=gc.get_capstyle(), join=gc.get_joinstyle())

    @staticmethod
    def _fill(gc, rgbFace):
        if rgbFace is None:
            return None
        a = gc.get_alpha() if gc.get_forced_alpha() else (rgbFace[3] if len(rgbFace) > 3 else 1.0)
        if a == 0:
            return None
        return dict(rgb=tuple(rgbFace[:3]), a=a, hatch=gc.get_hatch(),
                    hatch_rgb=tuple(gc.get_hatch_color()[:3]) if gc.get_hatch() else None)

    def _segments(self, path, transform, clip=None):
        """Path -> list of subpaths [(code, pts)] in points (y up)."""
        segs, start = [], None
        for verts, code in path.iter_segments(transform, simplify=False, curves=True, clip=clip):
            pts = np.asarray(verts, float).reshape(-1, 2)
            if not np.all(np.isfinite(pts)):
                continue
            if code == Path.MOVETO:
                start = pts[-1:]
            elif code == Path.CLOSEPOLY:
                # matplotlib leaves an arbitrary vertex (often 0,0) on CLOSEPOLY; it must not
                # count towards bounding boxes or clipping
                if start is None:
                    continue
                pts = start
            segs.append((code, pts))
        return segs

    def draw_path(self, gc, path, transform, rgbFace=None):
        stroke, fill = self._stroke(gc), self._fill(gc, rgbFace)
        if stroke is None and fill is None:
            return
        cr = gc.get_clip_rectangle()
        if fill is None:
            segs = self._segments(path, transform, clip=cr.extents if cr is not None else None)
        else:
            segs = self._segments(path, transform)
            if cr is not None and segs:
                allpts = np.vstack([p for _, p in segs])
                x0, y0, x1, y1 = cr.extents
                tol = 0.5
                if (allpts[:, 0].min() < x0 - tol or allpts[:, 0].max() > x1 + tol
                        or allpts[:, 1].min() < y0 - tol or allpts[:, 1].max() > y1 + tol):
                    segs = _clip_polygons(path, transform, cr.extents)
        if segs:
            self._add(dict(type="path", segs=segs, stroke=stroke, fill=fill))

    def draw_markers(self, gc, marker_path, marker_trans, path, trans, rgbFace=None):
        stroke, fill = self._stroke(gc), self._fill(gc, rgbFace)
        if not len(path.vertices) or (stroke is None and fill is None):
            return
        verts = path.transformed(trans).vertices
        verts = verts[np.all(np.isfinite(verts), axis=1)]
        base = self._segments(marker_path, marker_trans)
        if not len(verts) or not base:
            return
        pts = np.vstack([p for _, p in base])
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        if fill is not None and [c for c, _ in base] == [Path.MOVETO, Path.LINETO]:
            fill = None  # tick marks and error-bar caps are plain lines
            if stroke is None:
                return
        cr = gc.get_clip_rectangle()
        segs = []
        for v in verts:
            if cr is not None:
                # Test the marker's own extent, not its centre: matplotlib also draws single-shape
                # collections (fill_between bands) as one "marker" placed at (0, 0).
                x0, y0, x1, y1 = cr.extents
                a, b, tol = lo + v, hi + v, 1.0
                if a[0] > x1 + tol or b[0] < x0 - tol or a[1] > y1 + tol or b[1] < y0 - tol:
                    continue
                if a[0] < x0 - tol or b[0] > x1 + tol or a[1] < y0 - tol or b[1] > y1 + tol:
                    if max(hi - lo) > 12 and fill is not None:
                        segs.extend(_clip_polygons(marker_path, marker_trans + Affine2D().translate(*v), cr.extents))
                        continue
                    c = (a + b) / 2
                    if not (x0 - tol <= c[0] <= x1 + tol and y0 - tol <= c[1] <= y1 + tol):
                        continue
            segs.extend((c, p + v) for c, p in base)
        if segs:
            self._add(dict(type="path", segs=segs, stroke=stroke, fill=fill, markers=len(verts) > 1 or max(hi - lo) <= 12))

    # -- text ----------------------------------------------------------------
    def draw_text(self, gc, x, y, s, prop, angle, ismath=False, mtext=None):
        if not s.strip():
            return
        size = prop.get_size_in_points()
        w, h, d = self.get_text_width_height_descent(s, prop, ismath)
        ha = mtext.get_horizontalalignment() if mtext is not None else "left"
        ha = {"left": "l", "center": "ctr", "right": "r"}.get(ha, "l")
        runs = mathtext_runs(s) if ismath else [(s, 0)]
        rgba = gc.get_rgb()
        self._add(dict(type="text", x=x, y=y, w=w, size=size, angle=angle % 360, ha=ha, runs=runs,
                       font=_office_font(prop), bold=_is_bold(prop), italic=prop.get_style() != "normal",
                       rgb=tuple(rgba[:3]), a=gc.get_alpha() if gc.get_forced_alpha() else rgba[3],
                       raw=s))

    # -- images --------------------------------------------------------------
    def draw_image(self, gc, x, y, im, transform=None):
        h, w = im.shape[:2]
        if not w or not h:
            return
        from PIL import Image
        buf = io.BytesIO()
        Image.fromarray(np.asarray(im)[::-1]).save(buf, format="png")  # renderer rows run bottom-up
        png = buf.getvalue()
        mag = self.get_image_magnification()
        self.images.append(png)
        self._add(dict(type="image", png=png, x=x, y=y, w=w / mag, h=h / mag))

    def draw_gouraud_triangles(self, gc, triangles_array, colors_array, transform):
        return  # not representable; rasterize the artist instead

    # -- build ---------------------------------------------------------------
    def tree(self):
        return _simplify(self.root)


def _is_bold(prop):
    w = prop.get_weight()
    return (w if isinstance(w, (int, float)) else {"bold": 700, "heavy": 800, "black": 900, "semibold": 600,
                                                    "demibold": 600, "extra bold": 800}.get(w, 400)) >= 600


def _office_font(prop):
    """Name a font PowerPoint is likely to have; matplotlib may have used a fallback."""
    fam = prop.get_family()[0] if prop.get_family() else "sans-serif"
    try:
        name = prop.get_name()
    except Exception:
        name = ""
    if name in OFFICE_SANS or name in OFFICE_SERIF:
        return name
    if fam in ("serif",):
        cands = rcParams["font.serif"]
        default = "Times New Roman"
    elif fam in ("monospace",):
        return "Courier New"
    elif fam in ("sans-serif", "sans"):
        cands = rcParams["font.sans-serif"]
        default = "Arial"
    else:
        return fam
    for c in cands:
        if c in OFFICE_SANS or c in OFFICE_SERIF:
            return "Arial" if c == "Helvetica" else ("Times New Roman" if c == "Times" else c)
    if "Libertine" in name or any("Libertin" in c for c in cands):
        return "Linux Libertine O"
    return default


def _clip_polygons(path, transform, rect):
    """Clip a filled path to a rectangle (Sutherland-Hodgman per polygon)."""
    x0, y0, x1, y1 = rect
    out = []
    for poly in path.to_polygons(transform, closed_only=False):
        pts = [tuple(p) for p in poly]
        for edge in range(4):
            if not pts:
                break
            res = []
            for i in range(len(pts)):
                cur, prev = pts[i], pts[i - 1]

                def inside(p):
                    return (p[0] >= x0, p[1] >= y0, p[0] <= x1, p[1] <= y1)[edge]

                def cross(p, q):
                    if edge in (0, 2):
                        xe = x0 if edge == 0 else x1
                        t = (xe - p[0]) / ((q[0] - p[0]) or 1e-12)
                        return (xe, p[1] + t * (q[1] - p[1]))
                    ye = y0 if edge == 1 else y1
                    t = (ye - p[1]) / ((q[1] - p[1]) or 1e-12)
                    return (p[0] + t * (q[0] - p[0]), ye)
                if inside(cur):
                    if not inside(prev):
                        res.append(cross(prev, cur))
                    res.append(cur)
                elif inside(prev):
                    res.append(cross(prev, cur))
            pts = res
        if len(pts) >= 3:
            arr = np.array(pts)
            out.append((Path.MOVETO, arr[:1]))
            for p in arr[1:]:
                out.append((Path.LINETO, p[None]))
            out.append((Path.CLOSEPOLY, arr[:1]))
    return out


NICE = {"figure": "Figure", "axes": "Axes", "line2d": "Line", "legend": "Legend", "text": "Text",
        "matplotlib.axis": "Axis", "patch": "Patch", "rectangle": "Rectangle", "PathCollection": "Points",
        "PolyCollection": "Band", "FillBetweenPolyCollection": "Band", "LineCollection": "Lines",
        "QuadMesh": "Mesh", "image": "Image", "AxesImage": "Image", "BarContainer": "Bars", "tick": "Tick"}


def _simplify(node):
    kids, ticklabels = [], []
    for c in node.children:
        if isinstance(c, _Node):
            s = _simplify(c)
            if s is None:
                continue
            if c.kind in ("tick", "xtick", "ytick"):
                # ticks are merged at the axis level: marks/grid by style, labels in one group
                for k in (s.children if isinstance(s, _Node) else [s]):
                    (ticklabels if isinstance(k, dict) and k["type"] == "text" else kids).append(k)
            else:
                kids.append(s)
        else:
            kids.append(c)
    if node.kind == "matplotlib.axis":
        kids = _merge_same_style(kids)
        if ticklabels:
            g = _Node("ticklabels", "tick labels")
            g.children = ticklabels
            kids.insert(len([k for k in kids if isinstance(k, dict) and k["type"] == "path"]), g)
    kids = _group_by_prefix(kids)
    node.children = kids
    if not kids:
        return None
    if len(kids) == 1 and node.kind != "root":
        only = kids[0]
        if isinstance(only, dict):
            only.setdefault("name", node.name if node.name != node.kind else NICE.get(node.kind, node.kind))
        elif only.name == only.kind and node.name != node.kind:
            only.name = node.name
        return only
    return node


def _name(it):
    return it.get("name", "") if isinstance(it, dict) else it.name


def _group_by_prefix(items):
    """Consecutive shapes named 'key::part' (diagram nodes) become one group named 'key'."""
    out, cur, key = [], [], None

    def flush():
        if not cur:
            return
        if len(cur) == 1:
            it = cur[0]
            if isinstance(it, dict):
                it["name"] = key
            else:
                it.name = key
            out.append(it)
        else:
            g = _Node("group", key)
            g.children = list(cur)
            for c in cur:
                part = _name(c).split("::", 1)[1]
                if isinstance(c, dict):
                    c["name"] = part
                else:
                    c.name = part
            out.append(g)
    for it in items:
        nm = _name(it) or ""
        k = nm.split("::", 1)[0] if "::" in nm else None
        if k is not None and k == key:
            cur.append(it)
            continue
        flush()
        cur, key = ([it], k) if k is not None else ([], None)
        if k is None:
            out.append(it)
    flush()
    return out


def _merge_same_style(items):
    """Merge tick marks / grid lines that share a style into one compound shape."""
    out, groups = [], {}
    for it in items:
        if isinstance(it, dict) and it["type"] == "path" and it.get("fill") is None:
            key = repr(it["stroke"])
            if key in groups:
                groups[key]["segs"].extend(it["segs"])
                continue
            it = dict(it)
            it["segs"] = list(it["segs"])
            it["name"] = "tick marks" if it.get("markers") else "grid lines"
            it["merged"] = True
            groups[key] = it
        out.append(it)
    return out


class _Writer:
    """Serialise the shape tree into DrawingML for one slide."""

    def __init__(self, height_pt, slide):
        self.H = height_pt
        self.slide = slide
        self.next_id = 2
        self.pics = []

    def emu(self, v):
        return int(round(v * EMU))

    def nid(self):
        self.next_id += 1
        return self.next_id

    def bbox(self, it):
        if isinstance(it, _Node):
            bs = [self.bbox(c) for c in it.children]
            bs = [b for b in bs if b]
            if not bs:
                return None
            return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
        if it["type"] == "path":
            pts = np.vstack([p for _, p in it["segs"] + (it["lid"]["segs"] if it.get("lid") else [])])
            pad = it["stroke"]["w"] / 2 if it.get("stroke") else 0
            return (pts[:, 0].min() - pad, self.H - pts[:, 1].max() - pad,
                    pts[:, 0].max() + pad, self.H - pts[:, 1].min() + pad)
        if it["type"] == "image":
            return (it["x"], self.H - it["y"] - it["h"], it["x"] + it["w"], self.H - it["y"])
        if it["type"] == "text":
            cx, cy, bw, bh = self.text_box(it)
            r = np.radians(it["angle"])
            hw = abs(bw / 2 * np.cos(r)) + abs(bh / 2 * np.sin(r))
            hh = abs(bw / 2 * np.sin(r)) + abs(bh / 2 * np.cos(r))
            return (cx - hw, cy - hh, cx + hw, cy + hh)

    def text_box(self, it):
        """Centre (top-left origin) and size of the text box, in points."""
        w, size, th = it["w"], it["size"], np.radians(it["angle"])
        slack = max(0.25 * w, 0.6 * size)
        bw = w + slack
        u0 = {"l": 0.0, "ctr": -slack / 2, "r": -slack}[it["ha"]]
        uc, vc = u0 + bw / 2, 0.32 * size
        cx = it["x"] + uc * np.cos(th) - vc * np.sin(th)
        cy = it["y"] + uc * np.sin(th) + vc * np.cos(th)
        return cx, self.H - cy, bw, 1.25 * size

    # -- xml pieces ----------------------------------------------------------
    def nv(self, name, tag="p:nvSpPr", inner="<p:cNvSpPr/>"):
        return f'<{tag}><p:cNvPr id="{self.nid()}" name="{escape(str(name))[:120]}"/>{inner}<p:nvPr/></{tag}>'

    def ln_xml(self, s):
        if s is None:
            return "<a:ln><a:noFill/></a:ln>"
        cap = {"butt": "flat", "round": "rnd", "projecting": "sq"}.get(str(s["cap"]), "flat")
        join = {"round": "<a:round/>", "bevel": "<a:bevel/>"}.get(str(s["join"]), '<a:miter lim="800000"/>')
        dash = '<a:prstDash val="solid"/>'
        if s["dash"]:
            lw = max(s["w"], 1e-6)
            seq = list(s["dash"]) + ([] if len(s["dash"]) % 2 == 0 else list(s["dash"]))
            ds = "".join(f'<a:ds d="{int(round(seq[i] / lw * 100000))}" sp="{int(round(seq[i + 1] / lw * 100000))}"/>'
                         for i in range(0, len(seq), 2))
            dash = f"<a:custDash>{ds}</a:custDash>"
        return (f'<a:ln w="{self.emu(s["w"])}" cap="{cap}"><a:solidFill>{_color_xml(s["rgb"], s["a"])}'
                f"</a:solidFill>{dash}{join}</a:ln>")

    def fill_xml(self, f):
        if f is None:
            return "<a:noFill/>"
        if f.get("hatch"):
            prst = _hatch_preset(f["hatch"])
            return (f'<a:pattFill prst="{prst}"><a:fgClr>{_color_xml(f["hatch_rgb"])}</a:fgClr>'
                    f'<a:bgClr>{_color_xml(f["rgb"], f["a"])}</a:bgClr></a:pattFill>')
        return f'<a:solidFill>{_color_xml(f["rgb"], f["a"])}</a:solidFill>'

    def path_xml(self, it):
        x0, y0, x1, y1 = self.bbox(it)
        pad = it["stroke"]["w"] / 2 if it.get("stroke") else 0
        px0, py0 = x0 + pad, y0 + pad
        pw, ph = max(x1 - x0 - 2 * pad, 0.01), max(y1 - y0 - 2 * pad, 0.01)
        E = self.emu

        def pt(p):
            return f'<a:pt x="{E(p[0] - px0)}" y="{E(self.H - p[1] - py0)}"/>'
        def cmds(segs):
            body = []
            for code, pts in segs:
                if code == Path.MOVETO:
                    body.append(f"<a:moveTo>{pt(pts[-1])}</a:moveTo>")
                elif code == Path.LINETO:
                    body.append(f"<a:lnTo>{pt(pts[-1])}</a:lnTo>")
                elif code == Path.CURVE3:
                    body.append(f"<a:quadBezTo>{pt(pts[0])}{pt(pts[1])}</a:quadBezTo>")
                elif code == Path.CURVE4:
                    body.append(f"<a:cubicBezTo>{pt(pts[0])}{pt(pts[1])}{pt(pts[2])}</a:cubicBezTo>")
                elif code == Path.CLOSEPOLY:
                    body.append("<a:close/>")
            return "".join(body)
        # overlapping markers get one <a:path> each: inside a single path, overlaps become holes
        chunks = _subpaths(it["segs"]) if it.get("markers") and it.get("fill") else [it["segs"]]
        fillattr = "" if it.get("fill") else ' fill="none"'
        strokeattr = "" if it.get("stroke") else ' stroke="0"'
        preset = _as_preset(it, pw, ph)
        if preset:
            kind, adj, flip = preset
            name = it.get("name") or kind
            xfrm = (f'<a:xfrm{flip}><a:off x="{E(px0)}" y="{E(py0)}"/><a:ext cx="{E(pw) if pw > 0.011 else 0}" '
                    f'cy="{E(ph) if ph > 0.011 else 0}"/></a:xfrm>')
            geom = f'<a:prstGeom prst="{kind}"><a:avLst>{adj}</a:avLst></a:prstGeom>'
            if kind == "line":
                return (f'<p:cxnSp>{self.nv(name, "p:nvCxnSpPr", "<p:cNvCxnSpPr/>")}<p:spPr>{xfrm}{geom}'
                        f"{self.ln_xml(it.get('stroke'))}</p:spPr></p:cxnSp>")
            return (f'<p:sp>{self.nv(name)}<p:spPr>{xfrm}{geom}{self.fill_xml(it.get("fill"))}'
                    f"{self.ln_xml(it.get('stroke'))}</p:spPr>{it.get('txbody', '')}</p:sp>")
        paths = "".join(f'<a:path w="{max(E(pw), 1)}" h="{max(E(ph), 1)}"{fillattr}{strokeattr}>{cmds(c)}</a:path>'
                        for c in chunks)
        gd = sites = ""
        if it.get("outline"):
            from .pptx_diagram import connection_sites_xml
            gd, sites = connection_sites_xml(it["outline"])
        if it.get("lid"):
            paths += (f'<a:path w="{max(E(pw), 1)}" h="{max(E(ph), 1)}" fill="darkenLess"{strokeattr}>'
                      f'{cmds(it["lid"]["segs"])}</a:path>')
        name = it.get("name") or ("markers" if it.get("markers") else ("line" if not it.get("fill") else "shape"))
        return (f'<p:sp>{self.nv(name)}<p:spPr><a:xfrm><a:off x="{E(px0)}" y="{E(py0)}"/>'
                f'<a:ext cx="{max(E(pw), 1)}" cy="{max(E(ph), 1)}"/></a:xfrm><a:custGeom><a:avLst/><a:gdLst>{gd}</a:gdLst>'
                f'<a:ahLst/><a:cxnLst>{sites}</a:cxnLst><a:rect l="0" t="0" r="r" b="b"/><a:pathLst>'
                f"{paths}</a:pathLst></a:custGeom>{self.fill_xml(it.get('fill'))}{self.ln_xml(it.get('stroke'))}"
                f"</p:spPr>{it.get('txbody', '')}</p:sp>")

    def node_xml(self, it):
        """A diagram node: one shape that holds its own text and has connection sites."""
        sh = it["shape"]
        if sh is None:  # text-only node: an invisible box, so arrows have something to hold on to
            x0, y0, x1, y1 = it["box"]
            q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            sh = dict(type="path", stroke=None, fill=None,
                      segs=[(Path.MOVETO if k == 0 else Path.LINETO, np.array([v], float)) for k, v in enumerate(q)])
        body = ""
        if it["texts"]:
            x0, y0, x1, y1 = self.bbox(dict(sh, stroke=None, lid=it.get("lid")))
            boxes = [self.text_box(t) for t in it["texts"]]
            top, bottom = min(b[1] - b[3] / 2 for b in boxes), max(b[1] + b[3] / 2 for b in boxes)
            t0 = it["texts"][0]
            left = t0["ha"] == "l" and it["name"].startswith("group ")
            if left:  # container title: anchored to the corner
                ins = f'lIns="{self.emu(max(0, t0["x"] - x0))}" tIns="{self.emu(max(0, top - y0))}" rIns="0" bIns="0" anchor="t"'
            else:  # centred, shifted by an inset when the label is off-centre (below a cylinder's lid)
                shift = (top + bottom) / 2 - (y0 + y1) / 2
                shift = 0 if abs(shift) < 0.4 else shift
                ins = (f'lIns="0" tIns="{self.emu(max(0, 2 * shift))}" rIns="0" bIns="{self.emu(max(0, -2 * shift))}" '
                       'anchor="ctr"')
            algn = "l" if left else "ctr"
            paras = "".join(f'<a:p><a:pPr algn="{algn}"/>{self.runs_xml(t)}</a:p>' for t in it["texts"])
            body = (f'<p:txBody><a:bodyPr wrap="none" {ins} rtlCol="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
                    f"{paras}</p:txBody>")
        return self.path_xml(dict(sh, name=it["name"], txbody=body, outline=it["outline"], lid=it.get("lid")))

    def connector_xml(self, it):
        from .pptx_diagram import connector_geometry
        a = it["arrow"]
        g = connector_geometry([(x, self.H - y) for x, y in a["pts"]])
        E = self.emu
        attr = (f' rot="{g["rot"] * 60000}"' if g["rot"] else "") + (' flipH="1"' if g["flipH"] else "") \
            + (' flipV="1"' if g["flipV"] else "")
        adj = f'<a:gd name="adj1" fmla="val {g["adj"]}"/>' if g["adj"] is not None else ""
        end = '<a:{0} type="triangle" w="sm" len="sm"/>'
        ln = self.ln_xml(it["stroke"]).replace("</a:ln>", (end.format("headEnd") if a["both"] else "")
                                               + end.format("tailEnd") + "</a:ln>")
        glue = "".join(f'<a:{tag} id="0" idx="0" data-node="{escape(a[k], {chr(34): "&quot;"})}" data-side="{a["sides"][i]}"/>'
                       for i, (tag, k) in enumerate((("stCxn", "src"), ("endCxn", "dst"))))
        nv = self.nv(it["name"], "p:nvCxnSpPr", f"<p:cNvCxnSpPr>{glue}</p:cNvCxnSpPr>")
        return (f'<p:cxnSp>{nv}<p:spPr><a:xfrm{attr}><a:off x="{E(g["off"][0])}" y="{E(g["off"][1])}"/>'
                f'<a:ext cx="{E(g["ext"][0])}" cy="{E(g["ext"][1])}"/></a:xfrm><a:prstGeom prst="{g["prst"]}">'
                f"<a:avLst>{adj}</a:avLst></a:prstGeom>{ln}</p:spPr></p:cxnSp>")

    def runs_xml(self, it):
        runs = []
        for t, bl in it["runs"]:
            if not t:
                continue
            b = ' b="1"' if it["bold"] else ""
            i = ' i="1"' if it["italic"] else ""
            base = f' baseline="{bl}"' if bl else ""
            runs.append(f'<a:r><a:rPr lang="en-US" sz="{max(100, int(round(it["size"] * 100)))}"{b}{i}{base} dirty="0">'
                        f'<a:solidFill>{_color_xml(it["rgb"], it["a"] if it["a"] is not None else 1)}</a:solidFill>'
                        f'<a:latin typeface="{escape(it["font"])}"/><a:cs typeface="{escape(it["font"])}"/></a:rPr>'
                        f"<a:t>{escape(t)}</a:t></a:r>")
        return "".join(runs)

    def text_xml(self, it):
        cx, cy, bw, bh = self.text_box(it)
        E = self.emu
        rot = int(round((-it["angle"]) % 360 * 60000)) % 21600000
        rot_attr = f' rot="{rot}"' if rot else ""
        plain = "".join(t for t, _ in it["runs"])[:40]
        name = it.get("name") or ("Text: " + plain)
        if name in ("Text", "text"):
            name = "Text: " + plain
        nv = self.nv(name, inner='<p:cNvSpPr txBox="1"/>')
        return (f'<p:sp>{nv}<p:spPr><a:xfrm{rot_attr}>'
                f'<a:off x="{E(cx - bw / 2)}" y="{E(cy - bh / 2)}"/><a:ext cx="{E(bw)}" cy="{E(bh)}"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                f'<p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr" rtlCol="0">'
                f'<a:noAutofit/></a:bodyPr><a:lstStyle/><a:p><a:pPr algn="{it["ha"]}"><a:lnSpc><a:spcPct val="100000"/>'
                f'</a:lnSpc></a:pPr>{self.runs_xml(it)}</a:p></p:txBody></p:sp>')

    def split_repeated(self, it, limit=200):
        """Markers, ticks and grid lines: a group of native shapes, when they are simple and not too many."""
        if not (it.get("markers") or it.get("merged")):
            return None
        subs = _subpaths(it["segs"])
        if not 1 < len(subs) <= limit:
            return None
        node = _Node("group", it.get("name") or "markers")
        for k, segs in enumerate(subs):
            part = dict(it, segs=segs, markers=False, merged=False, name=f"{_singular(node.name)} {k + 1}")
            b = self.bbox(dict(part, stroke=None))
            if _as_preset(part, b[2] - b[0], b[3] - b[1]) is None:
                return None
            node.children.append(part)
        return node

    def group_xml(self, node, inner):
        b = self.bbox(node)
        E = self.emu
        x, y, w, h = E(b[0]), E(b[1]), max(E(b[2] - b[0]), 1), max(E(b[3] - b[1]), 1)
        name = node.name if node.name != node.kind else NICE.get(node.kind, node.kind)
        return (f'<p:grpSp>{self.nv(name, "p:nvGrpSpPr", "<p:cNvGrpSpPr/>")}<p:grpSpPr><a:xfrm>'
                f'<a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/><a:chOff x="{x}" y="{y}"/>'
                f'<a:chExt cx="{w}" cy="{h}"/></a:xfrm></p:grpSpPr>{inner}</p:grpSp>')

    def xml(self, it):
        if isinstance(it, _Node):
            return self.group_xml(it, "".join(self.xml(c) for c in it.children))
        t = it["type"]
        if it.get("kind") == "node":
            return self.node_xml(it)
        if it.get("kind") == "connector":
            return self.connector_xml(it)
        if t == "path":
            parts = self.split_repeated(it)
            return self.group_xml(parts, "".join(self.path_xml(c) for c in parts.children)) if parts else self.path_xml(it)
        if t == "text":
            return self.text_xml(it)
        if t == "image":
            idx = len(self.pics)
            self.pics.append(it)
            return f'<p:pic data-figstudio-pic="{idx}"/>'
        return ""


def _subpaths(segs):
    out = []
    for c, p in segs:
        if c == Path.MOVETO or not out:
            out.append([])
        out[-1].append((c, p))
    return out


def _singular(name):
    return {"markers": "marker", "tick marks": "tick", "grid lines": "grid line", "Points": "point"}.get(name, name)


def _as_preset(it, w, h):
    """Recognise paths that are really a line, rectangle, ellipse or rounded rectangle.

    Native preset shapes are easier to edit (corner handles, resizing) and more portable
    than freeforms. Returns (preset name, adjust XML, flip attributes) or None.
    """
    segs = it["segs"]
    if it.get("markers") or sum(c == Path.MOVETO for c, _ in segs) != 1 or segs[0][0] != Path.MOVETO:
        return None
    codes = [c for c, _ in segs]
    ends = np.array([p[-1] for c, p in segs if c != Path.CLOSEPOLY])
    tol = 0.02
    if codes == [Path.MOVETO, Path.LINETO] and it.get("fill") is None:
        (x0, y0), (x1, y1) = ends
        flip = (' flipH="1"' if x1 < x0 - 1e-9 else "") + (' flipV="1"' if y1 > y0 + 1e-9 else "")
        return "line", "", flip
    if min(w, h) < 0.05:
        return None
    x0, x1, y0, y1 = ends[:, 0].min(), ends[:, 0].max(), ends[:, 1].min(), ends[:, 1].max()
    closed = codes[-1] == Path.CLOSEPOLY or np.allclose(ends[0], ends[-1], atol=tol)
    if not closed:
        return None
    if all(c in (Path.MOVETO, Path.LINETO, Path.CLOSEPOLY) for c in codes):
        pts = [ends[0]]
        for q in ends[1:]:
            if not np.allclose(q, pts[-1], atol=tol):
                pts.append(q)
        if len(pts) > 1 and np.allclose(pts[0], pts[-1], atol=tol):
            pts.pop()
        if len(pts) == 4 and all(min(abs(p[0] - x0), abs(p[0] - x1)) < tol and min(abs(p[1] - y0), abs(p[1] - y1)) < tol
                                 for p in pts) and all(
                (abs(pts[k][0] - pts[k - 1][0]) < tol) != (abs(pts[k][1] - pts[k - 1][1]) < tol) for k in range(4)):
            return "rect", "", ""
        mid = [((x0 + x1) / 2, y0), (x1, (y0 + y1) / 2), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2)]
        if len(pts) == 4 and all(min(np.abs(np.subtract(p, m)).max() for p in pts) < tol for m in mid):
            return "diamond", "", ""
        return None
    curves = [(k, c) for k, c in enumerate(codes) if c in (Path.CURVE3, Path.CURVE4)]
    lines = [k for k, c in enumerate(codes) if c == Path.LINETO
             and not np.allclose(segs[k][1][-1], segs[k - 1][1][-1], atol=tol)]
    if len(curves) >= 4 and not lines and all(c == Path.CURVE4 for _, c in curves):
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        if min(rx, ry) > 0 and np.all(np.abs(((ends[:, 0] - cx) / rx) ** 2 + ((ends[:, 1] - cy) / ry) ** 2 - 1) < 0.02):
            return "ellipse", "", ""
    if len(curves) == 4 and len(lines) in (3, 4) and all(c == Path.CURVE3 for _, c in curves):
        radii = []
        for k, _ in curves:
            start, ctrl, end = segs[k - 1][1][-1], segs[k][1][0], segs[k][1][1]
            corner = min(abs(ctrl[0] - x0), abs(ctrl[0] - x1)) < tol and min(abs(ctrl[1] - y0), abs(ctrl[1] - y1)) < tol
            if not corner:
                return None
            radii += [float(np.abs(ctrl - start).max()), float(np.abs(ctrl - end).max())]
        if max(radii) - min(radii) < 0.05 * max(radii) + tol:
            adj = int(round(min(0.5, np.mean(radii) / min(w, h)) * 100000))
            return "roundRect", f'<a:gd name="adj" fmla="val {adj}"/>', ""
    return None


def _hatch_preset(h):
    h = h.strip()[:1]
    return {"/": "wdUpDiag", "\\": "wdDnDiag", "|": "ltVert", "-": "ltHorz", "+": "smGrid", "x": "smCheck",
            "o": "smConfetti", "O": "lgConfetti", ".": "pct20", "*": "dotGrid"}.get(h, "pct20")


def _prepare_names(fig):
    """Give artists readable gids for the duration of the export; return a restore function."""
    saved = []

    def setgid(a, g):
        saved.append((a, a.get_gid()))
        a.set_gid(g)
    letters = "abcdefghijklmnopqrstuvwxyz"
    setgid(fig.patch, "figure background")
    axes = [ax for ax in fig.get_axes() if ax.get_visible()]
    for i, ax in enumerate(axes):
        label = getattr(ax, "_figstudio_label", None) or (letters[i] if len(axes) > 1 else "")
        if ax.get_gid() is None:
            setgid(ax, f"Panel {label}".strip() if len(axes) > 1 else "Plot")
        setgid(ax.patch, "background")
        for nm, sp in ax.spines.items():
            if sp.get_gid() is None:
                setgid(sp, f"spine {nm}")
        for nm, axis in (("x-axis", ax.xaxis), ("y-axis", ax.yaxis)):
            if axis.get_gid() is None:
                setgid(axis, nm)
            if axis.label.get_gid() is None:
                setgid(axis.label, f"{nm[0]} label")
        if ax.title.get_text() and ax.title.get_gid() is None:
            setgid(ax.title, "title")
        leg = ax.get_legend()
        if leg is not None and leg.get_gid() is None:
            setgid(leg, "Legend")
        for art in ax.get_children():
            lab = art.get_label() if hasattr(art, "get_label") else None
            if art.get_gid() is None and lab and not str(lab).startswith("_"):
                kind = NICE.get(type(art).__name__, type(art).__name__.replace("Line2D", "Line"))
                setgid(art, f"{kind}: {lab}")
        for c in getattr(ax, "containers", []):
            lab = c.get_label()
            if lab and not str(lab).startswith("_"):
                for k, p in enumerate(c.patches if hasattr(c, "patches") else []):
                    if p.get_gid() is None:
                        setgid(p, f"Bar: {lab} [{k}]")
    for t in fig.findobj(lambda a: type(a).__name__ == "Text"):
        if t.get_gid() is None and t.get_text().strip():
            setgid(t, "Text: " + "".join(r for r, _ in mathtext_runs(t.get_text()))[:40])

    def restore():
        for a, g in reversed(saved):
            a.set_gid(g)
    return restore


def _auto_rasterize(fig, limit):
    """Rasterize very large collections (dense scatter, big meshes) to keep the slide editable."""
    changed = []
    for c in fig.findobj(lambda a: hasattr(a, "get_paths") and hasattr(a, "get_offsets")):
        try:
            n = max(len(c.get_offsets()), len(c.get_paths()))
        except Exception:
            continue
        if n > limit and not c.get_rasterized():
            changed.append(c)
            c.set_rasterized(True)
    return lambda: [c.set_rasterized(False) for c in changed]


def render_tree(fig, image_dpi=300, raster_limit=4000):
    """Draw `fig` with the PPTX renderer and return (renderer, tree)."""
    w_in, h_in = fig.get_size_inches()
    orig_dpi = fig.dpi
    restore_names = _prepare_names(fig)
    restore_raster = _auto_rasterize(fig, raster_limit)
    try:
        fig.set_dpi(72)
        fig.canvas.draw()  # resolve layout with stable text metrics
        vec = RendererPPTX(w_in * 72, h_in * 72, image_dpi)
        mixed = MixedModeRenderer(fig, w_in, h_in, image_dpi, vec)
        fig.draw(mixed)
        mixed.finalize() if hasattr(mixed, "finalize") else None
    finally:
        fig.set_dpi(orig_dpi)
        restore_raster()
        restore_names()
    return vec, vec.tree()


def add_figure_slide(prs, fig, name="Figure", image_dpi=300, raster_limit=4000):
    """Append one slide holding `fig` as editable shapes. Returns the slide."""
    from pptx.oxml import parse_xml
    vec, tree = render_tree(fig, image_dpi, raster_limit)
    layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[-1]
    slide = prs.slides.add_slide(layout)
    for ph in list(slide.placeholders):
        ph._element.getparent().remove(ph._element)
    writer = _Writer(vec.height, slide)
    if tree is None:
        return slide
    diagram = getattr(fig, "_figstudio_diagram", None)
    if diagram is not None and isinstance(tree, _Node):
        from .pptx_diagram import restructure
        tree = restructure(tree, diagram(vec.width, vec.height), _Node)
        body = "".join(writer.xml(c) for c in tree.children)
    elif isinstance(tree, _Node):
        tree.name = name
        body = writer.xml(tree)
    else:
        body = writer.xml(tree)
    frag = parse_xml(f"<root {NS}>{body}</root>")
    sptree = slide.shapes._spTree
    for el in list(frag):
        sptree.append(el)
    # replace picture placeholders with real pictures
    for ph in sptree.xpath(".//p:pic[@data-figstudio-pic]"):
        it = writer.pics[int(ph.get("data-figstudio-pic"))]
        H = vec.height
        pic = slide.shapes.add_picture(io.BytesIO(it["png"]), int(it["x"] * EMU), int((H - it["y"] - it["h"]) * EMU),
                                       int(it["w"] * EMU), int(it["h"] * EMU))
        pic.name = it.get("name") or "Image"
        el = pic._element
        el.getparent().remove(el)
        ph.getparent().replace(ph, el)
    # unique shape ids
    for k, c in enumerate(sptree.iter("{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr")):
        c.set("id", str(k + 2))
    _glue_connectors(sptree)
    return slide


def _glue_connectors(sptree):
    """Point every connector end at the shape id and connection site of its node."""
    from .pptx_diagram import site_index
    pre = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
           "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}
    byname = {}
    for el in sptree.iter("{%s}sp" % pre["p"], "{%s}grpSp" % pre["p"]):
        byname.setdefault(el.find(".//p:cNvPr", pre).get("name"), el)
    for end in list(sptree.iter("{%s}stCxn" % pre["a"], "{%s}endCxn" % pre["a"])):
        node, side = end.attrib.pop("data-node", None), end.attrib.pop("data-side", None)
        if node is None:
            continue
        el = byname.get(node)
        if el is not None and el.tag.endswith("grpSp"):  # tensors and image nodes stay grouped
            parts = el.findall("p:sp", pre)
            el = next((q for q in parts if q.find(".//p:cNvPr", pre).get("name") == "layer0"), parts[0] if parts else None)
        if el is None:
            end.getparent().remove(end)
            continue
        geom = el.find("p:spPr/a:prstGeom", pre)
        end.set("id", el.find(".//p:cNvPr", pre).get("id"))
        end.set("idx", str(site_index(geom.get("prst") if geom is not None else "cust", side)))


def figures_to_pptx(figs, path, names=None, image_dpi=300, raster_limit=4000):
    """Write figures to `path`, one slide each; the slide size is the largest figure size."""
    from pptx import Presentation
    from pptx.util import Emu
    figs = list(figs)
    prs = Presentation()
    W = max(f.get_size_inches()[0] for f in figs)
    H = max(f.get_size_inches()[1] for f in figs)
    # PowerPoint accepts slides of 1 to 56 inches; smaller figures sit in the top-left corner
    prs.slide_width, prs.slide_height = (Emu(max(914400, int(v * 914400))) for v in (W, H))
    for i, f in enumerate(figs):
        add_figure_slide(prs, f, (names[i] if names else f"Figure {i + 1}"), image_dpi, raster_limit)
    prs.save(path)
    return path


def sha(data):
    return hashlib.sha256(data).hexdigest()
