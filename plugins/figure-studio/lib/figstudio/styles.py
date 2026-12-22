"""Style presets and venue sizes.

A preset sets fonts, sizes, line widths, spines, grid, legend and palette; a venue sets
the physical width. Draw at the final print size so that 7 pt in the code is 7 pt on paper.

Widths marked "measured" were read from the LaTeX class (\\columnwidth, \\textwidth) with
TeX Live 2026; the others come from the publishers' author guidelines. Check the current
guidelines of your venue before submission.
"""
from contextlib import contextmanager

import matplotlib as mpl

from . import palettes

PT_PER_IN = 72.27  # TeX points
MM_PER_IN = 25.4

# name: (single, wide, source)   widths in inches
VENUES = {
    "acm-sigconf": (241.14 / PT_PER_IN, 506.295 / PT_PER_IN, "acmart sigconf, measured textwidth; column = (text-24pt)/2"),
    "acm-small": (395.8225 / PT_PER_IN, 395.8225 / PT_PER_IN, "acmart acmsmall, measured (one column)"),
    "acm-large": (452.295 / PT_PER_IN, 452.295 / PT_PER_IN, "acmart acmlarge, measured (one column)"),
    "ieee": (252.0 / PT_PER_IN, 516.0 / PT_PER_IN, "IEEEtran conference/journal, measured"),
    "lncs": (347.12 / PT_PER_IN, 347.12 / PT_PER_IN, "llncs (Springer LNCS), measured"),
    "article-2col": (229.5 / PT_PER_IN, 469.0 / PT_PER_IN, "LaTeX article twocolumn, measured"),
    "neurips": (5.5, 5.5, "NeurIPS style: textwidth 5.5 in (one column)"),
    "iclr": (5.5, 5.5, "ICLR style: textwidth 5.5 in (one column)"),
    "icml": (3.25, 6.75, "ICML style: column 3.25 in, text 6.75 in"),
    "acl": (7.7 / 2.54, 16.0 / 2.54, "ACL style: column 7.7 cm, text 16 cm"),
    "cvpr": (3.25, 6.875, "CVPR style: column 3.25 in, text 6.875 in"),
    "nature": (89 / MM_PER_IN, 183 / MM_PER_IN, "Nature: 89 mm single, 183 mm double column"),
    "science": (55 / MM_PER_IN, 183 / MM_PER_IN, "Science: 5.5 cm one column, 18.3 cm three columns"),
    "cell": (85 / MM_PER_IN, 174 / MM_PER_IN, "Cell Press: 85 mm single, 174 mm full width"),
    "pnas": (87 / MM_PER_IN, 178 / MM_PER_IN, "PNAS: 8.7 cm single, 17.8 cm double column"),
    "elsevier": (90 / MM_PER_IN, 190 / MM_PER_IN, "Elsevier: 90 mm single, 190 mm double column"),
    "plos": (5.2, 7.5, "PLOS: 5.2 in text column, 7.5 in maximum"),
    "slide-16x9": (13.333, 13.333, "PowerPoint 16:9 slide, 13.333 x 7.5 in"),
    "poster-a0": (33.1, 33.1, "A0 portrait, 841 mm wide; span=0.3 gives one of three columns"),
    "poster-a0-landscape": (46.8, 46.8, "A0 landscape, 1189 mm wide"),
}

# TrueType first: .ttc collections (macOS Helvetica/Times) break glyph loading and Type 42 embedding.
SERIF = ["Times New Roman", "Nimbus Roman", "TeX Gyre Termes", "Liberation Serif", "Times", "DejaVu Serif"]
SANS = ["Arial", "Liberation Sans", "Nimbus Sans", "Helvetica", "DejaVu Sans"]
LIBERTINE = ["Linux Libertine O", "Libertinus Serif", "Linux Libertine", *SERIF]

# Used whenever no preset is named: `anchor`, or its small-type version for journals that cap type at 7 pt.
DEFAULT = "anchor"
JOURNALS = ("nature", "science", "cell", "pnas")

