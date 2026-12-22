"""Figure creation and saving."""
import os
import sys

import matplotlib

if "matplotlib.pyplot" not in sys.modules and not os.environ.get("MPLBACKEND"):
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import qa as _qa
from . import styles
from . import sync as _sync

LETTERS = "abcdefghijklmnopqrstuvwxyz"


def figure(venue=None, span="single", aspect=0.62, height=None, nrows=1, ncols=1, preset=None, mosaic=None,
           **subplot_kw):
    """Create a figure at its final print size.

    venue: a key of styles.VENUES (default: the preset's venue). span: single | wide | 1.5 | fraction.
    aspect: height/width of the whole figure when height (inches) is not given.
    mosaic: a subplot_mosaic layout string/list, e.g. "AAB;CDB".
    Returns (fig, axes) like plt.subplots, or (fig, dict) for a mosaic.
    """
    preset = preset or styles.current_preset()
    p = styles.apply(preset)
    venue = venue or p["venue"]
    w = styles.width(venue, span)
    h = height or w * aspect
    fig = plt.figure(figsize=(w, h))
    if mosaic is not None:
        axes = fig.subplot_mosaic(mosaic, **subplot_kw)
    else:
        axes = fig.subplots(nrows, ncols, squeeze=True, **subplot_kw)
    fig._figstudio = {"preset": preset, "venue": venue, "span": span}
    return fig, axes


def panel_labels(fig, axes=None, style=None, start=0, loc="outside", size=None):
    """Label panels a, b, c (Nature style: bold lowercase) or (a), (b) (CS style).

    style: 'nature' | 'cs' | 'upper' (A, B). Default from the preset.
    """
    meta = getattr(fig, "_figstudio", {})
    pst = styles.PRESETS.get(meta.get("preset", "nature"), styles.PRESETS["nature"])
    style = style or pst.get("panel_style", "nature")
    if axes is None:
        axes = [a for a in fig.get_axes() if a.get_label() != "<colorbar>"]
    elif isinstance(axes, dict):
        axes = list(axes.values())
    axes = list(np.ravel(axes))
    size = size or (pst["base"] + 1)
    for i, ax in enumerate(axes):
        ch = LETTERS[start + i]
        txt = {"nature": ch, "cs": f"({ch})", "upper": ch.upper()}.get(style, ch)
        ax._figstudio_label = ch
        if loc == "outside":
            ax.annotate(txt, xy=(0, 1), xycoords="axes fraction", xytext=(-2.4 * size, 0.5 * size),
                        textcoords="offset points", ha="left", va="bottom", fontsize=size,
                        fontweight="bold" if style != "cs" else "normal", annotation_clip=False, gid=f"label {ch}")
        else:
            ax.text(0.02, 0.98, txt, transform=ax.transAxes, ha="left", va="top", fontsize=size,
                    fontweight="bold" if style != "cs" else "normal", gid=f"label {ch}")
    return axes


def direct_labels(ax, lines=None, fmt=None, pad_pt=3, min_gap_pt=None, side="right"):
    """Label each line at its end instead of a legend (reader's eye stays on the data)."""
    lines = lines or [ln for ln in ax.get_lines() if not str(ln.get_label()).startswith("_")]
    if not lines:
        return []
    fig = ax.figure
    fig.canvas.draw()
    fs = matplotlib.rcParams["legend.fontsize"]
    fs = fs if isinstance(fs, (int, float)) else matplotlib.rcParams["font.size"] * 0.9
    gap = (min_gap_pt or fs * 1.15) * fig.dpi / 72
    ends = []
    for ln in lines:
        xy = np.asarray(ln.get_xydata(), float)
        xy = xy[np.all(np.isfinite(xy), axis=1)]
        if not len(xy):
            continue
        pt = xy[-1] if side == "right" else xy[0]
        ends.append([ln, ax.transData.transform(pt)])
    ends.sort(key=lambda e: e[1][1])
    ys = [e[1][1] for e in ends]
    for _ in range(200):  # spread labels apart vertically
        moved = False
        for i in range(1, len(ys)):
            if ys[i] - ys[i - 1] < gap:
                d = (gap - (ys[i] - ys[i - 1])) / 2
                ys[i - 1] -= d
                ys[i] += d
                moved = True
        if not moved:
            break
    texts = []
    inv = ax.transData.inverted()
    for (ln, disp), y in zip(ends, ys):
        lab = fmt(ln.get_label()) if fmt else ln.get_label()
        x_data, y_data = inv.transform((disp[0], y))
        t = ax.annotate(lab, xy=(x_data, y_data), xytext=(pad_pt if side == "right" else -pad_pt, 0),
                        textcoords="offset points", va="center", ha="left" if side == "right" else "right",
                        color=readable(ln.get_color(), ax.get_facecolor()), fontsize=fs, annotation_clip=False,
                        gid=f"label: {lab}")
        texts.append(t)
    if ax.get_legend():
        ax.get_legend().remove()
    return texts


