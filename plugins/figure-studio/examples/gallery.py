"""Render one example of every recipe, a method diagram and a table.

    figstudio run examples/gallery.py out/gallery

Data are synthetic and only illustrate the layouts.
"""
import os
import sys

import numpy as np

import figstudio as fs
from figstudio import recipes as R

out = sys.argv[1] if len(sys.argv) > 1 else "out/gallery"
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(7)


def done(fig, name, **kw):
    fs.save(fig, f"{out}/{name}", quiet=True, **kw)
    print(f"{name:22s}", fs.qa.summarize(fs.qa.check(fig, **{k: fig._figstudio.get(k) for k in ("venue", "preset")})).splitlines()[0])


# 0. the optional `anchor` look: metric panels, ablation ramp, highlighted curve
cols = fs.palettes.roles("Ours", ["Ours w/o both", "Ours w/o memory"], ["BM25", "DPR", "ColBERT"])
names = list(cols)
fig, axs = fs.figure(preset="anchor", venue="icml", span="wide", ncols=4, aspect=0.27)
R.metric_panels(axs, names, {"Recall@10": [.52, .61, .66, .64, .71, .78], "nDCG@10": [.41, .50, .55, .53, .60, .66],
                             "MRR": [.38, .47, .52, .49, .57, .63], "Latency (s)": [.12, .35, .81, .40, .44, .47]},
                err={k: [.02, .03, .02, .03, .02, .02] for k in ("Recall@10", "nDCG@10", "MRR")},
                better={"Latency (s)": "min"}, colors=cols, refs={"Oracle": {"Recall@10": .84, "nDCG@10": .73, "MRR": .70}})
fs.legend_row(fig)
done(fig, "metrics_anchor")

fig, axs = fs.figure(preset="anchor", venue="icml", span="wide", ncols=2, aspect=0.36)
x = np.arange(0, 9)
R.lines(axs[0], x, {"SFT": 40 + 9 * np.log1p(x), "DPO": 40 + 13 * np.log1p(x), "Ours": 40 + 19 * np.log1p(x)},
        highlight="Ours", xlabel="Training steps (k)", ylabel="Win rate (%)")
R.bars(axs[1], ["Math", "Code", "Chat"], {"SFT": [41, 38, 60], "DPO": [48, 45, 66], "Ours": [57, 55, 71]},
       highlight="Ours", ylabel="Win rate (%)", annotate=True, fmt="{:.0f}")
fs.panel_labels(fig, axs)
done(fig, "curves_anchor")

d = fs.Diagram(preset="anchor", venue="icml", span="wide")
d.box("s", (0, 1), "Sequence", color="green")
d.box("g", (0, 0), "Structure", color="blue")
d.box("p", (0, -1), "Properties", color="yellow")
d.box("es", (2.4, 1), "Seq. encoder", kind="model", color="green")
d.box("eg", (2.4, 0), "Graph encoder", kind="model", color="blue")
d.box("ep", (2.4, -1), "MLP", kind="model", color="yellow")
d.box("f", (5.0, 0), "Attention\nfusion", kind="model", color="purple")
d.box("y", (7.4, 0), "Prediction", kind="io", color="gray")
for a, b in (("s", "es"), ("g", "eg"), ("p", "ep"), ("eg", "f"), ("f", "y")):
    d.arrow(a, b)
d.arrow("es", "f", style="elbow", sides=("r", "t"))
d.arrow("ep", "f", style="elbow", sides=("r", "b"))
d.draw()
done(d.fig, "diagram_anchor")

rng2 = np.random.default_rng(3)
fig, axs = fs.figure(preset="anchor-journal", venue="nature", span="wide", ncols=3, aspect=0.3)
R.bar_points(axs[0], {"Vehicle": rng2.normal(1, .2, 8), "Drug A": rng2.normal(1.6, .3, 8), "Drug B": rng2.normal(1.2, .25, 8)},
             comparisons=[(0, 1, "P = 0.002")], ylabel="Fold change")
R.heatmap(axs[1], rng2.uniform(0, 1, (4, 5)), row_labels=list("ABCD"), col_labels=["d1", "d2", "d3", "d4", "d5"], cmap="Blues",
          annotate=True)
R.scatter(axs[2], rng2.normal(size=80), rng2.normal(size=80), xlabel="Predicted", ylabel="Measured")
fs.panel_labels(fig, axs)
done(fig, "bio_anchor")