# Each preset: font family + sizes (pt) + strokes + decoration + default palette.
# focus: colour of the highlighted series; the others then take the palette's soft colours, not grey.
PRESETS = {
    "anchor": dict(family=SANS, base=8, small=7, title=8.5, lw=1.6, axlw=0.9, ms=4.5, spines="left-bottom",
                   grid=False, legend_frame=False, palette="anchor", panel_style="nature", venue="neurips",
                   focus="#0F4D92", title_loc="center", title_weight="normal", node_edge="#222222"),
    "anchor-journal": dict(family=SANS, base=7, small=6, title=7, lw=1.2, axlw=0.7, ms=3.5, spines="left-bottom",
                           grid=False, legend_frame=False, palette="anchor", panel_style="nature", venue="nature",
                           focus="#0F4D92", title_loc="center", title_weight="normal", node_edge="#222222"),
    "nature": dict(family=SANS, base=7, small=6, title=7, lw=0.75, axlw=0.5, ms=3, spines="left-bottom",
                   grid=False, legend_frame=False, palette="journal-safe", panel_style="nature", venue="nature"),
    "science": dict(family=SANS, base=7, small=6, title=7, lw=0.75, axlw=0.5, ms=3, spines="left-bottom",
                    grid=False, legend_frame=False, palette="journal-safe", panel_style="nature", venue="science"),
    "cell": dict(family=SANS, base=7, small=6, title=8, lw=0.75, axlw=0.5, ms=3, spines="left-bottom",
                 grid=False, legend_frame=False, palette="tol-bright", panel_style="nature", venue="cell"),
    "ieee": dict(family=SERIF, base=8, small=7, title=8, lw=1.0, axlw=0.6, ms=3.5, spines="box",
                 grid=True, legend_frame=True, palette="tol-bright", panel_style="cs", venue="ieee"),
    "acm": dict(family=LIBERTINE, base=8, small=7, title=8, lw=1.0, axlw=0.6, ms=3.5, spines="left-bottom",
                grid=True, legend_frame=False, palette="okabe-ito", panel_style="cs", venue="acm-sigconf"),
    "neurips": dict(family=SERIF, base=8, small=7, title=9, lw=1.2, axlw=0.6, ms=4, spines="left-bottom",
                    grid=True, legend_frame=False, palette="tol-vibrant", panel_style="cs", venue="neurips"),
    "icml": dict(family=SERIF, base=8, small=7, title=8, lw=1.1, axlw=0.6, ms=3.5, spines="left-bottom",
                 grid=True, legend_frame=False, palette="tableau-safe", panel_style="cs", venue="icml"),
    "acl": dict(family=SERIF, base=8, small=7, title=8, lw=1.0, axlw=0.6, ms=3.5, spines="left-bottom",
                grid=True, legend_frame=False, palette="tol-muted", panel_style="cs", venue="acl"),
    "cvpr": dict(family=SERIF, base=8, small=7, title=8, lw=1.1, axlw=0.6, ms=3.5, spines="box",
                 grid=True, legend_frame=True, palette="tableau-safe", panel_style="cs", venue="cvpr"),
    "minimal": dict(family=SANS, base=8, small=7, title=9, lw=1.2, axlw=0.6, ms=3.5, spines="none",
                    grid=False, legend_frame=False, palette="highlight", panel_style="cs", venue="neurips"),
    "seaborn-paper": dict(family=SANS, base=8, small=7, title=9, lw=1.2, axlw=0.0, ms=4, spines="none",
                          grid="dense", legend_frame=False, palette="dark2-safe", panel_style="cs",
                          venue="neurips", face="#EAEAF2"),
    "slide": dict(family=SANS, base=18, small=16, title=22, lw=2.5, axlw=1.2, ms=8, spines="left-bottom",
                  grid=False, legend_frame=False, palette="okabe-ito", panel_style="cs", venue="slide-16x9"),
    "dark-slide": dict(family=SANS, base=18, small=16, title=22, lw=2.5, axlw=1.2, ms=8, spines="left-bottom",
                       grid=False, legend_frame=False, palette="tol-vibrant", panel_style="cs",
                       venue="slide-16x9", dark=True),
    "poster": dict(family=SANS, base=28, small=24, title=34, lw=4.0, axlw=2.0, ms=12, spines="left-bottom",
                   grid=True, legend_frame=False, palette="okabe-ito", panel_style="cs", venue="poster-a0"),
}


def default_for(venue=None):
    """The preset to use when none is named."""
    return "anchor-journal" if venue in JOURNALS else DEFAULT


def pick(preset=None, venue=None):
    """Apply `preset`, else the one applied earlier by name, else the default for the venue."""
    chosen = preset or (None if getattr(mpl, "_figstudio_auto", True) else getattr(mpl, "_figstudio_preset", None))
    p = apply(chosen or default_for(venue))
    mpl._figstudio_auto = chosen is None
    return current_preset(), p


