# Editing figures in PowerPoint and syncing back

## What `save()` writes

`fs.save(fig, "figures/fig2")` writes:

| File | What |
|---|---|
| `fig2.pdf` | vector figure for LaTeX (fonts embedded as TrueType, text selectable) |
| `fig2.png` | 600 dpi raster (Word, web, review systems) |
| `fig2.svg` | vector with real text (Illustrator, Inkscape, Figma) |
| `fig2.pptx` | one slide at the figure's exact size, every element a native shape |
| `fig2.figstudio.json` | manifest: slide fingerprint, output hashes, QA result, source script |
| `.figstudio/fig2.base.pptx` | the slide as the script drew it; needed to tell manual edits from new data, so keep and commit it |
| `fig2.tex` / `fig2.pgf` | only with `tikz=True` / `pgf=True` |

## What the PowerPoint slide contains

- Bars, boxes, circles, rounded boxes and straight lines → native PowerPoint shapes
  (rectangle, ellipse, rounded rectangle, connector), so handles and resizing work as usual.
- Curves, bands and other outlines → freeform shapes (recolourable; dashes, hatches and
  transparency kept). Edit their points with Edit Points.
- Markers, ticks and grid lines → a group with one native shape per item, up to 200 items;
  above that, or for unusual marker shapes, one compound freeform.
- Text → text boxes in the original font and size (math such as `$\alpha^2$` becomes
  Unicode with real superscripts/subscripts).
- Heatmaps and images → pictures; very dense scatter plots or meshes (> 4000 items) are
  rasterized automatically so the slide stays responsive.
- Groups follow the figure's structure and carry names: `Panel a` › `x-axis` ›
  `tick labels`, `Line: Ours`, `Legend`, `Bar: +SFT [2]`, diagram nodes by key. Use the
  Selection Pane (Home › Arrange › Selection Pane) to find them.

## Round trip

```bash
figstudio status figures/fig2.pptx   # unchanged | edited (+ which shapes)
figstudio sync figures/fig2.pptx     # apply edits to pdf/png/svg
```

- The fingerprint covers only what is visible (geometry, colours, line styles, text and
  its formatting, images, z-order), so opening and re-saving the file without edits is not
  a change, and the original PDF/PNG/SVG stay byte-identical.
- When the slide changed, the previous outputs are copied to `.figstudio-history/` and new
  ones are drawn from the slide: by LibreOffice for the PDF if it is installed, otherwise
  by figstudio's built-in renderer (all outputs). The manifest records the changed shapes
  and marks the figure as hand-edited.
- `.tex`/`.pgf` exports are not regenerated from slides; the manifest lists them as stale.

## Live view

```bash
figstudio live figures/fig2.pptx [more.pptx ...] [--script make_fig2.py] [--watch data.csv] [--open]
```

Prints an address such as `http://127.0.0.1:8765/?t=...`. The page shows the slide as the
built-in renderer draws it and saves every edit to the `.pptx`.

| On the page | Effect |
|---|---|
| click, Shift-click, double-click | pick a unit (diagram box, legend, label), add to the selection, pick one part of a group |
| drag, arrow keys (Shift: 5 pt) | move; boxes line up with each other (Alt: off), Shift keeps the direction |
| panel on the right | text, fill, line and text colour, line width, font size, bold, italic, delete |
| "Change this colour everywhere" | recolours the marks, the legend entry and labels of a series together (white, grey and black: only the marks of that series) |
| Ctrl/Cmd+Z, Shift+Ctrl/Cmd+Z, Esc | undo, redo, select the enclosing group |
| Update PDF, PNG, SVG | same as `figstudio sync` |

- Bars, points, curves and axes cannot be moved, because their position is the data; restyle
  them here or change the script. Arrows follow the boxes they are glued to.
- The first edit copies the slide to `.figstudio-history/`. Undo covers the edits made on the
  page and is cleared when another program saves the file.
- While PowerPoint or LibreOffice has the file open, the page only follows it. PowerPoint does
  not reload a file that changed on disk, so close it there before editing on the page.
- With `--script`, saving the script or a `--watch` file runs the script again; manual edits are
  replayed as described below, and errors and `SKIPPED` edits are shown on the page.
- The server listens on 127.0.0.1 only and refuses requests without the key in the address.
  It stops with Ctrl+C or after 30 minutes without a viewer (`--idle`).

## When the data change after manual edits

Run the figure script again. `save()` compares three slides (the one the script drew last
time, the edited one, and the new one), replays the edits on the new slide and draws
PDF/PNG/SVG from the result. The replaced files go to `.figstudio-history/`.

| Edit | On the new figure |
|---|---|
| fill, line colour, width, dash, transparency; font, size, bold, italic | kept; new members of a series edited as a whole get the same style |
| retyped text | kept, unless the script now writes a different text there (a changed number is never hidden behind an old one) |
| moved text, legend, diagram box | kept |
| moved or resized bar, point, curve | dropped when the data changed: its position is the data |
| deleted shapes, added shapes and pictures | kept |

The report prints one line per edit, `kept` or `SKIPPED` with the reason. Tell the user about
the skipped ones. Added shapes keep their place on the slide, so an arrow pointing at a bar
may need a nudge after the bar has moved: look at the new PNG.

- Same data as before: nothing is redrawn and the files stay as they are.
- `save(..., on_edit="new")` writes `fig2.new.*` and leaves the edited files alone. This also
  happens when `.figstudio/` is missing (figures edited under version 0.1).
- `save(..., force=True)` discards the edits.

## Editing tips

- Change colours, fonts, line widths, text, positions; add arrows, callouts or icons —
  all are carried back. Keep the slide size unchanged.
- Ungrouping is fine; grouping changes nothing visible. Keep the shape names, though: they
  are how edits find their shape again when the data change.
- Diagram arrows are connectors glued to the boxes, so they follow when a box is moved
  (except `style="curve"`, which PowerPoint connectors cannot reproduce).
- Keynote and Google Slides re-save files more aggressively; their output may count as an
  edit even when nothing changed. The redraw is then nearly identical to the original.
- macOS Quick Look (the Finder preview) leaves out freeforms that sit inside a group and
  does not rotate text, so curves can be missing in the preview while they are present in
  the file. Judge the slide in PowerPoint or LibreOffice, not in the Finder preview.
- Figures under 1 inch high or wide sit in the top-left corner of a 1-inch slide, the
  smallest PowerPoint allows; the redraw crops back to the figure size.
- The built-in renderer handles shapes figstudio writes plus common hand-added shapes
  (rectangles, rounded rectangles, ellipses, arrows, connectors with arrowheads, text
  boxes, pictures, tables, theme colours). Exotic effects (shadows, glow, 3-D, gradients
  beyond the first stop, SmartArt) are ignored or simplified; install LibreOffice for a
  higher-fidelity PDF in those cases.
