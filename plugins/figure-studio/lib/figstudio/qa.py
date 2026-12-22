"""Pre-flight checks on a finished figure, drawn at its final print size.

Each finding is (level, code, message) with level FAIL, WARN or INFO. FAIL means the figure
breaks a hard rule (unreadable text, text cut off); WARN means a reviewer or a reader with a
colour-vision deficiency will likely trip over it.
"""
import itertools

import numpy as np
from matplotlib.colors import to_hex, to_rgba

from . import colors as C
from .styles import VENUES

RAINBOW = {"jet", "rainbow", "hsv", "gist_rainbow", "nipy_spectral", "gist_ncar", "turbo"}


def _hidden_ticklabels(fig):
    """Tick labels matplotlib keeps but does not draw (ticks outside the view limits)."""
    hidden = set()
    for ax in fig.get_axes():
        if not ax.axison:
            for axis in (ax.xaxis, ax.yaxis):
                for tick in axis.majorTicks + axis.minorTicks:
                    hidden.update((id(tick.label1), id(tick.label2)))
            continue
        for axis in (ax.xaxis, ax.yaxis):
            try:
                drawn = set(axis._update_ticks())
            except Exception:
                continue
            for tick in axis.majorTicks + axis.minorTicks:
                if tick not in drawn:
                    hidden.update((id(tick.label1), id(tick.label2)))
    return hidden


def _visible_texts(fig):
    out = []
    hidden = _hidden_ticklabels(fig)
    for t in fig.findobj(lambda a: type(a).__name__ in ("Text", "Annotation")):
        if id(t) in hidden:
            continue
        if t.get_visible() and t.get_text().strip() and t.get_alpha() != 0:
            ax = t.axes
            if ax is not None and not ax.get_visible():
                continue
            out.append(t)
    return out


def _data_colors(fig):
    """Colours that encode categories: labelled lines, bar containers, scatter groups."""
    entries = []
    for ax in fig.get_axes():
        for ln in ax.get_lines():
            if ln.get_visible() and not str(ln.get_label()).startswith("_"):
                entries.append((to_hex(ln.get_color()), ln.get_linestyle(), ln.get_marker(), ln.get_label()))
        for cont in getattr(ax, "containers", []):
            ps = getattr(cont, "patches", None)
            if ps:
                fcs = {to_hex(p.get_facecolor()) for p in ps}
                if len(fcs) > 1 and len(fcs) == len(ps):
                    continue  # one colour per bar: categories are already named on the axis
                hat = ps[0].get_hatch()
                for fc in fcs:
                    entries.append((fc, "-", hat or "", cont.get_label()))
        for col in ax.collections:
            lab = str(col.get_label())
            if lab.startswith("_"):
                continue
            fc = col.get_facecolor()
            if len(fc):
                entries.append((to_hex(fc[0]), "-", "o", lab))
    seen, uniq = set(), []
    for e in entries:
        if e[0] not in seen and e[0] not in ("#ffffff", "#000000"):
            seen.add(e[0])
            uniq.append(e)
    return uniq


