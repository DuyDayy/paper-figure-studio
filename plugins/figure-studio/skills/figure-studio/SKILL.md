---
name: figure-studio
description: Make publication-quality figures for papers in any field (ML/NLP/CV, systems, software engineering, HCI, biology, medicine, physics, chemistry, economics, social science) and export them as PDF/SVG/PNG plus an editable PowerPoint copy whose shapes can be restyled by hand (in PowerPoint, or live in VS Code or a browser) and synced back. Covers choosing the right chart for the message, venue sizes (Nature, Science, Cell, IEEE, ACM, NeurIPS, ICML, ACL, CVPR, LNCS...), style presets, palettes scored for colour vision, fonts and typography, multi-panel layout, method/pipeline/architecture diagrams, booktabs tables, pgfplots/TikZ export, conference posters and slides, and a QA gate. Use it whenever the user wants to plot, draw, redraw, restyle, beautify or check a figure, chart, plot, graph, diagram, schematic or results table for a paper, thesis, poster or talk, or mentions "vẽ hình", "vẽ biểu đồ", "hình cho paper", "sơ đồ phương pháp", "chỉnh hình trong PowerPoint", "xem hình trực tiếp", "xuất pptx", even if they only paste data and say "make this look good".
---

# Figure Studio

Figures are drawn with matplotlib through the `figstudio` library bundled in this plugin.
Every figure is drawn at its final print size, checked, and saved as PDF (vector, for
LaTeX), PNG (600 dpi), SVG and an editable PowerPoint slide, with a manifest that lets
manual PowerPoint edits flow back into the PDF.

Launcher: `${CLAUDE_PLUGIN_ROOT}/bin/figstudio` (on PATH as `figstudio` while the plugin is
enabled). It runs with `uv` (fetches matplotlib, numpy, python-pptx, pillow, lxml on first
use) or any Python 3.10+ that already has them. Check with `figstudio doctor`.

## Workflow

1. **Pin down the message.** One figure, one claim. Write the sentence the figure must
   support ("RL improves every benchmark, most on GSM8K") before choosing a chart. Ask
   for the venue if it is not known; it fixes the width, fonts and conventions.
2. **Choose the chart** from the message and the data shape: read
   `references/chart-chooser.md`. Field conventions (forest plots in medicine, volcano
   plots in genomics, Pareto fronts in efficient ML...) are listed there too. For a method,
   pipeline or overview figure read `references/diagrams.md` instead, and look at a few
   published ones first: `figstudio refs WORDS --kind pipeline --fetch DIR`.
3. **Choose preset and venue** (`references/styles-venues.md`): the venue sets the width
   (`span="single"` column or `"wide"` full width), the preset sets fonts, sizes, strokes,
   grid and palette. Use one preset for every figure of a paper. Name it in every
   script; without one you get `nature`, or the preset applied earlier in the same script.
4. **Pick colours deliberately** (`references/color-typography.md`): categorical palette
   for unordered groups, sequential for magnitude, diverging around a meaningful zero,
   `highlight=` when one series (usually "ours") is the point. Give each method the same
   colour in every figure of the paper.
5. **Write a figure script** (template below) next to the paper's data, never inline in
   chat only. Use recipes from `figstudio.recipes` when one fits; plain matplotlib on the
   returned axes is fine for anything else.
6. **Run it**: `figstudio run make_fig2.py`. Read the QA report it prints, then look at the
   PNG with the Read tool. Fix every FAIL and every WARN you cannot justify. Check the
   visual checklist at the end of this file.
7. **Deliver**: tell the user which file goes where (`\includegraphics{fig2.pdf}`; PPTX for
   hand edits; `.tex` if pgfplots was requested) and summarise the QA result.
8. **After the user edits the PowerPoint copy**: run `figstudio sync fig2.pptx`. Unchanged
   slides keep their files byte for byte; edited slides are redrawn into PDF/SVG/PNG and
   the old files are backed up. When the data or the script change later, just run the
   script again: `save()` replays the manual edits on the new figure. Pass its "SKIPPED"
   lines on to the user, because those edits are not in the new figure (details:
   `references/pptx-roundtrip.md`).
