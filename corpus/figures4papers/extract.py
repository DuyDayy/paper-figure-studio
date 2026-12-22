# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "matplotlib", "python-pptx", "pillow", "lxml"]
# ///
"""Measure the figures of https://github.com/ChenLiu-1996/figures4papers.

    git clone https://github.com/ChenLiu-1996/figures4papers /some/empty/folder
    uv run corpus/figures4papers/extract.py /some/empty/folder

The plotting scripts are parsed, never run. Joins labels.jsonl (visual review) with settings
read from the scripts and pixel measurements, writes features.jsonl and prints a summary.
Only measurements and short descriptions are stored: no code, no images, no data.
"""
import ast
import collections
import glob
import json
import os
import sys
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "plugins", "figure-studio", "lib")]
import collect  # noqa: E402
from figstudio import colors as C  # noqa: E402
from PIL import Image  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
warnings.simplefilter("ignore", SyntaxWarning)
PAGE = 7.0  # inches: about the full text width of a two-column page, the most generous case

SCRIPT = {  # figure name (start) -> script that draws it, where the names differ
    "comparison_": "plot_comparison", "fig2_": "plot_", "figX_": "plot_", "bars_": "plot_bars",
    "exp_qa": "plot_exp_qa", "exp_sub": "plot_exp_sub", "exp_task": "plot_exp_task", "overview": "plot_overview",
    "manifold_holes": "plot_hole_manifold", "results_comparison_optimization": "plot_comparison",
    "results_": "plot_", "ablation_curves": "plot_ablation", "comparison_posttraining": "plot_posttraining",
    "composition": "plot_composition", "trend": "plot_trend", "comparison_radar": "plot_comparison_radar",
}
# bars whose value axis does not start at zero, read from set_ylim/set_xlim and checked by eye
NONZERO = ("ImmunoStruct/figures/bars_", "assets/ImmunoStruct_results")
RANK_FROM_ONE = ("exp_qa_ablation", "exp_qa_comparison", "exp_sub_ablation", "exp_sub_comparison",
                 "exp_task_ablation", "exp_task_comparison")


