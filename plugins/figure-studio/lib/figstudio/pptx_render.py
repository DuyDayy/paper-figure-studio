"""Redraw a PowerPoint slide with matplotlib, so an edited slide becomes PDF/SVG/PNG again
without PowerPoint or LibreOffice installed.

The renderer follows the conventions figstudio uses when it writes slides (text box centre
0.32 em above the baseline, 1.2 em lines), so an unedited figstudio slide redraws almost
exactly like the original figure. Hand-added preset shapes, connectors with arrowheads,
theme colours, pictures and tables are drawn approximately.
"""
import io
import logging
import math

import numpy as np

from . import pptx_model as pm

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
EMU_PT = 12700.0
SERIFS = {"Times New Roman", "Times", "Georgia", "Cambria", "Garamond", "Linux Libertine O", "Libertinus Serif",
          "Palatino Linotype", "Book Antiqua"}
HATCH = {"wdUpDiag": "///", "dkUpDiag": "///", "ltUpDiag": "//", "wdDnDiag": "\\\\\\", "dkDnDiag": "\\\\\\",
         "ltDnDiag": "\\\\", "ltVert": "||", "vert": "||", "ltHorz": "--", "horz": "--", "smGrid": "++",
         "lgGrid": "+", "smCheck": "xx", "smConfetti": "oo", "lgConfetti": "OO", "pct20": "..", "dotGrid": "**",
         "cross": "++", "diagCross": "xx"}
_font_cache = {}


def _font(name, size, bold=False, italic=False):
    from matplotlib import font_manager as fm
    fam = _font_cache.get(name)
    if fam is None:
        try:
            fm.findfont(fm.FontProperties(family=name), fallback_to_default=False)
            fam = name
        except Exception:
            fam = "serif" if name in SERIFS else "sans-serif"
        _font_cache[name] = fam
    return fm.FontProperties(family=fam, size=size, weight="bold" if bold else "normal",
                             style="italic" if italic else "normal")


class _Measure:
    def __init__(self):
        from matplotlib.backends.backend_agg import RendererAgg
        self.r = RendererAgg(10, 10, 720)  # high dpi: no per-glyph rounding

    def width(self, text, prop):
        if not text:
            return 0.0
        w, _, _ = self.r.get_text_width_height_descent(text, prop, False)
        return w / 10 * EMU_PT


def _dash(line):
    d = line.get("dash")
    if not d:  # matplotlib multiplies dash lengths by the line width itself
        return "solid"
    if d[0] == "cust":
        seq = []
        for on, off in d[1]:
            seq += [on / 100000, off / 100000]
        return (0, seq)
    seq = pm.DASHES.get(d[1], (4, 3))
    return (0, list(seq))


def _bez_path(cmds, M):
    from matplotlib.path import Path
    verts, codes = [], []
    for op, pts in cmds:
        tp = M.apply(pts) if pts else None
        if op == "moveTo":
            verts.append(tp[0]); codes.append(Path.MOVETO)
        elif op == "lnTo":
            verts.append(tp[0]); codes.append(Path.LINETO)
        elif op == "cubicBezTo":
            verts.extend(tp); codes.extend([Path.CURVE4] * 3)
        elif op == "quadBezTo":
            verts.extend(tp); codes.extend([Path.CURVE3] * 2)
        elif op == "close" and verts:
            verts.append(verts[-1]); codes.append(Path.CLOSEPOLY)
    if not verts:
        return None
    return Path(np.array(verts), codes)


def _roundrect_cmds(r, w, h):
    m = min(w, h)
    rx, ry = r * m / max(w, 1), r * m / max(h, 1)
    k = 0.5523
    return [("moveTo", [(rx, 0)]), ("lnTo", [(1 - rx, 0)]),
            ("cubicBezTo", [(1 - rx + k * rx, 0), (1, ry - k * ry), (1, ry)]), ("lnTo", [(1, 1 - ry)]),
            ("cubicBezTo", [(1, 1 - ry + k * ry), (1 - rx + k * rx, 1), (1 - rx, 1)]), ("lnTo", [(rx, 1)]),
            ("cubicBezTo", [(rx - k * rx, 1), (0, 1 - ry + k * ry), (0, 1 - ry)]), ("lnTo", [(0, ry)]),
            ("cubicBezTo", [(0, ry - k * ry), (rx - k * rx, 0), (rx, 0)]), ("close", [])]


def _arrowhead(ax, tip, back, line, z):
    from matplotlib.patches import Polygon
    v = np.asarray(tip) - np.asarray(back)
    n = np.hypot(*v)
    if n == 0:
        return
    v /= n
    L = (3.5 * line["w"] if line.get("small_head") else max(3.0 * line["w"], 3.0)) * EMU_PT
    W = L if line.get("small_head") else L * 0.6
    perp = np.array([-v[1], v[0]])
    base = np.asarray(tip) - v * L
    ax.add_patch(Polygon([tip, base + perp * W / 2, base - perp * W / 2], closed=True, lw=0,
                         facecolor=line["rgb"], alpha=line["a"], zorder=z))


