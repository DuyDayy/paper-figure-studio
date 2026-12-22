# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "matplotlib", "python-pptx", "pillow", "lxml"]
# ///
"""Aggregate corpus/figures.jsonl into corpus/findings.md and learned palettes.

    uv run corpus/analyze.py

Outputs
  corpus/findings.md                                   statistics per field family
  plugins/figure-studio/lib/figstudio/palettes_learned.json   colour-vision-checked palettes
Only derived statistics are written; no images or captions.
"""
import collections
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "plugins", "figure-studio", "lib"))
from figstudio import colors as C  # noqa: E402  (pure numpy module)

FAMILY = {
    "cs.ai": "ML/AI", "cs.cv": "ML/AI", "eess.signal": "ML/AI",
    "cs.software": "CS systems & SE", "cs.networks": "CS systems & SE", "cs.infosys-security": "CS systems & SE",
    "cs.hardware": "CS systems & SE", "cs.graphics": "CS systems & SE", "cs.hci": "CS systems & SE",
    "robotics-control": "CS systems & SE",
    "physics": "Physical & math sciences", "mathematics": "Physical & math sciences",
    "statistics": "Physical & math sciences", "chemistry": "Physical & math sciences",
    "materials": "Physical & math sciences", "earth": "Physical & math sciences",
    "medicine": "Medicine & health", "psychology": "Medicine & health", "immunology": "Medicine & health",
    "neuroscience": "Life sciences", "biochem-genetics": "Life sciences", "agri-bio": "Life sciences",
    "environment": "Life sciences", "economics": "Economics & social",
}
PAL_KEY = {"ML/AI": "ml", "CS systems & SE": "cs-systems", "Physical & math sciences": "physical",
           "Medicine & health": "medicine", "Life sciences": "life-science", "Economics & social": "social",
           "All": "corpus"}


def load(name):
    p = os.path.join(HERE, name)
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def pct(x):
    return f"{100 * x:.0f}%"


def med(v):
    return float(np.median(v)) if len(v) else float("nan")


def chromatic(hexc):
    r, g, b = C.to_rgb(hexc)
    mx, mn = max(r, g, b), min(r, g, b)
    sat = 0 if mx == 0 else (mx - mn) / mx
    return sat > 0.25 and 0.12 < mx and not (mn > 0.92)


def learn_palette(figs, k=7, max_colors=7):
    """Frequency-weighted Lab k-means over dominant chromatic colours, then a greedy pick that
    keeps every pair distinguishable for normal and deutan/protan vision."""
    pts, wts = [], []
    for f in figs:
        if f.get("pixel_kind") == "photo-like":
            continue
        for d in f.get("dominant", []):
            if chromatic(d["hex"]):
                pts.append(C.lab(d["hex"]))
                wts.append(d["share"])
    if len(pts) < k * 3:
        return None
    X, W = np.array(pts), np.array(wts)
    rng = np.random.default_rng(0)
    cent = X[rng.choice(len(X), k, replace=False, p=W / W.sum())]
    for _ in range(60):
        lab = np.argmin(((X[:, None, :] - cent[None]) ** 2).sum(-1), axis=1)
        new = np.array([np.average(X[lab == j], axis=0, weights=W[lab == j]) if np.any(lab == j) else cent[j]
                        for j in range(k)])
        if np.allclose(new, cent):
            break
        cent = new
    mass = np.array([W[lab == j].sum() for j in range(k)])
    cands = [(_lab_to_hex(c), m / mass.sum()) for c, m in sorted(zip(cent, mass), key=lambda t: -t[1])]
    # push each centre towards a print-friendly saturation/lightness (corpus colours are often washed out
    # by antialiasing and pastel fills): keep hue, clamp L* to 35-70
    cands = [(_normalise(h), m) for h, m in cands]
    chosen = [cands[0]]
    for h, m in cands[1:]:
        trial = [c for c, _ in chosen] + [h]
        ok = all(C.min_pairwise(trial, kind)[0] >= (10 if kind is None else 8) for kind in (None, "deutan", "protan"))
        if ok:
            chosen.append((h, m))
        if len(chosen) >= max_colors:
            break
    return chosen, cands


def _lab_to_hex(lab):
    L, a, b = lab
    fy = (L + 16) / 116
    fx, fz = fy + a / 500, fy - b / 200
    inv = lambda t: t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)
    X, Y, Z = inv(fx) * 0.95047, inv(fy), inv(fz) * 1.08883
    M = np.array([[3.2404542, -1.5371385, -0.4985314], [-0.9692660, 1.8760108, 0.0415560],
                  [0.0556434, -0.2040259, 1.0572252]])
    rgb = M @ np.array([X, Y, Z])
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * np.clip(rgb, 0, None) ** (1 / 2.4) - 0.055)
    return C.to_hex(np.clip(rgb, 0, 1))


def _normalise(hexc):
    L, a, b = C.lab(hexc)
    L2 = min(max(L, 35), 70)
    chroma = math.hypot(a, b)
    s = max(1.0, 40 / chroma) if chroma > 1 else 1.0
    return _lab_to_hex((L2, a * s, b * s))


