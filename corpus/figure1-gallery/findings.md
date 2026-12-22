# Method figures at ML conferences

What recent "Figure 1"s look like, measured on the
[Top-Conf Paper Figure Gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery):
5,595 overview, framework, pipeline and teaser figures from ICLR, ICML, NeurIPS, CVPR, ACL and
AAAI papers (2023-2027). Accessed 2026-12-22.

- `measure.py` draws a random sample of 600 figures (100 per kind, fixed seed) and measures
  size and colour -> `pixels.jsonl`.
- 96 of them (16 per kind) were also reviewed one by one -> `labels.jsonl`.

The figures belong to the authors and publishers of the papers. None is stored here, only
measurements, our labels and links to the papers.

## Size and colour

| | 10% | median | 90% |
|---|---|---|---|
| Width / height, 600 sampled | 1.6 | 2.25 | 3.35 |
| White share of the area | 0.16 | 0.56 | 0.77 |
| Pastel share | 0.03 | 0.14 | 0.48 |
| Strongly saturated share | 0.00 | 0.03 | 0.10 |
| Hues that cover 1% or more (of 12) | 1 | 4 | 6 |

In the whole gallery 4,029 of 5,595 figures (72%) are between 1.6 and 3 times as wide as high.
At a text width of 5.5 to 7 inches that means 2 to 4 inches high.

## Elements, 96 reviewed figures

| Element | Figures |
|---|---|
| Headings for stages or panels | 82 |
| Regions around stages | 71: tinted 46, dashed 14, outlined 11 |
| Real pictures or data thumbnails | 51 |
| Main flow left to right / top to bottom / mixed / none | 47 / 10 / 25 / 14 |
| Icons | 42 |
| Numbered or lettered stages | 32 |
| Key for colours, arrows or symbols | 25 |
| Two or more variants side by side (old and new, training and inference) | 24 |
| Marks for frozen and trained parts (snowflake, flame, padlock or a colour key) | 23 |

## What the better figures share

Ratings from 1 to 5, given by one AI reviewer: a judgement, not a measurement.

- **Less in them.** 44 of the 57 figures of low or medium density were rated 4 or 5, against 9 of the
  39 dense ones.
- **One direction.** 36 of the 57 figures with a single flow were rated 4 or 5, against 12 of the
  25 with mixed flow.
- **Icons made little difference**: 26 of 42 with icons and 27 of 54 without were rated 4 or 5.
- **Few hues, used as a code**: a median of 3 hues in figures rated 4 or 5, and 5 in those rated 1 or 2.

Common faults: text of several sizes, some unreadable at column width; paragraphs inside
boxes; labels running over box edges; fire and ice marks with no key; arrows that cross.

## Limits

- The gallery is curated. Its 2026 and 2027 entries were picked for visual quality and for
  converting well to PowerPoint, so this is not how the average paper looks.
- The sample has equal numbers per kind; the gallery does not (framework 1,887, taxonomy 248).
- The kinds are the gallery's own labels. Some images are cropped, which affects a few of them.
- Six machine learning venues only. Other fields draw differently.