def lit(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


def script_settings(path):
    """Font sizes, spine width, figure sizes and colours written in a plotting script."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    rc, sizes, figs, dpi, hexes = {}, [], [], [], collections.OrderedDict()
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Subscript) and ast.unparse(t.value).endswith("rcParams"):
                    rc[lit(t.slice)] = lit(n.value)
        if isinstance(n, ast.Call):
            if "rcParams.update" in ast.unparse(n.func) and n.args and isinstance(n.args[0], ast.Dict):
                rc.update({lit(k): lit(v) for k, v in zip(n.args[0].keys, n.args[0].values)})
            for k in n.keywords:
                v = lit(k.value)
                if k.arg in ("fontsize", "labelsize") and isinstance(v, (int, float)):
                    sizes.append(v)
                if k.arg == "figsize" and v:
                    figs.append(tuple(v))
                if k.arg == "dpi" and v:
                    dpi.append(v)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) == 7 and n.value[0] == "#":
            hexes[n.value.upper()] = 1
    return rc, sizes, figs, dpi, list(hexes)


def script_of(root, fig):
    folder, name = fig.split("/")[0], os.path.basename(fig)[:-4]
    names = [os.path.basename(p)[:-3] for p in glob.glob(os.path.join(root, folder, "*.py"))]
    cands = []
    if name in names:
        return name + ".py"
    if "plot_" + name in names:
        return "plot_" + name + ".py"
    for start, to in sorted(SCRIPT.items(), key=lambda kv: -len(kv[0])):
        if name.startswith(start):
            cands += [to if to in names else to + name[len(start):]]
    return next((c + ".py" for c in cands if c in names), None)


def main(root):
    out = []
    with open(os.path.join(HERE, "labels.jsonl"), encoding="utf-8") as f:
        labels = [json.loads(line) for line in f]
    for v in labels:
        path = os.path.join(root, v["figure"])
        with open(path, "rb") as f:
            m = collect.analyse_image(f.read())
        im = Image.open(path)
        v["measured"] = {k: m[k] for k in ("aspect", "white_share", "colored_share", "hue_families", "mean_saturation")}
        v["measured"]["px"] = [im.width, im.height]
        script = script_of(root, v["figure"]) if v["figure"].startswith("figure_") else None
        if script:
            rc, sizes, figs, dpi, hexes = script_settings(os.path.join(root, v["figure"].split("/")[0], script))
            d = round(im.info["dpi"][0])
            w = im.width / d
            base = rc.get("font.size") or 10
            smallest = min(sizes + [base])
            v["code"] = {"script": script, "width_in": round(w, 2), "dpi": d, "font": rc.get("font.family"),
                         "base_font_pt": base, "smallest_font_pt": smallest, "largest_font_pt": max(sizes + [base]),
                         "spine_pt": rc.get("axes.linewidth"), "usetex": bool(rc.get("text.usetex")),
                         "open_axes": rc.get("axes.spines.top") is False,
                         "smallest_pt_at_7in": round(smallest * PAGE / w, 1),
                         "base_pt_at_7in": round(base * PAGE / w, 1), "colors": hexes}
        bar = any("bar" in t for t in v["chart_types"] if t != "errorbar-dots")
        v["bar_axis"] = None if not bar else "non-zero" if any(k in v["figure"] for k in NONZERO) else \
            "log" if "speed" in v["figure"] else "rank panel starts at 1" if any(k in v["figure"] for k in RANK_FROM_ONE) else "zero"
        out.append(v)
    with open(os.path.join(HERE, "features.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(v) + "\n" for v in out)
    summary(out)


def summary(out):
    n = len(out)
    count = lambda key: collections.Counter(v[key] for v in out).most_common()
    print(n, "figures;", "from scripts", sum("code" in v for v in out))
    print("types", collections.Counter(t for v in out for t in v["chart_types"]).most_common())
    print("annotations", collections.Counter(t for v in out for t in v["annotations"]).most_common())
    for k in ("legend", "emphasis", "font", "axes_style", "gridlines", "colormap", "panel_labels", "quality", "bar_axis"):
        print(k, count(k))
    code = [v for v in out if "code" in v]
    print("no script:", [v["figure"] for v in out if "code" not in v and v["figure"].startswith("figure_")])
    for k in ("base_font_pt", "spine_pt", "dpi", "open_axes", "usetex"):
        print(k, collections.Counter(v["code"][k] for v in code).most_common())
    s = sorted(v["code"]["smallest_pt_at_7in"] for v in code if v["code"]["open_axes"])
    print("smallest text at 7 in:", s, "median", s[len(s) // 2], "below 5 pt", sum(x < 5 for x in s), "of", len(s))
    s = sorted(v["code"]["base_pt_at_7in"] for v in code if v["code"]["open_axes"])
    print("base text at 7 in:", s, "median", s[len(s) // 2])
    a = sorted(v["measured"]["aspect"] for v in out)
    print("aspect median", a[n // 2], "wider than 3:1", sum(x >= 3 for x in a))
    used = collections.Counter(h for v in {v["code"]["script"] + v["figure"].split("/")[0]: v for v in code}.values()
                               for h in v["code"]["colors"])
    print("colours by number of scripts", used.most_common(20))
    sets = {"suggested default (6)": "#0F4D92 #8BCF8B #B64342 #42949E #9A4D8E #CFCECE",
            "model families (7)": "#DDF3DE #AADCA9 #8BCF8B #F6CFCB #E9A6A1 #FFF6CC #3775BA",
            "ours + 2 rivals (3)": "#D88F8A #8BCF8B #0F4D92",
            "pastels + navy (6)": "#DADADA #C4E8BD #F3CEC7 #DFC2E0 #B5DFE2 #0F4D92",
            "own variants (3)": "#B7CAE2 #6F94BE #0F4D92"}
    for name, pal in sets.items():
        pal = pal.split()
        print(name, {k or "normal": round(C.min_pairwise(pal, k)[0], 1) for k in (None, "deutan", "protan", "tritan")},
              "contrast on white", [round(C.contrast(c, "#FFFFFF"), 2) for c in pal] if hasattr(C, "contrast") else "")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
