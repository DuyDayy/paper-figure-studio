# Choosing the chart

Start from the sentence the figure must support, then the shape of the data.

## By message

| The reader should see... | Use | Recipe | Avoid |
|---|---|---|---|
| A trend over an ordered variable (steps, size, time, budget) | line chart; bands for variability | `lines` | bars for >6 ordered points |
| How methods compare on a few tasks | grouped bars (zero-based) or a dot plot | `bars`, `dots` | 3-D bars, radar charts |
| Estimates with uncertainty, effects vs. zero | dot-and-whisker / forest plot | `dots(ref=0)` | bars with error bars when zero is not meaningful |
| Change between two conditions per item | slope chart or paired dots | `slope` | two separate bar charts |
| Contribution of components | ablation bars from the full model | `ablation` | a table only, when the point is the ranking |
| Composition of a whole | 100% stacked bars (horizontal) | `stacked` | pies with >4 slices, donuts |
| Distribution of values per group | box + points (n<300), violin/raincloud, ECDF | `distribution` | mean-only bars ("dynamite plots") |
| Relationship between two measures | scatter, optional fit or y=x line | `scatter(fit=..., diag=...)` | connecting unordered points |
| Quality vs. cost trade-off | scatter with Pareto frontier, log cost | `pareto` | two separate bar charts |
| Values over two factors / matrix | annotated heatmap | `heatmap` | rainbow colour maps |
| Classification errors | row-normalised confusion matrix | `confusion` | raw counts with imbalanced classes |
| Calibration | reliability diagram + ECE | `calibration` | |
| Detection trade-off | ROC (balanced) or precision–recall (imbalanced) | `roc` | ROC alone for rare positives |
| Group means with few replicates | bars + every point + exact P values | `bar_points` | bars alone, stars without n |
| Qualitative comparison of outputs | grid: methods as columns, examples as rows, zoom boxes | `image_grid` | uneven crops, no headers |
| Many categories in a few groups | stacked bars, one hue family per group | `stacked(colors=palettes.hue_families(...))` | 15 unrelated colours |
| Many series | small multiples sharing axes, or highlight one | `figure(ncols=…)`, `highlight=` | >8 colours in one panel |
| A process, system or model | boxes-and-arrows diagram | `Diagram` | screenshots of slides |

Rules of thumb:
- Position on a common scale beats length, which beats angle and area, which beat colour
  intensity (Cleveland & McGill). Put the key comparison on a shared axis, side by side.
- Order categories meaningfully: by value for nominal categories, natural order for
  ordinal ones; keep the method order identical across figures and tables.
- Fewer than ~10 numbers: consider a table or a sentence instead of a figure.
- One figure, one message; split figures that need two captions.

## By field (what readers expect)

| Field | Conventions |
|---|---|
| ML / NLP / CV | teaser figure on page 1 (method overview or headline result); training curves with seeds as bands; benchmark bars or tables with ↑/↓; qualitative examples grid; scaling plots on log axes; Pareto fronts for efficiency |
| Systems / SE / databases | throughput–latency curves, CDFs of latency, stacked time breakdowns, speedup bars with geometric mean, architecture diagrams |
| HCI | Likert distributions as diverging stacked bars, box/strip plots per condition, study procedure diagram |
| Biology / genomics | multi-panel figures labelled a, b, c; volcano and MA plots; heatmaps with clustering; violin/box + points; microscopy panels with scale bars |
| Medicine / epidemiology | forest plots with CIs and a null line; Kaplan–Meier curves with numbers at risk; CONSORT/PRISMA flow diagrams |
| Physics / chemistry / materials | line plots with error bars, inset panels, log–log scaling laws, colour maps (viridis/cividis), spectra with offsets |
| Economics / social science | coefficient plots, event-study plots with CIs, binned scatter, maps (choropleth with sequential palettes) |
| Statistics | QQ plots, ECDFs, posterior densities, coverage plots |

## Layout of multi-panel figures

- Label panels `a, b, c` (bold lowercase, journals) or `(a) (b)` (CS); `panel_labels()`.
- Align axes across panels; share y when values are comparable (`sharey=True`).
- Read order left→right, top→bottom; one legend for the whole figure when panels share
  series (`fig.legend(..., loc="outside upper center")`).
- Teaser / overview figure: left = problem or input, middle = method, right = result.
