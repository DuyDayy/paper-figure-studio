"""Named palettes.

Categorical palettes are for unordered groups, sequential for magnitude, diverging for
signed deviation from a meaningful midpoint, and `highlight` for one focus series against
context. Corpus-learned palettes (from ~200 recent papers) are loaded from
`palettes_learned.json` when present; see corpus/findings.md for how they were derived.
"""
import json
import os

CATEGORICAL = {
    # Okabe & Ito (2008), designed for colour-vision deficiency.
    "okabe-ito": ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"],
    # Paul Tol's qualitative schemes (personal.sron.nl/~pault).
    "tol-bright": ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"],
    "tol-muted": ["#332288", "#88CCEE", "#44AA99", "#117733", "#999933", "#DDCC77", "#CC6677", "#882255", "#AA4499"],
    "tol-vibrant": ["#0077BB", "#33BBEE", "#009988", "#EE7733", "#CC3311", "#EE3377", "#BBBBBB"],
    "tol-high-contrast": ["#004488", "#DDAA33", "#BB5566"],
    # ColorBrewer (Brewer, Harrower), qualitative.
    "brewer-set2": ["#66C2A5", "#FC8D62", "#8DA0CB", "#E78AC3", "#A6D854", "#FFD92F", "#E5C494", "#B3B3B3"],
    "brewer-dark2": ["#1B9E77", "#D95F02", "#7570B3", "#E7298A", "#66A61E", "#E6AB02", "#A6761D", "#666666"],
    "brewer-paired": ["#A6CEE3", "#1F78B4", "#B2DF8A", "#33A02C", "#FB9A99", "#E31A1C", "#FDBF6F", "#FF7F00"],
    # Tableau 10 (the matplotlib default cycle).
    "tableau10": ["#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F", "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC"],
    # Restrained journal-like set: dark blue, vermilion, teal, ochre, grey.
    "journal": ["#1F4E79", "#C0392B", "#16A085", "#D4A017", "#7F8C8D", "#6C3483"],
    # Preset defaults: the three looks above with lightness and hue nudged (hue families kept) until the
    # first six colours stay apart under deutan, protan and tritan simulation (CIEDE2000 >= 9.5).
    "journal-safe": ["#2A4760", "#CE2C22", "#34B09E", "#CF9E25", "#787C79", "#7E389C"],
    "tableau-safe": ["#4F78AE", "#F8912B", "#CD4E4D", "#66B7AE", "#85B173", "#A16F87",
                     "#EDC948", "#FF9DA7", "#9C755F", "#BAB0AC"],
    "dark2-safe": ["#CA5007", "#8C82EE", "#329D71", "#EA55A2", "#D4A30D", "#666666", "#66A61E", "#A6761D"],
    # Navy for the proposed method, softer hues for the rest. The look follows figures4papers by Chen Liu
    # (github.com/ChenLiu-1996/figures4papers, see corpus/figures4papers); the soft colours were re-picked so
    # that the first six stay apart under colour-vision simulation (CIEDE2000 >= 10).
    "anchor": ["#0F4D92", "#90D49E", "#BE827E", "#3E95A0", "#92527A", "#E6A164", "#B4B6BA"],
    # Pastel fills for diagram boxes (pair with dark text).
    "diagram-pastel": ["#DCE9F5", "#FCE5CD", "#D9EAD3", "#EAD1DC", "#FFF2CC", "#E1D5E7", "#F4CCCC", "#D0E0E3"],
}

SEQUENTIAL = ["viridis", "cividis", "magma", "Blues", "Greens", "Purples", "YlGnBu", "rocket"]
DIVERGING = ["RdBu_r", "PuOr", "BrBG", "coolwarm", "PRGn"]

HIGHLIGHT = {"focus": "#D55E00", "context": "#B0B0B0", "context-dark": "#707070", "reference": "#333333"}


def _learned():
    p = os.path.join(os.path.dirname(__file__), "palettes_learned.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def get(name="okabe-ito", n=None):
    """Return a list of hex colours. Learned palettes are named 'learned:<name>'."""
    pal = CATEGORICAL.get(name)
    if pal is None and name.startswith("learned:"):
        pal = _learned().get(name.split(":", 1)[1], {}).get("colors")
    if pal is None:
        raise KeyError(f"unknown palette {name!r}; choose from {sorted(names())}")
    if n is None:
        return list(pal)
    if n > len(pal):
        raise ValueError(f"palette {name!r} has {len(pal)} colours, {n} requested; use small multiples or a sequential map")
    return list(pal[:n])


def names():
    return list(CATEGORICAL) + [f"learned:{k}" for k in _learned()]


def highlight(n_context, focus_index=0, focus=HIGHLIGHT["focus"], context=HIGHLIGHT["context"]):
    """One focus colour among grey context series."""
    cs = [context] * (n_context + 1)
    cs[focus_index] = focus
    return cs


def roles(ours=None, variants=(), baselines=()):
    """Colours by role: {name: hex}, in drawing order (baselines, variants, ours last).

    ours: navy, the only dark colour. variants: ablations of ours, weakest first; one navy ramp that
    darkens towards the full method. baselines: a list (one soft hue each, up to six) or
    {family: [members]} (one hue per family, darker for later members).

        cols = fs.palettes.roles("Ours", ["w/o memory"], ["BM25", "DPR"])
        R.bars(ax, tasks, values, colors=cols)      # recipes accept the dict
    """
    from . import colors as C
    navy, *soft = CATEGORICAL["anchor"]
    if len(variants):  # teal and the mid-blue of a variant are easily confused, so teal goes last
        soft.append(soft.pop(soft.index("#3E95A0")))
    fams = baselines if isinstance(baselines, dict) else {b: [b] for b in baselines}
    if len(fams) > len(soft):
        raise ValueError(f"{len(fams)} baseline colours requested, {len(soft)} available; group them into "
                         "families: baselines={'family': ['a', 'b']}")
    out = {}
    for hue, members in zip(soft, fams.values()):
        n = len(members)
        for k, m in enumerate(members):
            out[m] = C.to_hex(C.tint(hue, 0.6 * (n - 1 - k) / max(1, n - 1)))
    n = len(variants)
    for k, v in enumerate(variants):
        out[v] = C.to_hex(C.tint(navy, 0.7 - (0.35 * k / (n - 1) if n > 1 else 0.2)))
    if ours is not None:
        out[ours] = navy
    return out


HUE_FAMILIES = {"blue": "Blues", "orange": "Oranges", "green": "Greens", "purple": "Purples", "red": "Reds",
                "gray": "Greys"}


def hue_families(groups, families=None, light=0.35, dark=0.85):
    """Many categories in a few super-groups: one hue family per group, lightness within it.

    groups: {"Cardiovascular": ["Stroke", "IHD"], "Cancer": ["Lung", "Breast", "Colon"]}
    Returns {category: hex}, in group order. Common in medicine and epidemiology for 10-25
    causes, where a flat palette would need more colours than readers can match.
    """
    import matplotlib
    from matplotlib.colors import to_hex
    fams = families or list(HUE_FAMILIES)
    out = {}
    for gi, (g, cats) in enumerate(groups.items()):
        cmap = matplotlib.colormaps[HUE_FAMILIES[fams[gi % len(fams)]]]
        n = len(cats)
        for k, c in enumerate(cats):
            t = dark if n == 1 else dark - (dark - light) * k / (n - 1)
            out[c] = to_hex(cmap(t))
    return out