# method figure with stages, token strips, frozen/trained marks and a key
fs.apply("icml")
d = fs.Diagram(venue="icml", span="wide")
d.box("img", (0, 0.75), "Image", kind="io", color="gray", w=1.3)
d.tokens("txt", (0, -0.75), ["a", "red", "...", "car"], color="gray", size=0.36)
d.box("ve", (2.0, 0.75), "Image\nenc.", kind="encoder", color="blue", mark="frozen", w=1.2, h=1)
d.box("te", (2.0, -0.75), "Text\nenc.", kind="encoder", color="green", mark="frozen", w=1.2, h=1)
d.tokens("z", (4.55, 0), ["v", "v", "v", "t", "t"], color=["blue"] * 3 + ["green"] * 2, size=0.36)
d.box("ad", (4.55, 1.05), "Adapter", color="orange", mark="trained", h=0.7)
d.box("bb", (7.1, 0), "Transformer\nblock × N", kind="model", color="purple", stack=2, w=1.7, h=1.1, mark="trained")
d.box("dec", (9.75, 0), "Decoder", kind="decoder", color="purple", mark="trained", w=1.3, h=1)
d.box("y", (11.55, 0), "Answer", kind="io", color="gray", w=1.3)
for a, b in (("img", "ve"), ("txt", "te"), ("z", "bb"), ("bb", "dec"), ("dec", "y")):
    d.arrow(a, b)
d.arrow("ve", "z", style="elbow", sides=("r", "l"))
d.arrow("te", "z", style="elbow", sides=("r", "l"))
d.arrow("ad", "z", sides=("b", "t"))
d.arrow("dec", "bb", "gradient", style="elbow", sides=("b", "b"), dashed=True)
d.stages([(["img", "txt", "ve", "te"], "1. Encode", "blue"), (["z", "ad"], "2. Align", "orange"),
          (["bb", "dec", "y"], "3. Generate", "purple")])
d.key([("frozen", "frozen"), ("trained", "trained"), ("solid", "forward"), ("dashed", "backward"),
       ("blue", "image tokens"), ("green", "text tokens")])
d.draw()
done(d.fig, "stages_icml")

# one script, three venues: illustrate="auto" gives icons and pastel stages, grey line icons, or plain boxes
for venue in ("neurips", "ieee", "nature"):
    fs.apply(venue)
    d = fs.Diagram(venue=venue, span="wide", illustrate="auto")
    d.box("q", (0, 0.8), "Question", kind="io", color="gray", w=1.4)
    d.icon("lib", (0, -0.8), "documents", "Corpus")
    d.icon("ret", (2.3, 0), "search", "Retriever")
    d.icon("ag", (5.0, 0), "agent", "Solver\nagent")
    d.box("mem", (7.3, 0.8), "Memory", kind="data", color="gray", w=1.4)
    d.icon("tool", (7.3, -0.8), "code", "Tools")
    d.icon("ver", (10.0, 0), "shield", "Verifier")
    d.box("a", (12.2, 0), "Answer", kind="io", color="gray", w=1.4)
    for a, b, both in (("q", "ret", False), ("lib", "ret", False), ("ag", "mem", True), ("ag", "tool", True)):
        d.arrow(a, b, style="elbow", sides=("r", "l"), both=both)
    d.arrow("ret", "ag")
    d.arrow("ag", "ver")
    d.arrow("ver", "a")
    d.arrow("ver", "ag", "retry", style="elbow", sides=("b", "b"), dashed=True, loop=1.3)
    d.stages([(["q", "lib", "ret"], "1. Retrieve"), (["ag", "mem", "tool"], "2. Solve"), (["ver", "a"], "3. Verify")])
    d.draw()
    done(d.fig, f"illustrated_{venue}")

# 1. training curves with bands, direct labels (NeurIPS)
fig, ax = fs.figure(preset="neurips", span="single", aspect=0.55)
steps = np.arange(0, 101, 5)
ys = {m: 1 - np.exp(-steps / s) * 0.8 + rng.normal(0, 0.01, len(steps)) for m, s in
      [("Ours", 18), ("PPO", 30), ("DPO", 40)]}
R.lines(ax, steps, ys, err={m: 0.03 for m in ys}, xlabel="Training steps (k)", ylabel="Win rate", markers=False)
done(fig, "lines_neurips", tikz=True)