def main():
    figs, papers = load("figures.jsonl"), load("papers.jsonl")
    if not figs:
        sys.exit("no corpus/figures.jsonl yet: run corpus/collect.py")
    for f in figs:
        f["family"] = FAMILY.get(f["stratum"], "Other")
    for p in papers:
        p["family"] = FAMILY.get(p["stratum"], "Other")
    fams = ["ML/AI", "CS systems & SE", "Physical & math sciences", "Life sciences", "Medicine & health",
            "Economics & social"]
    groups = {fm: [f for f in figs if f["family"] == fm] for fm in fams}
    groups = {k: v for k, v in groups.items() if v}
    groups["All"] = figs
    out = []
    w = out.append
    w("# Corpus findings\n")
    years = [p.get("year") for p in papers if p.get("year")]
    w(f"Generated by `corpus/analyze.py` from {len(papers)} papers and {len(figs)} figures "
      f"({min(years)}–{max(years)}), the most cited open-access papers per field in OpenAlex "
      "(arXiv HTML for computing, physics, maths, statistics and economics; PubMed Central open access for "
      "life sciences and medicine). Only statistics are stored: figure images were analysed in a local cache "
      "and are not redistributed; captions are reduced to a word count and a hash. See `corpus/README.md` for "
      "the method and its limits.\n")
    w("## Papers per field family\n")
    w("| Field family | Papers | Figures | Figures/paper (median) |")
    w("|---|---|---|---|")
    for fm in list(groups):
        ps = [p for p in papers if fm == "All" or p["family"] == fm]
        per = [p.get("n_figures_analysed", 0) for p in ps]
        w(f"| {fm} | {len(ps)} | {len(groups[fm])} | {med(per):.0f} |")
    w("")

    w("## Figure types (from caption keywords)\n")
    w("Share of figures whose caption mentions each type; a figure can have several types, and "
      "about a third match none (generic captions).\n")
    types = collections.Counter(t for f in figs for t in f["types"])
    top = [t for t, _ in types.most_common(16)]
    w("| Type | " + " | ".join(groups) + " |")
    w("|---|" + "---|" * len(groups))
    for t in top:
        w(f"| {t} | " + " | ".join(pct(sum(t in f["types"] for f in g) / len(g)) for g in groups.values()) + " |")
    w(f"| (no keyword) | " + " | ".join(pct(sum(not f["types"] for f in g) / len(g)) for g in groups.values()) + " |")
    w("")

    w("## Layout\n")
    w("| Field family | Multi-panel (caption) | Median aspect (w/h) | Wide (aspect ≥ 2) | Teaser-like Fig. 1 | Median caption words |")
    w("|---|---|---|---|---|---|")
    for fm, g in groups.items():
        multi = sum((f["panels_caption"] or 1) > 1 or (f["n_subimages"] or 1) > 1 for f in g) / len(g)
        asp = [f["aspect"] for f in g if f.get("aspect")]
        firsts = [f for f in g if f["fig_index"] == 1]
        teaser = sum(f["teaser_like"] for f in firsts) / max(1, len(firsts))
        w(f"| {fm} | {pct(multi)} | {med(asp):.2f} | {pct(sum(a >= 2 for a in asp) / max(1, len(asp)))} | "
          f"{pct(teaser)} | {med([f['caption_words'] for f in g]):.0f} |")
    w("")

    w("## Colour use\n")
    w("Measured on the figure images: share of near-white pixels (background), number of distinct hue "
      "families among coloured pixels, and mean saturation of coloured pixels.\n")
    w("| Field family | White background (median) | Hue families (median) | ≤ 3 hue families | Mean saturation (median) | Mostly grayscale |")
    w("|---|---|---|---|---|---|")
    for fm, g in groups.items():
        g2 = [f for f in g if f.get("white_share") is not None]
        if not g2:
            continue
        hf = [f["hue_families"] for f in g2]
        w(f"| {fm} | {pct(med([f['white_share'] for f in g2]))} | {med(hf):.0f} | "
          f"{pct(sum(h <= 3 for h in hf) / len(hf))} | {med([f['mean_saturation'] for f in g2]):.2f} | "
          f"{pct(sum(f['colored_share'] < 0.03 for f in g2) / len(g2))} |")
    w("")

    learned = {}
    w("## Learned palettes\n")
    w("Dominant chromatic colours of each family's figures, clustered in CIELAB and weighted by area, then "
      "normalised to print-friendly lightness and filtered so every pair stays ≥ 10 ΔE2000 apart for normal "
      "vision and ≥ 8 under deuteranopia/protanopia simulation. They describe what the field's figures look "
      "like; use them as `palettes.get('learned:<key>')` when a figure should feel at home in that field.\n")
    w("| Key | Colours (most frequent first) | min ΔE normal | deutan | protan | tritan |")
    w("|---|---|---|---|---|---|")
    for fm, g in groups.items():
        res = learn_palette(g)
        if not res:
            continue
        chosen, _ = res
        cols = [c for c, _ in chosen]
        if len(cols) < 3:
            continue
        key = PAL_KEY[fm]
        sc = [C.min_pairwise(cols, k)[0] for k in (None, "deutan", "protan", "tritan")]
        learned[key] = {"colors": cols, "family": fm, "n_figures": len(g),
                        "min_de": dict(zip(["normal", "deutan", "protan", "tritan"], [round(v, 1) for v in sc]))}
        w(f"| `learned:{key}` | " + " ".join(f"`{c}`" for c in cols) + " | " + " | ".join(f"{v:.1f}" for v in sc) + " |")
    w("")

    vision = load("vision.jsonl")
    vision = [v for v in vision if "error" not in v]
    if vision:
        for v in vision:
            v["family"] = FAMILY.get(v["stratum"], "Other")
        vg = {fm: [v for v in vision if v["family"] == fm] for fm in fams}
        vg = {k: g for k, g in vg.items() if g}
        vg["All"] = vision
        w(f"## Visual review ({len(vision)} figures)\n")
        w("Style labels recorded image by image by model reviewers on a stratified sample (see README). "
          "Shares are of reviewed figures in each family.\n")
        w("| Family | n | Data charts | Diagrams | Images/examples | Panel labels | No legend | Direct labels | Sans font | Box axes* | Mean quality |")
        w("|---|---|---|---|---|---|---|---|---|---|---|")
        DIAG = {"pipeline-diagram", "architecture-diagram", "flowchart", "conceptual-illustration", "timeline", "network", "tree"}
        IMG = {"qualitative-examples", "image-grid", "microscopy", "photo", "screenshot", "molecular-structure"}
        for fm, g in vg.items():
            n = len(g)
            ct = lambda v: set(v.get("chart_types") or [])
            data = sum(bool(ct(v) - DIAG - IMG - {"equation-or-text", "table-as-figure", "other"}) for v in g)
            dia = sum(bool(ct(v) & DIAG) for v in g)
            img = sum(bool(ct(v) & IMG) for v in g)
            axes = [v for v in g if v.get("axes_style") not in (None, "na")]
            w(f"| {fm} | {n} | {pct(data / n)} | {pct(dia / n)} | {pct(img / n)} | "
              f"{pct(sum(v.get('panel_labels') not in (None, 'none') for v in g) / n)} | "
              f"{pct(sum(v.get('legend') == 'none' for v in g) / n)} | "
              f"{pct(sum(v.get('legend') == 'direct-labels' for v in g) / n)} | "
              f"{pct(sum(v.get('font') == 'sans' for v in g) / n)} | "
              f"{pct(sum(v.get('axes_style') == 'box' for v in axes) / max(1, len(axes)))} | "
              f"{np.mean([v.get('quality', 0) for v in g]):.1f} |")
        w("\n*share of figures with axes.\n")
        w("Most frequent chart types per family (count in sample):\n")
        for fm, g in vg.items():
            if fm == "All":
                continue
            c = collections.Counter(t for v in g for t in (v.get("chart_types") or []))
            w(f"- **{fm}**: " + ", ".join(f"{t} {k}" for t, k in c.most_common(8)))
        w("")
        w("Annotation devices and emphasis (all reviewed figures):\n")
        ca = collections.Counter(a for v in vision for a in (v.get("annotations") or []))
        ce = collections.Counter(v.get("emphasis") for v in vision)
        w("- annotations: " + ", ".join(f"{t} {k}" for t, k in ca.most_common(12)))
        w("- emphasis: " + ", ".join(f"{t} {k}" for t, k in ce.most_common()))
        cl = collections.Counter(v.get("legend") for v in vision)
        w("- legend placement: " + ", ".join(f"{t} {k}" for t, k in cl.most_common()))
        cg = collections.Counter(v.get("gridlines") for v in vision)
        w("- gridlines: " + ", ".join(f"{t} {k}" for t, k in cg.most_common()))
        cm = collections.Counter(v.get("colormap") for v in vision)
        w("- colour mapping: " + ", ".join(f"{t} {k}" for t, k in cm.most_common()))
        top = sorted(vision, key=lambda v: -v.get("quality", 0))
        w("\nPractices noted on figures rated 5/5:\n")
        for v in [v for v in top if v.get("quality") == 5][:15]:
            w(f"- ({v['family']}) {v.get('good', '')}")
        w("\nMost common flaws (figures rated ≤ 2):\n")
        for v in [v for v in vision if v.get("quality", 5) <= 2][:15]:
            w(f"- ({v['family']}) {v.get('bad', '')}")
        w("")

    w("## What this means for figstudio defaults\n")
    w("Written from the tables above; see `plugins/figure-studio/skills/figure-studio/references/corpus-findings.md` "
      "for the guidance distilled into the skill.\n")
    open(os.path.join(HERE, "findings.md"), "w").write("\n".join(out) + "\n")
    lp = os.path.join(HERE, "..", "plugins", "figure-studio", "lib", "figstudio", "palettes_learned.json")
    with open(lp, "w") as f:
        json.dump(learned, f, indent=2)
        f.write("\n")
    print(f"wrote corpus/findings.md and palettes_learned.json ({len(learned)} palettes) from {len(figs)} figures")


if __name__ == "__main__":
    main()
