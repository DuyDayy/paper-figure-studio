# Figure Studio: specification (v0.1)

A Claude Code plugin that draws publication-quality figures for any kind of paper, in many styles, learned from about 200 recent highly cited papers across fields, and exports every figure to an editable PowerPoint file that round-trips back to the paper.

## 1. Goals

| # | Goal | Acceptance check |
|---|---|---|
| G1 | Draw figures for any field (ML/NLP/CV, SE/PL/systems/security, HCI/vis/statistics, natural and medical sciences) | Every recipe in §4 has a worked example or test that renders |
| G2 | Choose the right figure type for the message, and present it well | The skill asks "what should the reader see?" first and maps the intent to a type with the decision table in `references/chart-chooser.md` |
| G3 | Many styles, tied to venues and to looks | At least 10 style presets (§5); switching preset changes fonts, sizes, palette, spines, grid without touching the plotting code |
| G4 | Colour and typography learned from papers and from established guidance | Palettes from the corpus (§6) plus Okabe–Ito, Paul Tol, ColorBrewer, viridis family; colour-blind and grayscale checks in QA |
| G5 | Edit like in Illustrator or Figma: export to PPTX where every line, marker, bar, text and arrow is a separate vector shape, grouped and named by layer | Opening the PPTX shows named groups (`Panel a`, `Line: Ours`, `Legend`, diagram node keys); text is editable text, not outlines |
| G6 | Round trip: if the PPTX is not edited, the paper keeps the original vector figure; if it is edited, the figure is re-exported from the PPTX | `figstudio sync` reports `unchanged` and keeps the original files, or `changed: slide N` and regenerates PDF/SVG/PNG from the PPTX |
| G7 | Also emit LaTeX-native output, booktabs tables, and poster/slide variants | PGF (any figure, document fonts), native pgfplots (line/bar/scatter), booktabs `.tex` + editable PPTX table, `slide-16x9` and `poster-a0` targets |
| G8 | Automatic QA gate before delivery | `save()` runs QA and checks font size at print size, overlap, clipping, width, colour-blind separation, grayscale separation, text contrast |

Non-goals: generating data or editing results; reproducing a specific paper's figure; storing copyrighted figures in the repository.

## 2. Users and triggers

Researchers writing a paper, poster or talk who say: "vẽ hình", "make a figure", "plot these results", "draw the pipeline / architecture / overview", "Figure 1 teaser", "make this look like a Nature figure", "export to PowerPoint", "the figure is ugly / unreadable / too small", "booktabs table", "poster version".

## 3. Architecture

```
paper-figure-studio/                 (GitHub repo = plugin marketplace)
├── .claude-plugin/marketplace.json
├── plugins/figure-studio/
│   ├── .claude-plugin/plugin.json
│   ├── bin/figstudio                launcher (on PATH while the plugin is enabled): uv or local Python
│   ├── lib/figstudio/               Python package (library + CLI)
│   │   ├── styles.py                presets, rcParams, venue sizes
│   │   ├── palettes.py, colors.py   named + corpus-learned palettes; CIEDE2000, CVD simulation, contrast
│   │   ├── core.py                  figure(), panel_labels(), direct_labels(), save(), slides()
│   │   ├── recipes.py               one function per chart type
│   │   ├── diagram.py               nodes, edges, groups (drawn with matplotlib)
│   │   ├── icons.py                 line icons for illustrated diagrams
│   │   ├── table.py                 booktabs LaTeX, Markdown, native PPTX table
│   │   ├── pptx_backend.py          matplotlib renderer -> PPTX DrawingML shapes, grouped and named
│   │   ├── pptx_model.py            PPTX -> drawable primitives; visible-content fingerprint
│   │   ├── pptx_render.py           primitives -> matplotlib -> PDF/SVG/PNG
│   │   ├── tikz.py                  native pgfplots export
│   │   ├── pptx_diagram.py          diagram nodes as single shapes, arrows as glued connectors
│   │   ├── merge.py                 replay manual slide edits on a newly drawn slide
│   │   ├── sync.py                  manifest, status, sync
│   │   ├── live.py, live.html       local page that shows and edits the slide
│   │   ├── qa.py                    QA gate (G8)
│   │   └── cli.py                   figstudio sync | status | live | render | palettes | venues | presets | table | doctor
│   ├── skills/figure-studio/
│   │   ├── SKILL.md                 workflow: intent -> type -> style -> draw -> QA -> export -> sync
│   │   ├── references/              chart-chooser, styles-venues, color-typography, diagrams,
│   │   │                            tables, poster-slide, pptx-roundtrip, corpus-findings
│   │   └── evals/                   skill test cases
│   ├── examples/gallery.py          one example per recipe, diagram and table
│   └── tests/                       unit and round-trip tests
└── corpus/                          reproducible study of ~200 papers (no images stored)
    ├── collect.py                   select papers (OpenAlex), fetch figures (arXiv HTML, PMC open-access S3)
    ├── analyze.py                   statistics, learned palettes -> findings.md, palettes_learned.json
    ├── vision.jsonl                 per-figure style features read from the images by model reviewers
    ├── papers.jsonl, figures.jsonl  derived data + links only
    └── findings.md                  statistics -> rules used by the skill
```