def _draw_shape(ax, prim, z):
    from matplotlib.patches import PathPatch
    M = pm.Affine(np.array(prim["box"]))
    fill, line = prim["fill"], prim["line"]
    for p in prim["paths"]:
        cmds = p["cmds"]
        if isinstance(cmds, tuple) and cmds and cmds[0] == "roundrect":
            cmds = _roundrect_cmds(cmds[1], prim["w"], prim["h"])
        path = _bez_path(cmds, M)
        if path is None:
            continue
        f = fill if (fill and p["fill"]) else None
        if f is not None and p.get("shade"):
            k = pm.SHADES[p["shade"]]
            f = dict(f, rgb=tuple(v * (1 + k) if k < 0 else v + (1 - v) * k for v in f["rgb"]))
        s = line if (line and p["stroke"]) else None
        kw = dict(zorder=z, capstyle={"rnd": "round", "sq": "projecting"}.get(s["cap"], "butt") if s else "butt")
        if f is not None and f.get("patt"):
            kw["hatch"] = HATCH.get(f["patt"], "..")
            kw["edgecolor"] = (*f["fg"], 1)
        patch = PathPatch(path, facecolor=(*f["rgb"], f["a"]) if f else "none",
                          edgecolor=kw.pop("edgecolor", None) or ((*s["rgb"], s["a"]) if s else "none"),
                          lw=s["w"] if s else 0, linestyle=_dash(s) if s else "solid", **kw)
        ax.add_patch(patch)
        if f is not None and f.get("patt") and s:  # hatch colour used edge; redraw outline
            ax.add_patch(PathPatch(path, facecolor="none", edgecolor=(*s["rgb"], s["a"]), lw=s["w"], zorder=z))
        if s and (s.get("head") or s.get("tail")) and len(path.vertices) >= 2:
            v = path.vertices
            if s.get("tail"):
                _arrowhead(ax, v[-1], v[-2], s, z + 0.01)
            if s.get("head"):
                _arrowhead(ax, v[0], v[1], s, z + 0.01)


def _layout_lines(txt, width_emu, meas):
    """Split paragraphs into lines of runs, wrapping when the box wraps."""
    lines = []
    for para in txt["paras"]:
        cur, cur_w = [], 0.0
        tokens = []
        for r in para["runs"]:
            if r["t"] == "\n":
                tokens.append(("\n", r))
                continue
            parts = r["t"].split(" ") if txt["wrap"] != "none" else [r["t"]]
            for k, part in enumerate(parts):
                tokens.append(((" " if k and txt["wrap"] != "none" else "") + part, r))
        for t, r in tokens:
            if t == "\n":
                lines.append((para["algn"], cur)); cur, cur_w = [], 0.0
                continue
            sz = r.get("sz", 18) * (0.7 if r.get("bl") else 1)
            prop = _font(r.get("font", "Arial"), sz, r.get("b"), r.get("i"))
            w = meas.width(t, prop)
            if txt["wrap"] != "none" and cur and cur_w + w > width_emu and t.strip():
                lines.append((para["algn"], cur))
                t = t.lstrip()
                w = meas.width(t, prop)
                cur, cur_w = [], 0.0
            cur.append((t, r, prop, w))
            cur_w += w
        lines.append((para["algn"], cur))
    return lines


def _draw_text_block(ax, txt, center, width, height, angle, z, meas):
    l, t, r, b = txt["ins"]
    inner_w = max(width - l - r, 1)
    lines = _layout_lines(txt, inner_w, meas)
    sizes = [max([rr.get("sz", 18) for _, rr, _, _ in ln] or [18]) for _, ln in lines]
    lhs = [1.2 * s * EMU_PT for s in sizes]
    total = sum(lhs)
    anchor = txt["anchor"]
    if anchor == "ctr":
        top = -total / 2 + (t - b) / 2
    elif anchor == "b":
        top = height / 2 - b - total
    else:
        top = -height / 2 + t
    th = math.radians(angle)
    c, s = math.cos(th), math.sin(th)
    y = top
    for (algn, ln), lh, sz in zip(lines, lhs, sizes):
        base = y + 0.92 * sz * EMU_PT
        lw = sum(w for *_, w in ln)
        if algn == "r":
            x = width / 2 - r - lw
        elif algn == "ctr":
            x = (l - r) / 2 - lw / 2
        else:
            x = -width / 2 + l
        for text, run, prop, w in ln:
            dy = -run.get("bl", 0) / 100000 * run.get("sz", 18) * EMU_PT
            px = center[0] + x * c - (base + dy) * s
            py = center[1] + x * s + (base + dy) * c
            if text:
                ax.text(px, py, text, fontproperties=prop, color=(*run["rgb"], run.get("a", 1)),
                        rotation=-angle, rotation_mode="anchor", ha="left", va="baseline", zorder=z)
            x += w
        y += lh


def _draw_text(ax, prim, z, meas):
    M = np.array(prim["box"])
    center = (M @ np.array([0.5, 0.5, 1]))[:2]
    width = float(np.hypot(M[0, 0], M[1, 0]))
    height = float(np.hypot(M[0, 1], M[1, 1]))
    angle = math.degrees(math.atan2(M[1, 0], M[0, 0]))
    _draw_text_block(ax, prim, center, width, height, angle, z, meas)