def readable(color, background="white", target=3.0):
    """Darken (or lighten on dark backgrounds) a colour until text in it reaches `target` contrast."""
    from matplotlib.colors import to_hex
    from . import colors as C
    c = C.to_rgb(to_hex(color))
    bg = to_hex(background)
    dark_bg = C.luminance(bg) < 0.4
    for _ in range(20):
        if C.contrast(to_hex(c), bg) >= target:
            break
        c = C.tint(c, 0.12) if dark_bg else C.shade(c, 0.08)
    return to_hex(c)


def save(fig, path, formats=("pdf", "png", "svg", "pptx"), dpi=600, run_qa=True, tikz=False, pgf=False,
         source=None, force=False, quiet=False):
    """Save the figure in every format plus a manifest; run QA first.

    path: 'figures/fig3' or 'figures/fig3.pdf' (the extension is ignored).
    pptx: editable PowerPoint copy (one slide, the figure's exact size).
    tikz: also write a native pgfplots version (.tex) for line, bar and scatter axes.
    pgf: also write a .pgf file that LaTeX typesets with the document's own fonts.
    If the PowerPoint copy was edited by hand since the last save, the new files go to
    '<name>.new.*' unless force=True, so manual work is never overwritten silently.
    """
    base = _sync.base_of(path)
    os.makedirs(os.path.dirname(base) or ".", exist_ok=True)
    meta = getattr(fig, "_figstudio", {})
    findings = []
    if run_qa:
        findings = _qa.check(fig, venue=meta.get("venue"), span=meta.get("span"), preset=meta.get("preset"))
    m = _sync.load_manifest(base)
    if m and not force and "pptx" in formats and os.path.exists(base + ".pptx"):
        st, changes = _sync.status(base)
        if st == "edited" or m.get("edited"):
            if not quiet:
                print(f"figstudio: {base}.pptx has manual edits ({len(changes)} change(s)); writing {base}.new.* "
                      "instead. Merge by hand, or save(force=True) to overwrite.", file=sys.stderr)
            base = base + ".new"
    outs = []
    md = {"pdf": {"Creator": "figstudio", "CreationDate": None, "Producer": None}, "svg": {"Date": None},
          "png": {"Software": None}}
    for fmt in formats:
        if fmt == "pptx":
            continue
        p = f"{base}.{fmt}"
        fig.savefig(p, dpi=dpi if fmt == "png" else None, metadata=md.get(fmt))
        outs.append(p)
    if "pptx" in formats:
        from .pptx_backend import figures_to_pptx
        figures_to_pptx([fig], base + ".pptx", names=[os.path.basename(base)])
        outs.append(base + ".pptx")
    if tikz:
        from .tikz import to_pgfplots
        with open(base + ".tex", "w") as f:
            f.write(to_pgfplots(fig))
        outs.append(base + ".tex")
    if pgf:
        try:
            fig.savefig(base + ".pgf", backend="pgf")
            outs.append(base + ".pgf")
        except Exception as e:  # needs a LaTeX installation
            findings.append(("INFO", "pgf", f"pgf export skipped: {e}"))
    src = source or _caller_file()
    _sync.record(base, outs, fig.get_size_inches(), source=src, preset=meta.get("preset"), venue=meta.get("venue"),
                 qa=[list(f) for f in findings])
    if not quiet:
        print(_qa.summarize(findings))
        print("wrote " + ", ".join(os.path.basename(o) for o in outs) + f" (+ {os.path.basename(base)}.figstudio.json)")
    return {"base": base, "outputs": outs, "qa": findings}


def slides(figs, path, names=None):
    """Put several figures in one PowerPoint deck, one editable slide each."""
    from .pptx_backend import figures_to_pptx
    return figures_to_pptx(figs, path, names=names)


def _caller_file():
    try:
        main = sys.modules.get("__main__")
        f = getattr(main, "__file__", None)
        return os.path.relpath(f) if f else None
    except Exception:
        return None