def check(fig, venue=None, span=None, preset=None, min_pt=None):
    findings = []
    add = lambda lvl, code, msg: findings.append((lvl, code, msg))
    renderer = fig.canvas.get_renderer()
    fig.canvas.draw()
    w_in, h_in = fig.get_size_inches()

    # Q1 physical size
    if venue and venue in VENUES:
        single, wide, _ = VENUES[venue]
        targets = {"single": single, "wide": wide}
        best = min(targets.items(), key=lambda kv: abs(kv[1] - w_in))
        if abs(best[1] - w_in) / best[1] > 0.03 and not (span and span not in ("single", "wide", "double")):
            add("WARN", "Q1-size", f"width {w_in:.2f} in matches neither the {venue} column ({single:.2f} in) "
                                   f"nor full width ({wide:.2f} in); LaTeX will rescale and font sizes will drift")
    # Q15 icons in illustrated diagrams
    icons, most = getattr(fig, "_figstudio", {}).get("icons", (0, 0))
    if icons > most:
        add("WARN", "Q15-icons", f"{icons} icons; more than {most} turn a method figure for this venue into decoration. "
                                 "Keep them for the main actors and use plain boxes for the rest")
    # Q2 font size
    floor = min_pt or (5.0 if (preset or "") in ("nature", "science", "cell", "anchor-journal") else 6.0)
    texts = _visible_texts(fig)
    small = [(t.get_fontsize(), t.get_text()) for t in texts if t.get_fontsize() < floor]
    if small:
        worst = min(small)
        add("FAIL" if worst[0] < 5 else "WARN", "Q2-font",
            f"{len(small)} text(s) below {floor:g} pt at print size, smallest {worst[0]:g} pt ({worst[1][:30]!r})")
    # Q3 overlaps / Q4 clipping
    fig_bb = fig.bbox
    boxes = []
    for t in texts:
        try:
            bb = t.get_window_extent(renderer)
        except Exception:
            continue
        if bb.width <= 0 or bb.height <= 0:
            continue
        if bb.x0 < fig_bb.x0 - 1 or bb.y0 < fig_bb.y0 - 1 or bb.x1 > fig_bb.x1 + 1 or bb.y1 > fig_bb.y1 + 1:
            add("FAIL", "Q4-clipped", f"text {t.get_text()[:30]!r} extends outside the figure")
        if t.get_clip_on() and t.axes is not None and t.get_clip_path() is not None:
            ab = t.axes.bbox
            if bb.x0 < ab.x0 - 1 or bb.x1 > ab.x1 + 1 or bb.y0 < ab.y0 - 1 or bb.y1 > ab.y1 + 1:
                add("FAIL", "Q4-clipped", f"text {t.get_text()[:30]!r} is cut off at the axes edge "
                                          "(set clip_on=False or move it inside)")
        boxes.append((t, bb))
    over = []
    for (t1, b1), (t2, b2) in itertools.combinations(boxes, 2):
        ix = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
        iy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
        if ix > 0 and iy > 0 and ix * iy > 0.15 * min(b1.width * b1.height, b2.width * b2.height):
            over.append(f"{t1.get_text()[:18]!r}/{t2.get_text()[:18]!r}")
    if over:
        add("WARN", "Q3-overlap", f"{len(over)} overlapping text pair(s): {', '.join(over[:4])}")
    # Q5 hairlines
    thin = [ln for ax in fig.get_axes() for ln in ax.get_lines() if ln.get_visible() and 0 < ln.get_linewidth() < 0.25]
    if thin:
        add("WARN", "Q5-hairline", f"{len(thin)} line(s) thinner than 0.25 pt may vanish in print")
    # Q6/Q7 colour
    entries = _data_colors(fig)
    cols = [e[0] for e in entries]
    if len(cols) > 8:
        add("WARN", "Q10-categories", f"{len(cols)} categorical colours; above ~8 readers cannot match them to a "
                                      "legend; use small multiples, grouping or a highlight palette")
    if len(cols) >= 2:
        redundant = len({(e[1], e[2]) for e in entries}) == len(entries)
        d, pair = C.min_pairwise(cols)
        if d < 10:
            add("WARN", "Q6-similar", f"colours {cols[pair[0]]} and {cols[pair[1]]} differ by dE2000={d:.1f} (<10)")
        for kind in ("deutan", "protan", "tritan"):
            d, pair = C.min_pairwise(cols, kind)
            if d < 8:
                lvl = "INFO" if redundant else "WARN"
                add(lvl, "Q6-cvd", f"under {kind} simulation {cols[pair[0]]} vs {cols[pair[1]]} dE2000={d:.1f}"
                                   + (" (separated by marker/line style too)" if redundant else
                                      "; add markers, line styles or direct labels"))
        d, pair = C.min_pairwise(cols, "gray")
        if d < 6 and not redundant:
            add("INFO", "Q6-gray", f"{cols[pair[0]]} and {cols[pair[1]]} look alike in grayscale print")
    # Q8 contrast of text on its background
    # background = median colour of the rendered pixels under the text box (text strokes are a minority)
    low = []
    buf = np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
    H = buf.shape[0]
    for t, bb in boxes:
        x0, x1 = int(max(0, bb.x0)), int(min(buf.shape[1], bb.x1))
        y0, y1 = int(max(0, H - bb.y1)), int(min(H, H - bb.y0))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        region = buf[y0:y1, x0:x1].reshape(-1, 3)
        back = np.median(region, axis=0) / 255
        if C.contrast(to_hex(t.get_color()), to_hex(back)) < 3.0:
            low.append(t.get_text()[:20])
    if low:
        add("WARN", "Q8-contrast", f"{len(low)} text(s) with contrast below 3:1 on their background: {low[:3]}")
    # Q9 legend over data
    for ax in fig.get_axes():
        leg = ax.get_legend()
        if leg is None or not leg.get_visible():
            continue
        lb = leg.get_window_extent(renderer)
        pts = []
        for ln in ax.get_lines():
            xy = ln.get_xydata()
            if len(xy):
                pts.append(ax.transData.transform(xy))
        for col in ax.collections:
            off = col.get_offsets()
            if len(off):
                pts.append(ax.transData.transform(off))
        if pts:
            P = np.vstack(pts)
            P = P[np.all(np.isfinite(P), axis=1)]
            if len(P):
                inside = ((P[:, 0] > lb.x0) & (P[:, 0] < lb.x1) & (P[:, 1] > lb.y0) & (P[:, 1] < lb.y1)).mean()
                if inside > 0.02:
                    add("WARN", "Q9-legend", f"legend covers {inside:.0%} of the data points in a panel; move it "
                                             "outside, use direct labels, or loc='best'")
    # Q13 transparent background: shows black in dark viewers and some review systems
    if to_rgba(fig.get_facecolor())[3] < 1 or rcParams_transparent():
        add("WARN", "Q13-transparent", "transparent figure background; transparent PNGs render black in dark "
                                       "viewers. Keep an opaque white background")
    # Q11 colormaps
    for im in fig.findobj(lambda a: hasattr(a, "get_cmap") and hasattr(a, "get_array")):
        try:
            name = im.get_cmap().name
        except Exception:
            continue
        if name in RAINBOW:
            add("WARN", "Q11-rainbow", f"colormap {name!r} is not perceptually uniform; use viridis/cividis "
                                       "(sequential) or RdBu/PuOr (diverging)")
    # Q12 chart choices
    for ax in fig.get_axes():
        if ax.name == "3d":
            add("INFO", "Q12-3d", "3-D axes distort comparisons; prefer small multiples or a heatmap")
        for bc in ax.containers:  # Q14 bars encode length, so the value axis has to include zero
            if type(bc).__name__ != "BarContainer" or not len(bc.patches):
                continue
            flat = getattr(bc, "orientation", "vertical") == "horizontal"
            lo, hi = sorted(ax.get_xlim() if flat else ax.get_ylim())
            if (ax.get_xscale() if flat else ax.get_yscale()) == "log":
                add("INFO", "Q14-baseline", "bars on a log axis have no meaningful length; dots compare better")
                break
            if lo > 1e-9 or hi < -1e-9:
                add("WARN", "Q14-baseline", f"bars on an axis from {lo:.3g} to {hi:.3g} exaggerate differences; "
                                            "start at zero or use dots with intervals")
                break
        wedges = [p for p in ax.patches if type(p).__name__ == "Wedge"]
        if len(wedges) > 5:
            add("INFO", "Q12-pie", f"pie with {len(wedges)} slices; a sorted bar chart is easier to read")
    return findings


def rcParams_transparent():
    from matplotlib import rcParams
    return bool(rcParams.get("savefig.transparent", False))


def summarize(findings):
    n = {k: sum(1 for f in findings if f[0] == k) for k in ("FAIL", "WARN", "INFO")}
    head = "QA OK" if not n["FAIL"] and not n["WARN"] else ("QA FAIL" if n["FAIL"] else "QA WARN")
    lines = [f"{head} ({n['FAIL']} fail, {n['WARN']} warn, {n['INFO']} info)"]
    lines += [f"  {lvl:4} {code}: {msg}" for lvl, code, msg in findings]
    return "\n".join(lines)