Everything is drawn with matplotlib, including diagrams, so one renderer produces PDF, SVG, PNG, PGF and PPTX that look the same.

## 4. Figure types

Recipes: line with band, grouped bar, dot/forest plot, annotated heatmap, confusion matrix, scatter with trend, distribution (box+strip, violin, raincloud, histogram, ECDF), stacked bar, slope chart, Pareto front, ablation, calibration, ROC, volcano, survival, bars with replicate points, image grid.
Other types (ridgeline, Likert, timeline, maps, radar, pie) have no recipe: they are drawn with plain matplotlib on the styled axes and go through the same QA and export. The chart chooser says when they are worth it.
Diagrams (`fs.Diagram`): boxes, data stores, decisions, groups and arrows, for pipelines, architectures and workflows.
Composites: multi-panel figures with a/b/c labels (Nature style) or (a)/(b) (CS style).

## 5. Style presets

`nature`, `science`, `cell` (journal sans, 7 pt, thin spines), `ieee`, `acm`, `neurips`, `icml`, `acl`, `cvpr` (venue column widths and serif/sans as the template uses), `minimal` (Tufte-like: no box, direct labels), `seaborn-paper` (light grid), `dark-slide`, `poster`, and on request `anchor` / `anchor-journal` (source: `corpus/figures4papers/findings.md`). A preset sets: font family and sizes (title/label/tick/legend/annotation), line widths, marker size, spine visibility, grid, legend frame, figure widths (single/1.5/double column), DPI, palette.
Venue widths come from the official templates (measured by compiling the class where available; listed in `references/styles-venues.md`).

## 6. Corpus study (~200 papers)

- Selection: OpenAlex works from 2023–2025, sorted by citations within strata: arXiv (CS subfields, physics, mathematics, statistics, quantitative biology, economics, EESS) and open-access PMC articles (biology, medicine, neuroscience, environment). Target ≈ 200 papers with at least one parsable figure.
- Extraction: arXiv HTML `<figure>`/`<figcaption>` and image URLs; PMC open-access articles through the PMC Open Data S3 bucket (JATS XML `<fig>`/`<caption>` and media files). Up to 8 figures per paper.
- Analysis per figure: type from caption keywords (rules in `collect.py`), panel count, aspect ratio, colour statistics from a downsampled image (background share, number of hue families, saturation, dominant colours in CIELAB). Per paper: figure count, whether Figure 1 is a teaser/overview.
- Output: statistics by field; type frequency; panel and aspect distributions; colour families and "learned palettes" (k-means in CIELAB on dominant colours, kept only if they pass colour-blind and grayscale checks).
- Visual pass: a stratified sample of ~150 figures is reviewed image by image by model reviewers (Claude subagents) who record style features only (chart types, panels, legend placement, fonts, axes, palette character, annotation devices, diagram style, quality, one good practice and one flaw); results in `corpus/vision.jsonl`.
- Copyright: the repository stores only derived numbers, types, colour hex codes, style labels and links. Images are cached outside the repository (`~/.cache/figstudio-corpus`) and never committed. No captions are stored (only a hash, a word count and the detected keywords).
- Limits stated in findings.md: citation count is a proxy for "famous", not for figure quality; caption-based typing has error; arXiv HTML exists only for papers that converted.

