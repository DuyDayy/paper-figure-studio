# Features of the figures in figures4papers

Source: [ChenLiu-1996/figures4papers](https://github.com/ChenLiu-1996/figures4papers), commit
`daa2833` (22 November 2026), by Chen Liu, licensed CC BY-NC 4.0. All 50 PNG figures were studied:
40 drawn by scripts in the repository and 10 composites assembled partly by hand.

This folder holds measurements and short style notes only, no code, images or data from the
source. `labels.jsonl` is a visual review, one record per figure, by a single AI model;
`extract.py` adds settings parsed from the scripts (which are never run) and pixel statistics
and writes `features.jsonl`.

```bash
git clone https://github.com/ChenLiu-1996/figures4papers /some/empty/folder
uv run corpus/figures4papers/extract.py /some/empty/folder
```

## Settings in the scripts (40 figures)

| Feature | Value |
|---|---|
| Axes | top and right spines off in the 33 plots that set a style; no grid in any of the 50 figures |
| Font | Helvetica or Arial; base 24 pt in 17 figures, 15–18 pt in 16, matplotlib's default in 7 |
| Spine width | 3 pt in 17 figures, 2 pt in 15, 1.5 pt in 1 |
| Export | 300 dpi in 35, 600 dpi in 4, 100 dpi in 1 |
| Shape | median width-to-height ratio 3.0 over all 50; 29 are 3:1 or wider |
| Commonest colours | navy `#0F4D92`, green `#8BCF8B`, blue `#3775BA`, greens `#AADCA9` `#DDF3DE`, pinks `#E9A6A1` `#F6CFCB` |

## Visual review (50 figures)

| Feature | Count |
|---|---|
| Colour use | by role 23, one highlighted series 18, annotation 3, bold "ours" 3, none 3 |
| Legend | outside the data 25, inside 12, none 9, colour bar only 3, direct labels 1 |
| Devices | arrows 23, printed values 14, reference lines 14, callouts 9, math 8, icons 5 |
| Panel letters | bold lowercase on 8 composites, none elsewhere |
| Rating (1–5, one reviewer) | 5: 10, 4: 24, 3: 15, 2: 1 |

## What makes the look

1. **One dark blue for the proposed method**, always last in the group. Baselines are pale or
   muted, so the eye finds the result without a label.
2. **Hue is a family, lightness is a member.** Sizes of one model share a green ramp, versions of
   one competitor share a pink ramp.
3. **Ablations are the same blue at lower strength**, darkening towards the full method.
4. **A second channel for a second question**: hatch and black edges for before/after or outcome,
   with a legend of its own.
5. **One panel per metric**, the same method order everywhere, an arrow in the title for the
   better direction, no method names on the x axis, and one legend for all panels.
6. **Reference lines** for the floor (zero-shot) and the ceiling (specialist).
7. **Faint individual runs behind a thick mean**, or a line that fades in along training.
8. **A table drawn as a heatmap**: hue for the objective, depth for quality, last row for the gain.
9. **Schematics**: rounded pastel boxes with black edges, one pastel per input carried from box to
   arrow to vector, trapezoid encoders, snowflake and flame for frozen and trained, tinted zoom
   wedges, brick red only for the finding.
10. **Same base picture twice** to contrast two ideas; coloured words match the coloured arrows.

## What not to copy

- **Text size.** Canvases are up to 96 in wide. If a figure is placed 7 in wide, the smallest text
  has a median of 4.7 pt, and it is below 5 pt in 21 of 33 plots. The composites may use other
  scales, so this is an estimate of print size, not a measurement of the published papers.
- **Cut bar axes.** 6 of the 24 figures with bars start above zero (AUROC from 0.5, 0.68 or 0.75);
  7 more have a rank panel that starts at 1; 1 has bars on a log axis.
- **Colour vision.** Smallest CIEDE2000 between any two colours of a set (10 or more is easy):

| Set | Normal | Deuteranopia | Protanopia | Tritanopia |
|---|---|---|---|---|
| suggested default, 6 colours | 23.9 | 9.2 | 6.8 | 12.5 |
| seven models in three families | 5.9 | 4.0 | 5.4 | 5.6 |
| ours and two rivals | 47.7 | 6.9 | 16.9 | 39.3 |
| five pastels and navy | 13.6 | 2.8 | 3.6 | 5.8 |
| three strengths of navy | 16.9 | 17.6 | 16.0 | 17.3 |
| `anchor` in this plugin, first 6 | 20.5 | 11.3 | 11.0 | 10.0 |

- Values printed in a row far above the bars, one legend repeated in three panels, and a twin
  axis with two series of the same name.

## Limits

One author's style, mostly machine learning for biology and medicine, bar charts and learning
curves. The review was done by one AI model from reduced images. Nothing here shows that readers
or reviewers prefer the look; giving it priority is a choice of the plugin's owner.
