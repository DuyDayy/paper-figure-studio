# What good figures do

Two sources, in order of weight. When they disagree, follow the first.

## 1. The house look (highest weight)

Modelled on the 50 figures in
[figures4papers](https://github.com/ChenLiu-1996/figures4papers) by Chen Liu, drawn for papers
at NeurIPS, ICML, ECCV and Nature Machine Intelligence. They were chosen as the house style
because the plugin's owner prefers them, not because of a measured advantage. Measurements and
notes per figure: `corpus/figures4papers/` in the repository.

| Seen in the 50 figures | Rule here |
|---|---|
| 47 use colour with a job: 23 by role, 18 for one highlighted series, 3 to carry an annotation, 3 bold "ours" in tables or panels | navy is ours, soft hues are the rest, a hue ramp is a family or an ablation |
| All 33 result plots whose scripts set a style use open axes; none of the 50 has a grid | `anchor` presets: left and bottom spines, no grid |
| 25 place the legend outside the data, most often one for all panels | `fs.legend_row(fig)` |
| 23 use arrows, many for "higher/lower is better"; 14 print values; 14 draw reference lines | `R.metric_panels(better=, refs=)` |
| 8 composites use bold lowercase panel letters | `fs.panel_labels(fig, axs)` |

Not copied:

| Problem seen | Here instead |
|---|---|
| Text too small in print: placed 7 in wide, 21 of 33 plots have text below 5 pt (median 4.7 pt) | draw at final size, 7–8 pt; QA `Q2-font` |
| 6 of 24 figures with bars cut the value axis above zero, 7 more start a rank axis at 1 | bars start at zero, or use `R.dots`; QA `Q14-baseline` |
| Soft greens and reds that merge for colour-blind readers | hues re-picked; six-colour minimum CIEDE2000 is 10 or more |
| The same legend repeated in every panel; two series with one name | one legend row, unique labels |

## 2. Recent highly cited papers

Distilled from a corpus of 201 papers and 1,014 figures (2023–2025, six field families).
144 of those figures were reviewed image by image for style. Full tables, method and
limits: `corpus/findings.md` and `corpus/README.md` in the repository. The samples per field
are small (10–30 reviewed figures), so treat the shares as tendencies, not as norms, and
remember that citations measure attention, not figure quality: the mean rating was 3.3/5.

## Tendencies by field (reviewed sample)

| Field | Data charts | Diagrams | Images/examples | Panel labels | Look |
|---|---|---|---|---|---|
| ML/AI (n=30) | 47% | 40% | 33% | 3% | line plots, "ours" saturated vs. faded baselines, pastel rounded-box diagrams with icons |
| CS systems, SE, HCI, graphics (30) | 27% | 37% | 40% | 20% | layered architectures, methods-by-examples image grids, code linked to numbered steps |
| Physical & math sciences (25) | 52% | 44% | 12% | 8% | boxed axes, log scales, direct labels (24%), math notation on schematics |
| Life sciences (25) | 48% | 60% | 36% | 40% | sans, open axes, no grid, bold lowercase panel letters, one colour per entity across panels |
| Medicine & health (24) | 79% | 25% | 12% | 25% | trends by age/year, stacked burden charts, small multiples, open axes |
| Economics & social (10) | 90% | 20% | 0% | 30% | often unstyled defaults, lowest ratings (2.6/5) |

A figure can count in more than one column.

## What the best figures share

- **Colour carries roles.** The same entity keeps its colour in every panel, label and
  even in the text that mentions it. Diagrams use 2–4 pastel fills plus one saturated
  accent for the new part.
- **Restraint.** The median figure uses 3 hue families (4 in life sciences and medicine)
  on a white background.
- **Structure is visible.** Dashed containers group stages, zoom lines expand a block into
  detail, thin arrows link numbered steps.
- **Labels sit on the data** (value labels, direct labels) instead of in a distant legend.
- **Lowercase bold panel letters** in the life sciences went with higher ratings.

## Recurring flaws, and the figstudio answer

| Flaw seen | Answer |
|---|---|
| Unstyled plotting defaults, tiny tick labels | a preset plus drawing at final size; QA `Q2-font` |
| Missing legend, axis labels or units | `labels="direct"`, always pass `xlabel`/`ylabel` |
| Transparent PNG turning black in dark viewers and hiding text | opaque background by default; QA `Q13-transparent` |
| Red/green pairs, inconsistent hues across panels | colour-blind-safe palettes; QA `Q6-cvd`; one colour map per paper |
| 3-D bars, bevels, gradients, drop shadows | not offered; use heatmaps or small multiples |
| Raw screenshots of tools or terminals | re-plot the content, or crop and enlarge |
| Colliding point labels, clipped text | `R.point_label`; QA `Q3-overlap`, `Q4-clipped` |
| Image grids without headers | `R.image_grid(row_labels=, col_labels=, zoom=)` |

## Field recipes

- **ML/AI**: `lines(highlight="Ours")`, `pareto(ours=...)`, `Diagram` with one hue per
  module, `image_grid` for qualitative results. One shared legend row above the panels.
- **Systems/SE**: layered or left-to-right `Diagram`; `distribution(kind="ecdf")` rather
  than side-by-side histograms for long-tailed counts and latencies.
- **Physics, maths, statistics**: log axes beyond two decades, colour for one factor and
  line style for the other, a labelled colour bar on every field image.
- **Life sciences**: `bar_points` (replicates plus exact P values), `scale_bar` on every
  micrograph, `panel_labels(style="nature")`.
- **Medicine**: `palettes.hue_families` for many causes in a few groups, bands in the line's
  own colour for projections, one shared y-scale for small multiples.
- **Economics, social science**: restyle defaults, sort bars, solid = observed and dashed =
  estimated in the same colour, diverging maps centred on the reference value.

## Learned palettes

`palettes.get("learned:ml")`, `cs-systems`, `physical`, `life-science`, `medicine`, `social`,
`corpus`. They echo each field's common hues and are filtered for colour-vision safety, but
the curated palettes (`okabe-ito`, `tol-*`) remain the safer default. Check the scores with
`figstudio palettes`.