# 2. grouped bars with error bars and a baseline (IEEE)
fig, ax = fs.figure(preset="ieee", span="single", aspect=0.6)
R.bars(ax, ["MMLU", "GSM8K", "HumanEval", "ARC"], {"Base": [62, 41, 30, 70], "+SFT": [65, 55, 38, 72],
                                                  "+RL (ours)": [67, 63, 45, 75]},
       err={"Base": [1, 2, 2, 1], "+SFT": [1, 2, 2, 1], "+RL (ours)": [1, 1.5, 2, 1]}, ylabel="Accuracy (%)",
       baseline=(25, "chance"))
done(fig, "bars_ieee", tikz=True)

# 3. forest plot (Nature)
fig, ax = fs.figure(preset="nature", span="single", aspect=0.7)
labels = [f"Cohort {c}" for c in "ABCDEFG"]
est = rng.normal(0.2, 0.25, 7)
R.dots(ax, labels, est, err=rng.uniform(0.08, 0.25, 7), ref=0, groups=["Europe"] * 3 + ["Asia"] * 4,
       xlabel="Effect size (Cohen's d)")
done(fig, "dots_nature")

# 4. annotated heatmap + confusion matrix (CVPR, two panels)
fig, axs = fs.figure(preset="cvpr", span="wide", aspect=0.32, ncols=2)
M = rng.random((6, 6)) * 0.4 + np.eye(6) * 0.6
R.confusion(axs[0], M, ["cat", "dog", "car", "bus", "tree", "sky"])
C = np.corrcoef(rng.normal(size=(6, 40)))
R.heatmap(axs[1], C, [f"f{i}" for i in range(6)], [f"f{i}" for i in range(6)], center=0, cbar_label="Pearson r")
fs.panel_labels(fig, axs)
done(fig, "heatmaps_cvpr")

# 5. scatter with fit (Science)
fig, ax = fs.figure(preset="science", span="single", aspect=0.9)
x = rng.normal(size=120)
R.scatter(ax, x, 0.7 * x + rng.normal(0, 0.5, 120), fit=True, xlabel="Predicted ΔG (kcal/mol)",
          ylabel="Measured ΔG (kcal/mol)", diag=True)
done(fig, "scatter_science")

# 6. distributions (Cell, raincloud)
fig, ax = fs.figure(preset="cell", span="single", aspect=0.7)
R.distribution(ax, {"WT": rng.normal(1, .3, 40), "KO": rng.normal(.6, .35, 40), "Rescue": rng.normal(.9, .3, 40)},
               kind="raincloud", ylabel="Relative expression")
done(fig, "raincloud_cell")

# 7. stacked shares (ACL)
fig, ax = fs.figure(preset="acl", span="single", aspect=0.55)
R.stacked(ax, ["English", "Hindi", "Swahili", "Vietnamese"],
          {"Correct": [80, 62, 48, 66], "Wrong fact": [10, 20, 25, 18], "Refusal": [6, 10, 17, 9],
           "Off-language": [4, 8, 10, 7]})
done(fig, "stacked_acl")

# 8. pareto (ICML)
fig, ax = fs.figure(preset="icml", span="single", aspect=0.7)
cost = np.array([1, 3, 7, 13, 34, 70, 8, 2])
score = np.array([45, 55, 61, 64, 70, 72, 68, 58])
R.pareto(ax, cost, score, labels=["S", "M", "L", "XL", "XXL", "Huge", "Ours", "Tiny"], logx=True,
         xlabel="Parameters (B)", ylabel="Accuracy (%)", ours="Ours")
done(fig, "pareto_icml")

# 9. ablation (ACM)
fig, ax = fs.figure(preset="acm", span="single", aspect=0.5)
R.ablation(ax, ["− retrieval", "− reranker", "− self-check", "+ larger LM"], [-6.2, -2.1, -0.4, 1.3],
           ref_name="full system", unit=" pt")
done(fig, "ablation_acm")

# 10. volcano + survival (Nature, two panels)
fig, axs = fs.figure(preset="nature", span="wide", aspect=0.36, ncols=2)
fc = rng.normal(0, 1.2, 800)
p = 10 ** -(np.abs(fc) * rng.uniform(0.5, 3, 800))
R.volcano(axs[0], fc, p, labels=[f"G{i}" for i in range(800)], top=5)
t = rng.exponential(10, 120)
R.survival(axs[1], np.minimum(t, 25), (t < 25).astype(int), groups=np.repeat(["Control", "Treated"], 60))
fs.panel_labels(fig, axs)
done(fig, "bio_nature")

