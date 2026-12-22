# Style notes on AutoFigure-Edit

Source: [ResearAI/AutoFigure-Edit](https://github.com/ResearAI/AutoFigure-Edit) (MIT licence;
[paper](https://arxiv.org/abs/2603.06674)), accessed 2026-12-22. The tool has an image model draw a method
figure and rebuilds it as SVG. We looked at the nine examples in its README (three papers, each in
three reference styles) and at the instructions that steer the style.

Only these notes are stored here: no code, images or icons from the source. figstudio's icons were
drawn for this project, and figstudio is not affiliated with AutoFigure-Edit.

## What the examples share

| | Style 1 | Style 2 | Style 3 |
|---|---|---|---|
| Regions | pastel blue, green, lavender; dashed or thin navy border | light grey boxes with darker title bars | pastel blue, green, rose; title on a tab over the border |
| Icons | outlined, flat, many colours, a robot mascot | pixel art characters | outlined robots with speech bubbles |
| Arrows | wide grey block arrows | thin black, some dashed | in the colour of the region |
| Type | condensed, bold headings, coloured step numbers | condensed sans | condensed, capitals in tabs |

Measured on the nine drawings: white covers 22 to 66% of the area, and strongly saturated colour
1% or less. The colour impression comes from large pale areas, not from strong colours.

## What we took

- One pale colour per stage, white cards on it, near-black outlines.
- An icon above a short label for things a reader can picture.
- Wide, grey arrows for the flow.

## What we left out, and why

- Mascots, pixel art and speech bubbles: they draw the eye without saying anything about the method.
- Three or more icons per step. The densest examples hold more than 20 icons, and their small labels
  would fall below 5 pt at a text width of 5.5 inches.
- Icons in many colours: here an icon takes the colour of its stage.
- The same look for every venue. See the table of levels in the plugin's `references/diagrams.md`.

These are the notes of one AI reviewer. We have not tested whether readers prefer the result.
