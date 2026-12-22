# Colour and typography

## Pick the palette type from the data

| Data | Palette | figstudio |
|---|---|---|
| Unordered groups (methods, classes) | categorical, ≤ 8 colours | `okabe-ito`, `tol-bright`, `tol-vibrant`, `tol-muted`; first six colours of `journal-safe`, `tableau-safe`, `dark2-safe` |
| Ours, its ablations and baselines | roles: navy, a navy ramp, soft hues | `palettes.roles("Ours", variants, baselines)`, palette `anchor` |
| One focus series against others | highlight: one saturated colour + greys (soft hues in the `anchor` presets) | `highlight="Ours"` in recipes, `palettes.highlight()` |
| Magnitude (0 → max) | sequential, perceptually uniform | `viridis`, `cividis`, `magma`, `Blues` |
| Signed deviation around a meaningful centre | diverging | `RdBu_r`, `PuOr`, `BrBG` with `center=0` |
| Paired/related groups (e.g. base vs. +ours per family) | paired light/dark | `brewer-paired` |
| Diagram fills | pastel tints with dark text | `diagram-pastel`, or `colors.tint(c, 0.85)` |

Never use `jet`, `rainbow` or `hsv` for data: they are not perceptually uniform and
invent edges (QA warns).

## Colour-vision safety

About 1 in 12 men and 1 in 200 women have a colour-vision deficiency. figstudio's QA
simulates deuteranopia, protanopia and tritanopia (Machado et al., 2009) and grayscale,
and measures the smallest CIEDE2000 difference between the data colours:

- ΔE ≥ 10: easy to tell apart; 5–10: weak; < 5: confusable.
- `figstudio palettes` lists every palette's scores; `figstudio palettes --check
  "#1f77b4" "#ff7f0e" ...` tests your own colours.
- The first six colours of every preset's palette score at least 8 under all three
  simulations (a test checks this). With more than six series, group or facet them, or use
  `palettes.hue_families`. The original `journal`, `tableau10` and `brewer-dark2` look
  similar but contain confusable pairs; use them only if a venue or co-author insists.
- Red vs. green is the classic failure; blue vs. orange/vermilion is the safe contrast.
- Always add a second channel when the distinction matters: markers, line styles,
  hatching, or direct labels.

## Meaningful colour

- One method, one colour, across the whole paper. "Ours" is navy `#0F4D92` in the house look,
  the only dark colour in the figure; baselines get calmer hues. In other presets use
  vermilion `#D55E00` or blue `#0072B2`.
- Use saturation for emphasis, not for decoration; keep backgrounds white.
- Semantic colours: red/orange for worse or negative, blue for better or positive (and
  explain it); keep that mapping consistent.
- Light fills (10–20% opacity) for uncertainty bands in the line's own colour.

## Text and contrast

- Text on fills must reach WCAG contrast ≥ 4.5:1 (≥ 3:1 for large text); `colors.text_on(bg)`
  picks black or white, and direct labels are darkened automatically until they reach 3:1.
- Coloured text (direct labels) uses the series colour, darkened for legibility.

## Typography

- One font family per figure, matching the paper (serif for Times/Libertine papers in CS)
  or a sans for journals (Arial/Helvetica). Use at most two sizes plus bold for panel
  letters.
- Sizes at print: journals 5–7 pt (Nature minimum 5 pt), CS proceedings 7–9 pt, slides
  ≥ 18 pt, posters ≥ 24 pt.
- Sentence case for axis labels ("Training steps (k)"), units in parentheses, no trailing
  periods. Use real minus signs (matplotlib does) and math italics only for variables.
- Numbers: same decimals within an axis or table column; thousands separators or k/M
  suffixes for large values; percentages either 0–100 with "%" in the label or 0–1, not mixed.
- Abbreviations in figures must also be defined in the caption.