def width(venue="nature", span="single"):
    """Figure width in inches. span: single | wide | double | 1.5 | a fraction like 0.48."""
    single, wide, _ = VENUES[venue]
    if span == "single":
        return single
    if span in ("wide", "double"):
        return wide
    if span == "1.5":
        return min(wide, single * 1.5)
    return wide * float(span)


def rc(preset=DEFAULT):
    p = PRESETS[preset]
    dark = p.get("dark", False)
    fg, bg = ("#EEEEEE", "#1E1E1E") if dark else ("#222222", "white")
    face = p.get("face", bg)
    pal = palettes.get("okabe-ito") if p["palette"] == "highlight" else palettes.get(p["palette"])
    sp = p["spines"]
    grid = bool(p["grid"])
    r = {
        "font.family": "sans-serif" if p["family"] is SANS else "serif",
        "font.sans-serif": SANS, "font.serif": [f for f in p["family"]] if p["family"] is not SANS else SERIF,
        "font.size": p["base"], "axes.titlesize": p["title"], "axes.labelsize": p["base"],
        "xtick.labelsize": p["small"], "ytick.labelsize": p["small"], "legend.fontsize": p["small"],
        "legend.title_fontsize": p["small"], "figure.titlesize": p["title"],
        "mathtext.fontset": "dejavusans" if p["family"] is SANS else "stix",
        "lines.linewidth": p["lw"], "lines.markersize": p["ms"], "patch.linewidth": p["axlw"],
        "axes.linewidth": p["axlw"], "xtick.major.width": p["axlw"], "ytick.major.width": p["axlw"],
        "xtick.minor.width": p["axlw"] * 0.7, "ytick.minor.width": p["axlw"] * 0.7,
        "xtick.major.size": 3 if p["base"] < 12 else 6, "ytick.major.size": 3 if p["base"] < 12 else 6,
        "xtick.direction": "out", "ytick.direction": "out",
        "axes.spines.top": sp == "box", "axes.spines.right": sp == "box",
        "axes.spines.left": sp != "none", "axes.spines.bottom": sp != "none",
        "axes.grid": grid, "axes.grid.axis": "y" if p["grid"] is True else "both",
        "grid.linewidth": max(0.4, p["axlw"] * 0.7), "grid.color": "#FFFFFF" if p["grid"] == "dense" else ("#444444" if dark else "#E3E3E3"),
        "axes.axisbelow": True, "axes.facecolor": face, "figure.facecolor": bg, "savefig.facecolor": bg,
        "axes.edgecolor": fg, "axes.labelcolor": fg, "text.color": fg, "xtick.color": fg, "ytick.color": fg,
        "axes.titleweight": p.get("title_weight") or ("bold" if p["title"] > p["base"] else "normal"),
        "axes.titlelocation": p.get("title_loc", "left"),
        "legend.frameon": p["legend_frame"], "legend.framealpha": 0.9, "legend.edgecolor": "#CCCCCC",
        "legend.borderaxespad": 0.3, "legend.handlelength": 1.6, "legend.columnspacing": 1.0,
        "axes.prop_cycle": mpl.cycler(color=pal),
        "figure.dpi": 150, "savefig.dpi": 600, "savefig.bbox": "standard", "savefig.pad_inches": 0.01,
        "figure.constrained_layout.use": True, "figure.constrained_layout.h_pad": 0.02,
        "figure.constrained_layout.w_pad": 0.02,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",  # editable text in PDF/SVG
        "image.cmap": "viridis", "axes.xmargin": 0.02, "axes.ymargin": 0.03,
    }
    return r


@contextmanager
def use(preset=DEFAULT):
    """`with figstudio.use("nature"): fig, ax = figstudio.figure(...)`"""
    prev = getattr(mpl, "_figstudio_preset", None), getattr(mpl, "_figstudio_auto", True)
    with mpl.rc_context(rc(preset)):
        mpl._figstudio_preset, mpl._figstudio_auto = preset, False
        try:
            yield PRESETS[preset]
        finally:
            mpl._figstudio_preset, mpl._figstudio_auto = prev


def current_preset():
    return getattr(mpl, "_figstudio_preset", None) or DEFAULT


def apply(preset=DEFAULT):
    """Apply a preset globally (for scripts); prefer `use()` in libraries."""
    mpl.rcParams.update(rc(preset))
    mpl._figstudio_preset, mpl._figstudio_auto = preset, False
    return PRESETS[preset]
