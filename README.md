# Paper Figure Studio

[![tests](https://github.com/DuyDayy/paper-figure-studio/actions/workflows/test.yml/badge.svg)](https://github.com/DuyDayy/paper-figure-studio/actions/workflows/test.yml)

A [Claude Code](https://claude.com/claude-code) plugin that draws publication-quality figures
for papers in any field, checks them, and gives you a PowerPoint copy you can edit by hand
and sync back into the PDF.

![Gallery](docs/gallery/overview.png)

## Install

In Claude Code:

```
/plugin marketplace add DuyDayy/paper-figure-studio
/plugin install figure-studio@paper-figure-studio
```

You also need [`uv`](https://docs.astral.sh/uv/) (it fetches the Python packages on first
use), or Python 3.10+ with `matplotlib numpy python-pptx pillow lxml`. Optional: LaTeX for
pgfplots output, LibreOffice for redrawing edited slides.

Then ask in plain words, in any language:

> Plot these results for our NeurIPS paper. Our method should stand out.

> Draw the pipeline figure for Section 3 and give me a PowerPoint version.

> I moved some labels in fig2.pptx. Update the PDF.

> Show me fig2 live so I can adjust it myself.

## What it does

- **Picks a chart for the message.** A chooser maps "what should the reader see?" and the
  shape of the data to a chart type, with field conventions (forest plots, volcano plots,
  survival curves, Pareto fronts, image grids and so on).
- **Draws at the final size.** Column widths for Nature, Science, Cell, IEEE, ACM, NeurIPS,
  ICML, ACL, CVPR, LNCS and others, plus slides and A0 posters. 16 style presets set fonts,
  strokes, grid and palette. Ask for `anchor` to get navy for your method and soft hues for
  the rest.
- **Draws method figures.** Stages, encoders, token strips, repeated blocks, frozen and trained
  marks and a key. `figstudio refs` finds published method figures to look at first; the
  search runs on your machine, so your unpublished idea is not sent anywhere.
- **Illustrates with restraint.** `illustrate="auto"` adds icon cards and pastel stages where the
  venue suits them: in colour for ML conferences, in grey for IEEE and ACM, not at all for Nature.
  [One script, three venues](docs/gallery/illustrated_levels.png).
- **Checks the result.** Every save runs a QA pass: font size at print size, overlapping or
  clipped text, width against the venue, colour separation under three kinds of colour
  blindness and in grayscale, text contrast, rainbow colour maps, and more.
- **Exports** PDF, SVG, PNG (600 dpi) and PPTX. On request also pgfplots/TikZ, PGF, and
  booktabs tables with an editable PowerPoint table.

## Editing in PowerPoint

The slide has the exact size of the figure. Bars, boxes, points, lines and text are native,
named shapes in groups (`Panel a`, `x-axis`, `Line: Ours`, `Legend`), so you can restyle them
one by one as you would in Illustrator or Figma.

```bash
figstudio status fig2.pptx   # was it edited, and which shapes changed?
figstudio sync   fig2.pptx   # bring pdf/png/svg up to date
figstudio live   fig2.pptx   # show it next to your editor and edit it there
```

- Slide not edited: the original PDF, PNG and SVG stay byte for byte the same.
- Slide edited: the files are redrawn from the slide and the old ones go to
  `.figstudio-history/`.
- New data: run the plotting script again and your edits are replayed on the new figure.
  Colours, text, moved labels and legends, deletions and added shapes are kept. Bars, points
  and curves always follow the new data, and the report lists any edit it could not keep.
- In diagrams, arrows are glued to the boxes: move a box and its arrows follow.

### Live view

`figstudio live` prints a local address. Open it in a VS Code tab (Cmd/Ctrl+Shift+P, "Simple
Browser: Show") or in any browser.

![Live view](docs/live.png)

- **Edit on the page.** Drag labels, the legend or diagram boxes, double-click text to retype it,
  change colours, line widths and fonts, undo. Each edit is saved to the `.pptx` at once;
  "Update PDF, PNG, SVG" redraws the other files.
- **Or edit in PowerPoint.** The page follows every save there. While PowerPoint has the file
  open, the page does not edit it, so the two cannot overwrite each other.
- **Or edit the code.** `figstudio live fig2.pptx --script make_fig2.py` runs the script whenever
  you save it and shows the new figure with your manual edits replayed.

Bars, points and curves can be restyled but not moved, because their position is the data. The
page is served on your computer only.

Keep the small `.figstudio/` folder next to your figures (and commit it with them). It holds
the slide as the script drew it, which is what tells your edits apart from new data.

`figstudio` is available inside Claude Code while the plugin is enabled. Elsewhere, call
`plugins/figure-studio/bin/figstudio` from a clone of this repository.

## Using the library directly

```python
import figstudio as fs
from figstudio import recipes as R

fig, ax = fs.figure(preset="neurips", span="single", aspect=0.6)
R.lines(ax, steps, {"Ours": ours, "PPO": ppo}, err={"Ours": ours_sd, "PPO": ppo_sd},
        highlight="Ours", xlabel="Training steps (k)", ylabel="Win rate")
fs.save(fig, "figures/fig2")
```

Run it with `figstudio run script.py`. [`examples/gallery.py`](plugins/figure-studio/examples/gallery.py)
has a working example of most recipes. All data in the gallery are made up.

## Where the style rules come from

[`corpus/`](corpus/) holds a small study of 201 highly cited open-access papers from 2023 to
2025 (1,014 figures; 144 of them were also reviewed one by one by AI models). It covers figure types,
panel layout, aspect ratios and colour use by field, and it is where the `learned:*`
palettes come from. The repository stores statistics and links only, no images and no
captions. The [findings](corpus/findings.md) are descriptive: citation counts say a paper is
well known, not that its figures are good, and medicine (17 papers) and the social sciences
(5) are thinly covered. Established guidance (Okabe-Ito, Paul Tol, ColorBrewer, viridis)
takes precedence where the two disagree.

The optional `anchor` look is modelled on
[figures4papers](https://github.com/ChenLiu-1996/figures4papers) by Chen Liu (scripts and figures
under CC BY-NC 4.0). This repository contains none of its code, images or data, only
[measurements and notes](corpus/figures4papers/findings.md); the plotting code and the final
colours are our own.

`figstudio refs` uses the index of the
[Top-Conf Paper Figure Gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery) (code
under MIT; the figures belong to the authors and publishers of the papers). The index and the
images you ask for are downloaded from there and are not part of this repository. Our
[measurements of 600 of those figures](corpus/figure1-gallery/findings.md) guided the diagram engine.

## Limits

- Exported slides were checked in LibreOffice 26.8 on macOS. **They have not been opened in
  Microsoft PowerPoint, Keynote or Google Slides yet**; please open an issue if something
  looks wrong there.
- The macOS Finder preview (Quick Look) omits some grouped curves and does not rotate text.
  The file itself is complete.
- The built-in renderer used by `sync` when LibreOffice is absent supports the shapes this
  plugin writes and common hand-added ones, not shadows, 3-D or SmartArt.
- Not every palette is safe for colour-blind readers at full length. `figstudio palettes`
  prints the scores, and QA warns about the colours a figure really uses.
- The tests run on Linux, macOS and Windows. The launcher is a bash script, so Windows needs
  Git Bash or WSL.
- Edits are matched by shape name and position. If a script renames its series or changes
  the panel layout, some edits cannot be placed; they are listed, and the previous files
  are in `.figstudio-history/`.
- Curved diagram arrows are freeform shapes and do not follow a box that is moved.

## Development

```bash
plugins/figure-studio/bin/figstudio run plugins/figure-studio/tests/run_tests.py
plugins/figure-studio/bin/figstudio run plugins/figure-studio/examples/gallery.py out/
# needs LibreOffice and poppler: does every slide look like the figure matplotlib drew?
plugins/figure-studio/bin/figstudio run plugins/figure-studio/tests/compare_libreoffice.py out/
```

Changes are listed in the [changelog](CHANGELOG.md).

Skill test cases are in `plugins/figure-studio/skills/figure-studio/evals/` and can be run with
`claude plugin eval` (their input data are synthetic). The design is described in
[SPEC.md](SPEC.md).

## License

[MIT](LICENSE)