def _draw_image(ax, prim, z):
    from PIL import Image
    M = pm.Affine(np.array(prim["box"]))
    corners = M.apply([(0, 0), (1, 1)])
    img = np.asarray(Image.open(io.BytesIO(prim["blob"])).convert("RGBA"))
    (x0, y0), (x1, y1) = corners
    ax.imshow(img, extent=(min(x0, x1), max(x0, x1), max(y0, y1), min(y0, y1)), origin="upper",
              interpolation="antialiased", aspect="auto", zorder=z)


def _draw_table(ax, prim, z, meas):
    from matplotlib.patches import Rectangle
    M = np.array(prim["box"])
    ox, oy = M[0, 2], M[1, 2]
    xs = np.concatenate([[0], np.cumsum(prim["cols"])])
    y = 0.0
    for row in prim["rows"]:
        ci = 0
        for cell in row["cells"]:
            if cell["hmerge"]:
                ci += 1
                continue
            x0, x1 = xs[ci], xs[min(ci + cell["span"], len(xs) - 1)]
            y0, y1 = y, y + row["h"]
            if cell["fill"]:
                ax.add_patch(Rectangle((ox + x0, oy + y0), x1 - x0, y1 - y0, lw=0,
                                       facecolor=(*cell["fill"]["rgb"], cell["fill"]["a"]), zorder=z))
            for side, bd in cell["borders"].items():
                seg = {"lnT": ((x0, y0), (x1, y0)), "lnB": ((x0, y1), (x1, y1)),
                       "lnL": ((x0, y0), (x0, y1)), "lnR": ((x1, y0), (x1, y1))}[side]
                ax.plot([ox + seg[0][0], ox + seg[1][0]], [oy + seg[0][1], oy + seg[1][1]], color=bd["rgb"],
                        lw=bd["w"], solid_capstyle="butt", zorder=z + 0.02)
            if cell["text"]:
                txt = dict(cell["text"])
                txt["ins"] = (cell["mar"][0], 45720, cell["mar"][1], 45720)
                txt["anchor"] = cell["anchor"]
                _draw_text_block(ax, txt, (ox + (x0 + x1) / 2, oy + (y0 + y1) / 2), x1 - x0, y1 - y0, 0, z + 0.01, meas)
            ci += cell["span"]
        y += row["h"]


def _figure(slide, size_emu, background=None, tag=False):
    """The slide as a matplotlib figure. tag: name the artists of the k-th primitive "fs<k>-<n>"."""
    import matplotlib.pyplot as plt
    W, H = size_emu
    meas = _Measure()
    fig = plt.figure(figsize=(W / 914400, H / 914400))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_axis_off()
    if background is not None:
        fig.patch.set_facecolor(background)
    prims = list(pm.walk(slide))
    for k, prim in enumerate(prims):
        z = 1 + k * 0.001
        first = len(ax._children)
        if prim["kind"] == "shape":
            _draw_shape(ax, prim, z)
        elif prim["kind"] == "text":
            _draw_text(ax, prim, z, meas)
        elif prim["kind"] == "image":
            _draw_image(ax, prim, z)
        elif prim["kind"] == "table":
            _draw_table(ax, prim, z, meas)
        if tag:
            for n, artist in enumerate(ax._children[first:]):
                artist.set_gid(f"fs{k}-{n}")
    return fig, prims


RC = {"pdf.fonttype": 42, "svg.fonttype": "none", "figure.constrained_layout.use": False,
      "savefig.bbox": "standard", "savefig.pad_inches": 0}


def render_slide(slide, size_emu, out_paths, dpi=600, background=None):
    """Draw one slide (python-pptx Slide) into the given output files (.pdf/.svg/.png)."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt
    with matplotlib.rc_context(RC):
        fig, _ = _figure(slide, size_emu, background)
        for p in out_paths:
            fig.savefig(p, dpi=dpi, transparent=background is None and str(p).endswith(".png") and False)
        plt.close(fig)
    return out_paths


def render_tagged_svg(slide, size_emu, dpi=200):
    """(svg text, primitives); the drawing of primitive k has the ids fs<k>-0, fs<k>-1, ..."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt
    with matplotlib.rc_context({**RC, "image.composite_image": False}):
        fig, prims = _figure(slide, size_emu, tag=True)
        buf = io.StringIO()
        fig.savefig(buf, format="svg", dpi=dpi)
        plt.close(fig)
    return buf.getvalue(), prims


def render_pptx(pptx_path, out_base, formats=("pdf", "png", "svg"), slide_index=0, size_in=None, dpi=600):
    from pptx import Presentation
    prs = Presentation(pptx_path)
    slide = prs.slides[slide_index]
    if size_in is not None:
        size = (int(size_in[0] * 914400), int(size_in[1] * 914400))
    else:
        size = (prs.slide_width, prs.slide_height)
    outs = [f"{out_base}.{f}" for f in formats]
    return render_slide(slide, size, outs, dpi=dpi)