# 11. calibration + roc (minimal)
fig, axs = fs.figure(preset="minimal", span="wide", aspect=0.42, ncols=2)
conf = rng.uniform(0.3, 1, 2000)
R.calibration(axs[0], conf, rng.uniform(0, 1, 2000) < conf ** 1.4)
fpr = np.linspace(0, 1, 50)
R.roc(axs[1], {"Ours": (fpr, fpr ** 0.25), "Baseline": (fpr, fpr ** 0.5)})
done(fig, "calib_roc_minimal")

# 12. method diagram (NeurIPS, wide)
fs.apply("neurips")
d = fs.Diagram(venue="neurips", span="wide")
d.box("q", (0, 0), "User\nquery", kind="io", color="gray")
d.box("ret", (2.4, 0), "Retriever", color="sky")
d.box("db", (2.4, -1.3), "Corpus\nindex", kind="data", color="gray")
d.box("lm", (5.0, 0), "Policy LM", kind="model", color="blue")
d.box("rm", (5.0, 1.5), "Reward\nmodel", kind="model", color="orange")
d.box("out", (7.6, 0), "Answer", kind="io", color="green")
d.arrow("q", "ret", "query")
d.arrow("db", "ret")
d.arrow("ret", "lm", "passages")
d.arrow("lm", "out")
d.arrow("lm", "rm", "samples", sides=("t", "b"))
d.arrow("rm", "out", "reward", style="elbow", sides=("r", "t"), dashed=True)
d.group(["lm", "rm"], "RL fine-tuning", color="blue")
d.draw()
done(d.fig, "diagram_neurips")

# 13. table
tab = fs.Table(["Method", "Acc", "F1", "Latency (ms)"],
               [["BM25", 61.2, 58.0, 12], ["DPR", 68.4, 66.1, 35], ["Ours", 71.9, 70.2, 30]],
               better=[None, "max", "max", "min"], decimals=[0, 1, 1, 0], caption="Retrieval results.",
               label="tab:main", highlight_rows=[2])
open(f"{out}/table_main.tex", "w", encoding="utf-8").write(tab.to_latex())
tab.to_pptx(f"{out}/table_main.pptx")
print("table_main             wrote .tex and .pptx")

# 14. replicate points + exact P brackets (Cell)
fs.apply("cell")
fig, ax = fs.figure(preset="cell", span="single", aspect=0.8)
R.bar_points(ax, {"Vehicle": rng.normal(1, .2, 8), "Drug A": rng.normal(1.6, .3, 8), "Drug B": rng.normal(1.2, .25, 8)},
             comparisons=[(0, 1, "P = 0.002"), (0, 2, "P = 0.09")], ylabel="Fold change")
done(fig, "barpoints_cell")

# 15. qualitative grid with zoom boxes and a scale bar (CVPR)
fs.apply("cvpr")
fig = fs.figure(preset="cvpr", span="wide", aspect=0.42)[0]
fig.clf()
yy, xx = np.mgrid[0:96, 0:128]
imgs = [[np.clip(np.sin(xx / (6 + r + c)) * np.cos(yy / (8 + 2 * r)) * 0.5 + 0.5 + rng.normal(0, 0.12 / (c + 1), xx.shape), 0, 1)
         for c in range(4)] for r in range(2)]
axs = R.image_grid(fig, imgs, row_labels=["Scene 1", "Scene 2"], col_labels=["Input", "Baseline A", "Baseline B", "Ours"],
                   highlight_col=3, zoom=(70, 20, 110, 50))
R.scale_bar(axs[1][0], 20, "20 µm", units_per_pixel=0.5)
done(fig, "imagegrid_cvpr")

# 16. many causes in hue families (Nature, 100% stacked)
fs.apply("nature")
fig, ax = fs.figure(preset="nature", span="wide", aspect=0.32)
groups = {"Cardiovascular": ["Stroke", "Ischaemic heart"], "Cancer": ["Lung", "Breast", "Colorectal"],
          "Infectious": ["Lower respiratory", "TB"]}
cols = fs.palettes.hue_families(groups)
parts = {c: rng.uniform(2, 10, 4) for c in cols}
R.stacked(ax, ["Low income", "Lower-middle", "Upper-middle", "High income"], parts, colors=cols, min_label=0.09)
done(fig, "huefamilies_nature")
