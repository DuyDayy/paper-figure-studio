# Posters and slides

The same data script can produce the paper figure and the talk/poster version: only the
preset and size change.

```python
for preset, venue, span, name in [("neurips", "neurips", "single", "fig2"),
                                  ("slide", "slide-16x9", 0.55, "fig2_slide"),
                                  ("poster", "poster-a0", 0.30, "fig2_poster")]:
    fig, ax = fs.figure(preset=preset, venue=venue, span=span, aspect=0.62)
    R.lines(ax, steps, curves, highlight="Ours", xlabel="Steps", ylabel="Win rate")
    fs.save(fig, f"figures/{name}")
fs.slides([...figures...], "talk_figures.pptx")    # several figures, one editable slide each
```

## Slides

- One message per slide; the slide title states it ("RL helps most on math").
- 18 pt minimum text, 2.5 pt lines, 8 pt markers (preset `slide`); dark rooms: `dark-slide`.
- Fewer series than in the paper: highlight "ours" and one strong baseline, grey the rest.
- Build complex figures in steps: save variants with series greyed out and put them on
  consecutive slides.
- Direct labels instead of legends; no tiny tick labels; remove gridlines.
- The PowerPoint copy of each figure is native shapes, so it can be animated, recoloured
  or annotated directly in the deck.

## Posters

- Readable from 2 m: body text ≥ 24 pt, figure text ≥ 24–28 pt (preset `poster`),
  titles 72–100 pt.
- Layout in 2–4 columns; a figure spans one column (`span≈0.3` of A0 width) or two.
- Lead with the main result figure near the top; method diagram second; details last.
- Same colours as the paper so readers recognise the figures.
- Export PDF for printing; PPTX if the poster is assembled in PowerPoint.
