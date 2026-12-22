# Corpus study

A reproducible look at how recent, highly cited papers across fields draw their figures.
The results set figstudio's defaults and the guidance in
`plugins/figure-studio/skills/figure-studio/references/corpus-findings.md`.

## Pipeline

```bash
uv run corpus/collect.py      # select papers, fetch figures into ~/.cache/figstudio-corpus, measure them
uv run corpus/analyze.py      # aggregate -> corpus/findings.md and lib/figstudio/palettes_learned.json
```

1. **Selection** (`collect.py`): OpenAlex works published 2023–2025, sorted by citation
   count, in 24 strata (computing subfields, physics, mathematics, statistics, economics on
   arXiv; medicine, life sciences, psychology, chemistry, materials, environment and earth
   sciences in PubMed Central open access). About 200 papers with at least one parsable
   figure; at most 8 figures per paper.
2. **Figures**: arXiv HTML (`<figure>`, `<figcaption>`, image) and the PMC Open Data S3
   bucket (JATS XML `<fig>`, media files and licence code).
3. **Measurements** per figure: caption keywords → figure type, panel count, aspect ratio,
   Figure-1 teaser heuristics; pixel statistics on a 1000 px copy (white/gray/coloured
   share, hue families, saturation, dominant colours by k-means in CIELAB).
4. **Visual review** (`vision.jsonl`): a stratified sample of ~150 figures was reviewed one
   image at a time by Claude subagents that recorded style features only — chart types,
   panel count and labels, legend placement, font family, axes and grid style, palette
   character, emphasis, annotation devices, diagram style, a 1–5 quality rating, one good
   practice and one flaw (≤ 15 words each). Instructions: `vision_prompt.md`.
5. **Aggregation** (`analyze.py`): tables per field family and colour-vision-checked
   learned palettes.

A second, smaller study covers the 50 figures of one public repository. It is the source of the
optional `anchor` look: [`figures4papers/`](figures4papers/findings.md).

A third study measures 600 method figures ("Figure 1"s) from six ML conferences and guides the
diagram engine: [`figure1-gallery/`](figure1-gallery/findings.md).

Short notes on the examples of AutoFigure-Edit, the starting point of the illustrated look:
[`autofigure-edit/`](autofigure-edit/findings.md).

## What is stored

| File | Content |
|---|---|
| `papers.jsonl` | OpenAlex id, URL, title, year, citation count, stratum, number of figures analysed |
| `figures.jsonl` | per-figure measurements; caption only as a SHA-1 prefix and word count; licence code when known |
| `vision.jsonl` | per-figure style labels from the visual review |
| `findings.md` | aggregated statistics |

No figure images and no caption text are stored or redistributed. Images live only in
the local cache (`FIGSTUDIO_CACHE`, default `~/.cache/figstudio-corpus`) while analysing.

## Limits

- Citation count measures attention, not figure quality; the visual review's quality
  scores show the spread.
- Caption-keyword typing misses many figures (captions often say "Results on X"); the
  visual review is the better source for chart-type frequencies.
- arXiv HTML exists only for papers whose LaTeX converted; PMC covers only open-access
  articles. Life-science and economics strata are small.
- Pixel statistics are affected by anti-aliasing, photographs and JPEG artefacts;
  dominant colours of pastel fills are washed out, which is why learned palettes are
  normalised to print-friendly lightness.
- Model reviewers can misjudge small details (exact font, size relative to body text).
