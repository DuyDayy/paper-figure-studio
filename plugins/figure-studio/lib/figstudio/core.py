"""Figure creation and saving."""
import contextlib
import os
import shutil
import sys
import tempfile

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

    preset: the look; without one, `anchor` (or `anchor-journal` for Nature, Science, Cell and PNAS).
    venue: a key of styles.VENUES (default: the preset's venue). span: single | wide | 1.5 | fraction.
    aspect: height/width of the whole figure when height (inches) is not given.
    mosaic: a subplot_mosaic layout string/list, e.g. "AAB;CDB".
    Returns (fig, axes) like plt.subplots, or (fig, dict) for a mosaic.
    """
    preset, p = styles.pick(preset, venue)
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


def legend_row(fig, axes=None, loc="bottom", ncols=None, order=None, **kw):
    """One legend for all panels, in a row below (or above) them, instead of one per panel.

    order: names in the wanted order (default: as drawn). Returns the legend.
    """
    axes = fig.get_axes() if axes is None else list(axes.values() if isinstance(axes, dict) else np.ravel(axes))
    found = {}
    for ax in axes:
        for h, n in zip(*ax.get_legend_handles_labels()):
            found.setdefault(n, h)
        if ax.get_legend():
            ax.get_legend().remove()
    # matplotlib lists lines before bars; readers want the bars first and reference lines last
    drawn = sorted(found, key=lambda n: type(found[n]).__name__ != "BarContainer")
    names = [n for n in (order or drawn) if n in found]
    return fig.legend([found[n] for n in names], names, frameon=False, ncols=ncols or min(len(names), 7),
                      loc=f"outside {'lower' if loc == 'bottom' else 'upper'} center", **kw)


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


@contextlib.contextmanager
def _fixed_layout(fig):
    """Lay the figure out once, so that every output format has exactly the same geometry.

    matplotlib repeats the automatic layout for each file, and text measures slightly
    differently at each resolution: axes could end up 1% narrower on the slide than in the PDF.
    """
    engine = fig.get_layout_engine()
    if engine is None:
        yield
        return
    dpi = fig.dpi
    try:
        fig.set_dpi(min(600, 6000 / max(fig.get_size_inches())))
        fig.draw_without_rendering()
        fig.set_dpi(dpi)
        fig.set_layout_engine("none")
        yield
    finally:
        fig.set_dpi(dpi)
        fig.set_layout_engine(engine)


def save(fig, path, formats=("pdf", "png", "svg", "pptx"), dpi=600, run_qa=True, tikz=False, pgf=False,
         source=None, force=False, quiet=False, on_edit="merge"):
    """Save the figure in every format plus a manifest; run QA first.

    path: 'figures/fig3' or 'figures/fig3.pdf' (the extension is ignored).
    pptx: editable PowerPoint copy (one slide, the figure's exact size).
    tikz: also write a native pgfplots version (.tex) for line, bar and scatter axes.
    pgf: also write a .pgf file that LaTeX typesets with the document's own fonts.
    on_edit: what to do when the PowerPoint copy was edited by hand since the last save.
      'merge' (default): replay the edits on the new figure and draw every output from the result;
      'new': leave the edited files alone and write '<name>.new.*'.
    force=True discards the edits. The files being replaced always go to .figstudio-history/ first.
    """
    with _fixed_layout(fig):
        return _save(fig, path, formats, dpi, run_qa, tikz, pgf, source, force, quiet, on_edit)


def _save(fig, path, formats, dpi, run_qa, tikz, pgf, source, force, quiet, on_edit="merge"):
    base = _sync.base_of(path)
    os.makedirs(os.path.dirname(base) or ".", exist_ok=True)
    meta = getattr(fig, "_figstudio", {})
    findings = []
    if run_qa:
        findings = _qa.check(fig, venue=meta.get("venue"), span=meta.get("span"), preset=meta.get("preset"))
    m = _sync.load_manifest(base)
    merging, pristine, merged = False, None, None
    if m and "pptx" in formats and os.path.exists(base + ".pptx"):
        st, changes = _sync.status(base)
        if st == "edited" or m.get("edited"):
            merging = not force and on_edit == "merge" and os.path.exists(_sync.pristine_path(base))
            if merging:
                from .pptx_backend import figures_to_pptx
                tmp = tempfile.mkdtemp(prefix="figstudio-")
                pristine = os.path.join(tmp, "new.pptx")
                figures_to_pptx([fig], pristine, names=[os.path.basename(base)])
                if (st == "unchanged" and not (tikz or pgf) and all(os.path.exists(f"{base}.{e}") for e in formats)
                        and _sync.slide_state(pristine)[0] == _sync.slide_state(_sync.pristine_path(base))[0]):
                    shutil.rmtree(tmp, ignore_errors=True)
                    if not quiet:
                        print(f"figstudio: {os.path.basename(base)} draws the same figure as before; "
                              "the hand-edited files are kept as they are")
                    return {"base": base, "outputs": [f"{base}.{e}" for e in formats], "qa": findings, "merge": None}
            if merging or force:
                hist = _sync.backup(base, [f"{base}.{e}" for e in ("pptx", "pdf", "svg", "png", "tex", "pgf")])
            else:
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
        if not merging:
            figures_to_pptx([fig], base + ".pptx", names=[os.path.basename(base)])
        outs.append(base + ".pptx")
        if merging:
            from . import merge
            try:
                merged = merge.merge(_sync.pristine_path(base), base + ".pptx", pristine, os.path.join(tmp, "merged.pptx"))
            except Exception as e:  # never lose either version over a slide we cannot take apart
                shutil.rmtree(tmp, ignore_errors=True)
                for p in outs:  # put the edited figure's files back
                    old = os.path.join(hist, os.path.basename(p))
                    if os.path.exists(old):
                        shutil.copy2(old, p)
                print(f"figstudio: could not carry the manual edits over ({type(e).__name__}: {e}); "
                      f"{base}.* is unchanged, writing {base}.new.* instead.", file=sys.stderr)
                return _save(fig, base + ".new", formats, dpi, run_qa, tikz, pgf, source, True, quiet)
            shutil.copyfile(os.path.join(tmp, "merged.pptx"), base + ".pptx")
            drawn = [p for p in outs if p.endswith((".pdf", ".svg", ".png"))]
            _sync._render(base, drawn, {"size_in": list(map(float, fig.get_size_inches()))}, "auto", dpi)
    if tikz:
        from .tikz import to_pgfplots
        with open(base + ".tex", "w", encoding="utf-8") as f:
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
                 qa=[list(f) for f in findings], merged=merged, pristine=pristine)
    if pristine:
        shutil.rmtree(os.path.dirname(pristine), ignore_errors=True)
    if not quiet:
        print(_qa.summarize(findings))
        if merged:
            print(f"manual PowerPoint edits carried over: {len(merged['applied'])}"
                  + (f", NOT carried over: {len(merged['skipped'])}" if merged["skipped"] else "")
                  + f"; previous files in {hist}")
            for t in merged["applied"]:
                print("  kept    " + t)
            for t in merged["skipped"]:
                print("  SKIPPED " + t)
        print("wrote " + ", ".join(os.path.basename(o) for o in outs) + f" (+ {os.path.basename(base)}.figstudio.json)")
    return {"base": base, "outputs": outs, "qa": findings, "merge": merged}


def slides(figs, path, names=None):
    """Put several figures in one PowerPoint deck, one editable slide each."""
    from .pptx_backend import figures_to_pptx
    figs = list(figs)
    with contextlib.ExitStack() as stack:
        for f in figs:
            stack.enter_context(_fixed_layout(f))
        return figures_to_pptx(figs, path, names=names)


def _caller_file():
    try:
        main = sys.modules.get("__main__")
        f = getattr(main, "__file__", None)
        return os.path.relpath(f) if f else None
    except Exception:
        return None
