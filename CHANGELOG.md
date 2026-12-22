# Changelog

## 0.4.0 (unreleased)

- **`figstudio live fig2.pptx` shows the slide in VS Code or a browser and edits it there.**
  Drag labels, the legend and diagram boxes (glued arrows follow), retype text, change colours,
  line widths and fonts, delete, undo and redo. Every edit is written to the `.pptx` at once.
- The page follows the file: a save in PowerPoint shows up within a second, and with
  `--script make_fig2.py` the figure is redrawn whenever the script is saved.
- Marks that encode data can be restyled but not moved, as in the round trip.
- The page is served on this computer only (127.0.0.1) and needs the address with its key.
- **Illustrated method figures, as much as the venue bears.** `Diagram(illustrate="auto")` and
  `icon()` with 18 icons drawn as editable shapes: colour and pastel stages for ML conferences, grey
  line icons for IEEE and ACM, plain boxes for Nature, Science, Cell and PNAS. Off unless asked for;
  inspired by the examples of [AutoFigure-Edit](https://github.com/ResearAI/AutoFigure-Edit).
- In PowerPoint, the label of a box with a badge or a stack is now part of the box, also when it has
  several lines. A label retyped by hand under 0.3.0 is reported as `SKIPPED` on the next run.
- QA warns when a figure has more icons than its venue bears (`Q15-icons`).

## 0.3.0 (2026-12-22)

- **New optional look, `anchor`** (`anchor-journal` with smaller type): navy for the proposed
  method, soft hues for the rest, open axes, no grid. It is modelled on
  [figures4papers](https://github.com/ChenLiu-1996/figures4papers). The default stays `nature`,
  so existing scripts draw as before.
- `palettes.roles()` (ours, ablations, baselines), `recipes.metric_panels()` (one panel per
  metric) and `legend_row()` (one legend for all panels).
- **Diagrams**: `stages()` (equal regions per stage), `tokens()` (token strips), `key()`,
  `encoder` and `decoder` shapes, `mark="frozen"|"trained"` and `stack=` for repeated blocks.
- **`figstudio refs`** finds published method figures by title words, kind, venue and year, using the
  index of [Top-Conf Paper Figure Gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery).
  The search runs on your machine.
- `corpus/figure1-gallery/`: measurements of 600 method figures and a review of 96.
- QA warns about bars whose axis does not include zero (`Q14-baseline`).
- `corpus/figures4papers/`: measurements and style notes for its 50 figures.

## 0.2.0 (2026-12-22)

- **Manual edits survive new data.** Running the plotting script again now replays the edits
  made in PowerPoint (colours, text, moved labels and legends, deletions, added shapes) on
  the new figure. Marks that encode data always follow the new data; every edit that could
  not be carried over is reported. `save(on_edit="new")` keeps the 0.1 behaviour of writing
  `<name>.new.*`. Figures edited before this version have no reference slide yet, so they
  still get `<name>.new.*`.
- **Arrows in diagrams are glued connectors.** Move a box and its arrows follow. Each node
  is one shape that holds its own text. Curved arrows remain freeform shapes.
- **Safer default colours.** The `nature`, `science`, `icml`, `cvpr` and `seaborn-paper`
  presets use new palettes whose first six colours stay apart under simulated deuteranopia,
  protanopia and tritanopia. The old palettes are still available by name (`journal`,
  `tableau10`, `brewer-dark2`).
- **Same geometry in every format.** The automatic layout ran once per file, so axes could
  be about 1% narrower in the PNG than on the slide. It now runs once per save.
- **Automatic tests** on Linux, macOS and Windows, plus an image comparison of every gallery
  slide with LibreOffice.

## 0.1.0 (2026-12-22)

First public version.
