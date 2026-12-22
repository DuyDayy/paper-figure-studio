# Presets and venues

`figstudio presets` and `figstudio venues` print the live tables.

## Venue widths

Widths marked *measured* were read from the LaTeX class (`\columnwidth`, `\textwidth`)
with TeX Live 2026; the others come from author guidelines. Re-check the current
guidelines before submission.

| Venue key | Single | Wide | Source |
|---|---|---|---|
| `acm-sigconf` | 3.34 in | 7.01 in | acmart sigconf, measured |
| `acm-small` | 5.48 in | 5.48 in | acmart acmsmall (journals, ISSTA, OOPSLA), measured |
| `acm-large` | 6.26 in | 6.26 in | acmart acmlarge, measured |
| `ieee` | 3.49 in | 7.14 in | IEEEtran, measured |
| `lncs` | 4.80 in | 4.80 in | Springer LNCS, measured |
| `article-2col` | 3.18 in | 6.49 in | LaTeX article twocolumn, measured |
| `neurips` / `iclr` | 5.5 in | 5.5 in | one-column style files |
| `icml` | 3.25 in | 6.75 in | ICML style |
| `acl` | 3.03 in | 6.30 in | ACL style |
| `cvpr` | 3.25 in | 6.88 in | CVPR style |
| `nature` | 89 mm | 183 mm | Nature |
| `science` | 55 mm | 183 mm | Science |
| `cell` | 85 mm | 174 mm | Cell Press |
| `pnas` | 87 mm | 178 mm | PNAS |
| `elsevier` | 90 mm | 190 mm | Elsevier |
| `plos` | 5.2 in | 7.5 in | PLOS |
| `slide-16x9` | 13.33 in | — | PowerPoint 16:9 |
| `poster-a0` | 33.1 in | — | A0 portrait |

`span` accepts `"single"`, `"wide"`, `"1.5"` (1.5 columns) or a fraction of the wide width
(`0.48` for two figures side by side). Height comes from `aspect` (height/width) or
`height=` in inches. Typical aspects: 0.6–0.75 single-panel, 0.3–0.4 for a row of panels.

## Presets

`anchor` is the default and the first choice. A venue name is not a reason to switch: combine
`venue="icml"` with the default look. Switch when the user asks, when the paper already has
figures in another style, or when the venue's written rules demand it.

| Preset | Look | Use for |
|---|---|---|
| **`anchor`** (default) | Arial/Helvetica 8 pt, open axes, 0.9 pt axes, 1.6 pt lines, no grid, navy for ours and soft hues for the rest | every paper, unless a reason above applies |
| **`anchor-journal`** (default for Nature, Science, Cell, PNAS) | the same at 7 pt with thinner strokes | journals that cap type at 7 pt |
| `nature`, `science`, `cell` | Arial/Helvetica 7 pt, 0.5 pt axes, left/bottom spines, no grid, frameless legend | life sciences, medicine, general-science journals |
| `ieee` | Times 8 pt, boxed axes, light grid, framed legend | IEEE conferences and transactions |
| `acm` | Libertine (falls back to Times) 8 pt, open axes, light y grid | ACM venues (SIGCONF, acmsmall) |
| `neurips`, `icml`, `acl`, `cvpr` | Times 8 pt, open axes, light grid | ML/NLP/CV proceedings |
| `minimal` | sans, no spines, highlight palette | teasers, explanatory figures, blogs |
| `seaborn-paper` | grey panel, white grid | exploratory or internal reports |
| `slide`, `dark-slide` | 18 pt sans, thick lines | talks |
| `poster` | 28 pt sans, very thick lines | posters |

Fonts: figures should match the paper's body font family or use a clean sans (journals
ask for Arial/Helvetica). Text is saved as real text (PDF Type 42, SVG text) so it stays
editable. Prefer TrueType fonts; on macOS figstudio avoids the `.ttc` Helvetica/Times
collections, which break embedding. For a figure typeset by LaTeX in the document font,
save with `pgf=True` (needs a LaTeX installation) or `tikz=True` (native pgfplots).

## Fitting a figure in LaTeX

```latex
\begin{figure}[t]
  \centering
  \includegraphics{figures/fig2.pdf}   % no width=: it is already the right size
  \caption{...}\label{fig:main}
\end{figure}
```

Use `figure*` for `span="wide"` in two-column classes. If a figure must shrink, regenerate
it at the new size instead of scaling, so text stays the same size as in other figures.
