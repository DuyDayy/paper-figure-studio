"""Native pgfplots export for line, scatter, band and bar axes.

The output is a standalone-ready `tikzpicture` per axes (colours defined with
\\definecolor, data inline) that LaTeX typesets with the document's own fonts. Use it when a
venue or co-author wants editable TeX figures; keep the PDF for everything else. Elements
that pgfplots cannot express simply (images, meshes, annotations with arrows) are skipped
with a comment, so check the result.
"""
import numpy as np
from matplotlib.colors import to_hex

DASH = {"--": "dashed", "-.": "dashdotted", ":": "dotted", "-": "solid", "solid": "solid", "dashed": "dashed",
        "dotted": "dotted", "dashdot": "dashdotted"}
MARK = {"o": "*", "s": "square*", "^": "triangle*", "D": "diamond*", "v": "triangle*", "x": "x", "+": "+",
        "*": "star", "P": "+", "X": "x", ".": "*"}


def _esc(s):
    return str(s).replace("%", r"\%").replace("&", r"\&").replace("#", r"\#").replace("_", r"\_")


def _label(s):
    return s if "$" in s else _esc(s)


def to_pgfplots(fig, width=None, max_points=400):
    colors = {}

    def cname(c):
        h = to_hex(c).lstrip("#").upper()
        if h not in colors:
            colors[h] = f"fs{len(colors)}"
        return colors[h]
    pics = []
    axes = [a for a in fig.get_axes() if a.get_label() != "<colorbar>"]
    w_in = fig.get_size_inches()[0]
    for ax in axes:
        bb = ax.get_position()
        opts = [f"width={width or f'{bb.width * w_in:.2f}in'}",
                f"height={bb.height * fig.get_size_inches()[1]:.2f}in", "scale only axis",
                "axis lines*=left", "tick align=outside", "clip mode=individual",
                "every axis plot/.append style={line join=round}"]
        if ax.get_xlabel():
            opts.append(f"xlabel={{{_label(ax.get_xlabel())}}}")
        if ax.get_ylabel():
            opts.append(f"ylabel={{{_label(ax.get_ylabel())}}}")
        if ax.get_title():
            opts.append(f"title={{{_label(ax.get_title())}}}")
        if ax.get_xscale() == "log":
            opts.append("xmode=log")
        if ax.get_yscale() == "log":
            opts.append("ymode=log")
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        opts += [f"xmin={x0:.6g}", f"xmax={x1:.6g}", f"ymin={y0:.6g}", f"ymax={y1:.6g}"]
        cat = [t.get_text() for t in ax.get_xticklabels()]
        ticks = ax.get_xticks()
        if cat and any(t and not _isnum(t) for t in cat):
            opts.append("xtick={" + ",".join(f"{t:g}" for t in ticks) + "}")
            opts.append("xticklabels={" + ",".join("{" + _esc(t) + "}" for t in cat) + "}")
        if ax.yaxis._major_tick_kw.get("gridOn") or any(g.get_visible() for g in ax.get_ygridlines()):
            opts.append("ymajorgrids, major grid style={draw=black!12}")
        body = []
        legend = []
        for coll in ax.collections:
            name = type(coll).__name__
            if name in ("FillBetweenPolyCollection", "PolyCollection") and coll.get_paths():
                for p in coll.get_paths()[:1]:
                    v = p.vertices
                    fc = coll.get_facecolor()[0]
                    pts = " ".join(f"({x:.6g},{y:.6g})" for x, y in v[:: max(1, len(v) // max_points)])
                    body.append(f"\\addplot[draw=none, fill={cname(fc)}, fill opacity={fc[3]:.2f}, forget plot] "
                                f"coordinates {{{pts}}} -- cycle;")
            elif name == "PathCollection" and len(coll.get_offsets()):
                off = np.asarray(coll.get_offsets())
                fc = coll.get_facecolor()[0] if len(coll.get_facecolor()) else (0, 0, 0, 1)
                pts = " ".join(f"({x:.6g},{y:.6g})" for x, y in off[:max_points * 5])
                lab = str(coll.get_label())
                body.append(f"\\addplot[only marks, mark=*, mark size=1pt, draw=none, fill={cname(fc)}, "
                            f"fill opacity={fc[3]:.2f}{'' if not lab.startswith('_') else ', forget plot'}] coordinates {{{pts}}};")
                if not lab.startswith("_"):
                    legend.append(_esc(lab))
            elif name == "LineCollection":  # error bars, vlines
                to_data = coll.get_transform() - ax.transData
                for seg, col in zip(coll.get_segments(), list(coll.get_colors()) * len(coll.get_segments())):
                    seg = to_data.transform(np.asarray(seg))
                    if len(seg) >= 2 and np.all(np.isfinite(seg)):
                        lw = coll.get_linewidths()[0] if len(coll.get_linewidths()) else 0.6
                        body.append(f"\\draw[{cname(col)}, line width={lw:.2f}pt] " + " -- ".join(
                            f"(axis cs:{x:.6g},{y:.6g})" for x, y in seg) + ";")
            else:
                body.append(f"% skipped {name}")
        for cont in getattr(ax, "containers", []):
            ps = getattr(cont, "patches", None)
            if not ps:
                continue
            fc = ps[0].get_facecolor()
            horiz = cont.orientation == "horizontal" if hasattr(cont, "orientation") else False
            for p in ps:
                x, y, w, h = p.get_x(), p.get_y(), p.get_width(), p.get_height()
                body.append(f"\\fill[{cname(p.get_facecolor())}] (axis cs:{x:.6g},{y:.6g}) rectangle "
                            f"(axis cs:{x + w:.6g},{y + h:.6g});")
            lab = str(cont.get_label())
            if lab and not lab.startswith("_"):
                body.append(f"\\addlegendimage{{area legend, fill={cname(fc)}, draw=none}}")
                legend.append(_esc(lab))
        for ln in ax.get_lines():
            if not ln.get_visible():
                continue
            if str(ln.get_label()).startswith("_") and ln.get_marker() in ("_", "|", 2, 3):
                continue  # error-bar caps
            xy = np.asarray(ln.get_xydata(), float)
            if ln.get_transform() != ax.transData:  # axhline/axvline live partly in axes coordinates
                xy = (ln.get_transform() - ax.transData).transform(xy)
            xy = xy[np.all(np.isfinite(xy), axis=1)]
            if not len(xy):
                continue
            step = max(1, len(xy) // max_points)
            pts = " ".join(f"({x:.6g},{y:.6g})" for x, y in xy[::step])
            o = [f"color={cname(ln.get_color())}", f"line width={ln.get_linewidth():.2f}pt"]
            ls = ln.get_linestyle()
            o.append(DASH.get(ls, "solid") if ls not in ("None", "", " ") else "draw=none")
            mk = ln.get_marker()
            o.append(f"mark={MARK.get(mk, '*')}, mark size={ln.get_markersize() / 2:.2f}pt" if mk not in (None, "None", "", " ")
                     else "no markers")
            lab = str(ln.get_label())
            if lab.startswith("_"):
                o.append("forget plot")
            else:
                legend.append(_esc(lab))
            body.append(f"\\addplot[{', '.join(o)}] coordinates {{{pts}}};")
        for t in ax.texts:
            if hasattr(t, "xy") and t.xycoords == "data":
                x, y = t.xy
                dx, dy = t.get_position() if t.anncoords == "offset points" else (0, 0)
                shift = f", xshift={dx:g}pt, yshift={dy:g}pt"
            elif t.get_transform() == ax.transData:
                (x, y), shift = t.get_position(), ""
            else:
                body.append(f"% skipped text {t.get_text()[:20]!r} (not in data coordinates)")
                continue
            anchor = {"left": "west", "right": "east", "center": "center"}[t.get_ha()]
            body.append(f"\\node[font=\\scriptsize, anchor={anchor}, text={cname(t.get_color())}{shift}] "
                        f"at (axis cs:{x:.6g},{y:.6g}) {{{_label(t.get_text())}}};")
        if ax.get_legend() is not None and legend:
            fig.canvas.draw()
            lb, ab = ax.get_legend().get_window_extent(), ax.bbox
            where = ""
            if lb.y0 >= ab.y1 - 2:
                where = "at={(0.5,1.02)}, anchor=south, legend columns=-1, "
            elif lb.x0 >= ab.x1 - 2:
                where = "at={(1.02,1)}, anchor=north west, "
            else:
                cx = (lb.x0 + lb.x1) / 2 > (ab.x0 + ab.x1) / 2
                cy = (lb.y0 + lb.y1) / 2 > (ab.y0 + ab.y1) / 2
                where = {(True, True): "at={(0.98,0.98)}, anchor=north east, ",
                         (False, True): "at={(0.02,0.98)}, anchor=north west, ",
                         (True, False): "at={(0.98,0.02)}, anchor=south east, ",
                         (False, False): "at={(0.02,0.02)}, anchor=south west, "}[(cx, cy)]
            opts.append("legend style={" + where + "draw=none, fill=none, font=\\scriptsize}, legend cell align=left")
            body.append("\\legend{" + ",".join("{" + s + "}" for s in legend) + "}")
        pics.append("\\begin{tikzpicture}\n\\begin{axis}[\n  " + ",\n  ".join(opts) + "\n]\n" + "\n".join(body)
                    + "\n\\end{axis}\n\\end{tikzpicture}")
    defs = "\n".join(f"\\definecolor{{{n}}}{{HTML}}{{{h}}}" for h, n in colors.items())
    head = ("% figstudio pgfplots export; needs \\usepackage{pgfplots} and \\pgfplotsset{compat=1.18}\n"
            "% \\input this file inside a figure environment.\n")
    return head + defs + "\n" + "\n\\hfill\n".join(pics) + "\n"


def _isnum(s):
    try:
        float(s.replace("−", "-"))
        return True
    except ValueError:
        return False