9. **When the user wants to see or adjust the figure live** ("show it here", "let me edit it",
   "xem trực tiếp", "chỉnh trực tiếp"): start `figstudio live fig2.pptx --script make_fig2.py`
   as a background command, read the address from its output and give it to the user. In VS Code
   they open it with Cmd/Ctrl+Shift+P, "Simple Browser: Show". Their edits land in the `.pptx`,
   so run `figstudio status` before you change that figure again, change it through the script
   (never by rewriting the slide), and run `figstudio sync` when they are done. Stop the command
   you started once they have finished; it also stops by itself after 30 minutes without a viewer.

## Optional look: `anchor`

Use this look only when the user asks for it: by name, as the "figures4papers style", or by
describing it (navy for our method, soft hues for the rest). It is not the default, so do not
switch to it on your own. If the paper already uses it, keep it for the remaining figures.

```python
fig, axs = fs.figure(preset="anchor", venue="icml", span="wide", ncols=4, aspect=0.27)
```

Use `preset="anchor-journal"` for Nature, Science, Cell and PNAS, which need smaller type.
`palettes.roles`, `R.metric_panels` and `fs.legend_row` work with every preset. What makes the
look, and what to keep when writing plain matplotlib:

- **Navy means ours.** One dark, saturated colour for the proposed method; softer hues for
  everything else; ours comes last in every group. `fs.palettes.roles("Ours", variants, baselines)`
  gives ablations a navy ramp that darkens towards the full method, and related baselines
  can share a hue.
- **Open axes, solid strokes, no grid**, sans-serif type, plain centred panel titles.
- **One small panel per metric** (`R.metric_panels`), with an arrow in the title for the better
  direction, exact values on the bars and dashed lines for floor and ceiling.
- **One legend for the whole figure**, in a row under the panels: `fs.legend_row(fig)`.
- **Diagrams**: rounded pastel boxes with near-black edges, one hue per input stream or role,
  carried from the input through its encoder.

Two habits of the figures it is modelled on are deliberately not copied: bars that start
above zero (QA `Q14-baseline`) and very wide canvases whose text shrinks below 5 pt in print.

## Illustrated method figures: only where the venue suits them

`fs.Diagram(venue=..., illustrate="auto")` with `d.icon(...)` gives icon cards on pastel stages for ML,
NLP and vision conferences, a grey and sparing version for IEEE, ACM and similar, and plain boxes for
Nature, Science, Cell and PNAS. Use it for the overview figure of a paper about agents, tools,
retrieval or people, or when the user asks for an illustrated or "AutoFigure" look; leave it off for
theory, network architectures and charts, and when the paper's other figures are plain. Keep to
3 to 6 icons. Details: `references/diagrams.md`.

## Script template

```python
import numpy as np
import figstudio as fs
from figstudio import recipes as R

fig, ax = fs.figure(preset="neurips", span="single", aspect=0.6)   # final size
R.lines(ax, steps, {"Ours": ours, "PPO": ppo}, err={"Ours": ours_sd, "PPO": ppo_sd},
        highlight="Ours", xlabel="Training steps (k)", ylabel="Win rate")
fs.save(fig, "figures/fig2")            # + tikz=True for pgfplots, pgf=True for LaTeX fonts
```

Multi-panel: `fig, axs = fs.figure(preset="nature", span="wide", ncols=3, aspect=0.33)` or
`mosaic="AAB;CCB"`, then `fs.panel_labels(fig, axs)` and, if the panels share series,
`fs.legend_row(fig)`. Diagrams: `fs.Diagram` (see
`references/diagrams.md`). Tables: `fs.Table(...).to_latex() / .to_pptx()` (see
`references/tables.md`). Posters and slides: `references/poster-slide.md`.