## 7. PPTX export and round trip

- Export: a matplotlib renderer writes DrawingML: rectangles, ellipses, rounded rectangles and straight lines as native preset shapes; other paths as custom geometry with stroke, fill, alpha, dash and caps; markers, ticks and grid lines as groups of native shapes; text as text boxes (font, size, colour, rotation, alignment), math text as text where possible and as outlines otherwise; images as pictures; clip rectangles applied to polylines. Matplotlib artist groups become PPTX groups named `Panel a`, `x-axis` › `tick labels`, `Line: <label>`, `Legend`, diagram nodes by key, etc.; One figure per slide, slide size = figure size.
- Manifest: `<name>.figstudio.json` stores the source script, preset, venue, size, output hashes, QA findings, and a fingerprint: SHA-256 of the slide's visible content (geometry, fills, strokes, text runs, images, z-order, rounded to 0.01 pt), so re-saving without edits does not count as a change.
- Sync: `figstudio sync <name>` compares fingerprints. Unchanged → keep the code-rendered PDF/SVG/PNG. Changed → render the slide back to PDF/SVG/PNG (LibreOffice if installed for full fidelity; otherwise the built-in renderer for our shape subset and common preset shapes) and report which elements changed, so the change can also be copied back into the plotting code.
- Merge: `save()` keeps the slide as drawn in `.figstudio/<name>.base.pptx`. When the slide was edited and the script draws something new, edits are found by comparing the edited slide with that reference and replayed on the new slide. Style, text formatting, moved annotations, deletions and additions are kept; positions of marks that encode data are not, and retyped text yields when the generated text changed. Anything not carried over is reported; the previous files are backed up.

## 8. QA gate

At the target print size: minimum font size (default 6 pt journals, 7 pt conferences, configurable), text overlaps between text artists, text clipped by the figure edge, total width vs the venue width, colour-blind separation (Machado 2009 simulation, minimum CIEDE2000 between series ≥ 10), grayscale separation, WCAG contrast for text ≥ 4.5:1, legend covering data, figure DPI for raster parts. Output: a table with PASS/WARN/FAIL; exit code 1 on FAIL.

## 9. Workflow in the skill

1. Intent: one sentence the reader must take away; audience and medium (paper/slide/poster); venue.
2. Type: chart-chooser table (comparison, trend, distribution, relationship, composition, uncertainty, flow/structure).
3. Style: preset from venue or requested look; palette from data semantics (categorical, sequential, diverging, highlight-one).
4. Draw: recipe or diagram API; direct labels over legends when possible; annotate the key takeaway.
5. QA: printed by `save()` and stored in the manifest; fix every FAIL and unjustified WARN, then look at the PNG.
6. Export: pdf + svg + png + pptx (+ pgf/tikz/table on request); show the PNG to the user.
7. Edit loop: user edits the PPTX; `figstudio sync`.

## 10. Packaging and repository

- Public GitHub repo `DuyDayy/paper-figure-studio`, MIT licence, containing a marketplace with one plugin `figure-studio`.
- Install: `/plugin marketplace add DuyDayy/paper-figure-studio` then `/plugin install figure-studio@paper-figure-studio`.
- Dependencies are installed on demand by `uv` (matplotlib, numpy, python-pptx, pillow, lxml); fallback instructions for pip.
- No project-specific or personal data in the repository.

## 11. Test plan

- Unit: PPTX writer produces valid files (re-open with python-pptx; shape and group counts match the artists); sync detects edits; QA catches seeded defects (tiny font, overlap, red/green pair).
- Examples: every recipe renders in every preset without QA FAIL.
- Merge: recoloured series, moved legend, retyped label, deleted grid, added shapes and a distorted bar, followed by new data.
- CI on Linux, macOS and Windows; every gallery slide is rendered by LibreOffice and compared with the PNG.
- Skill evals: three prompts (data chart for a conference, Nature-style multi-panel, method pipeline diagram with PPTX round trip).
