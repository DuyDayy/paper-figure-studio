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