Recipes (each docstring says when to use it): `lines`, `bars`, `metric_panels` (methods on 3–5
metrics, one panel each), `dots` (estimates with CIs,
forest plot), `heatmap`, `confusion`, `scatter`, `distribution` (box+strip, violin,
raincloud, hist, ecdf), `stacked`, `slope`, `pareto`, `ablation`, `calibration`, `roc`,
`volcano`, `survival`, `bar_points` (replicates + P-value brackets), `image_grid`
(qualitative comparison). Helpers: `fs.direct_labels(ax)`, `R.point_label`, `R.plain_log`,
`R.scale_bar`, `fs.palettes.hue_families` (many categories in a few groups).

## Rules

- **Never invent data.** Plot only numbers the user gave or that scripts in the project
  produce. If the user asks for a mock-up, say the data are illustrative in the file name
  and in your reply.
- **Final size, real fonts.** Never scale a figure in LaTeX by more than a few percent;
  change `span`/`aspect` instead. Text at print size is 5–7 pt in journals, 7–9 pt in CS
  proceedings, never below 5 pt (QA fails it).
- **Read without colour.** Pair colour with marker, line style, hatch or a direct label for
  any series a reader must tell apart. QA simulates deuteranopia, protanopia, tritanopia
  and grayscale.
- **Label data, not legends**, when there are at most ~6 lines: `labels="direct"`.
- **Keep the ink for data**: no 3-D, no shadows, no gradient fills, no box around the
  legend in journal styles, gridlines light and behind the data, no chart titles inside
  journal figures (the caption says it).
- **Units and directions** in axis labels ("Latency (ms)", "Accuracy (%) ↑" in tables).
- **Consistency across the paper**: same preset, same method→colour mapping, same order
  of methods in every legend and table, same panel-label style.
- **Opaque white background.** Transparent PNGs turn black in dark viewers and hide text.
- **Honest scales**: bars start at zero; use dots or a broken axis note otherwise; log
  scales are labelled as such; error bars say what they are (SD, SE, 95% CI) in the caption.
- **Captions** (when asked to write one): first sentence states the finding, then what is
  plotted, the n, what error bars mean, and any abbreviation.

## Visual checklist (look at the PNG)

Text readable and not overlapping; nothing cut at the edges; legend not covering data;
the key comparison is visually obvious within 5 seconds; colours consistent with the
other figures; panel letters aligned; axis ranges sensible (no wasted half-empty axes);
tick labels not crowded; numbers formatted with sensible precision.

## Commands

| Command | Purpose |
|---|---|
| `figstudio run script.py [args]` | run a figure script with figstudio importable |
| `figstudio status fig.pptx` | was the PowerPoint copy edited since saving? which shapes? |
| `figstudio sync fig.pptx` | redraw pdf/png/svg from an edited slide; keep files when unchanged |
| `figstudio live fig.pptx [--script s.py] [--watch data.csv]` | show and edit the slide in VS Code or a browser; follow PowerPoint saves and script changes |
| `figstudio render any.pptx` | draw any slide to pdf/png/svg without PowerPoint |
| `figstudio palettes [--check HEX ...]` | palette list with colour-vision scores, or test your colours |
| `figstudio venues` / `figstudio presets` | widths per venue / style presets |
| `figstudio table data.csv --better -,max,min` | CSV to booktabs .tex, .md and editable .pptx |
| `figstudio doctor` | dependencies, fonts, LaTeX/LibreOffice availability |

## References

| File | Read when |
|---|---|
| `references/chart-chooser.md` | choosing the chart type; field conventions |
| `references/styles-venues.md` | picking preset, venue width, panel layout |
| `references/color-typography.md` | choosing colours and fonts, colour-vision safety |
| `references/diagrams.md` | method / pipeline / architecture figures |
| `references/tables.md` | results tables (LaTeX booktabs, PowerPoint) |
| `references/poster-slide.md` | posters and talk slides |
| `references/pptx-roundtrip.md` | editing in PowerPoint, sync, what survives |
| `references/corpus-findings.md` | what ~200 recent highly cited papers actually do |
| `examples/gallery.py` (plugin root) | a working example of every recipe |
