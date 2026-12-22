# Results tables

```python
import figstudio as fs
t = fs.Table(["Method", "Acc", "F1", "Latency (ms)"],
             [["BM25", 61.2, 58.0, 12], ["DPR", 68.4, 66.1, 35], ["Ours", 71.9, 70.2, 30]],
             better=[None, "max", "max", "min"], decimals=[0, 1, 1, 0],
             pm=None, caption="Retrieval results.", label="tab:main", highlight_rows=[2])
open("tables/main.tex", "w").write(t.to_latex())   # booktabs
t.to_pptx("tables/main.pptx")                       # native, editable PowerPoint table
print(t.to_markdown())
```

CLI: `figstudio table results.csv --better -,max,max,min --decimals 1 --caption "..."`.

## Conventions

- booktabs: `\toprule`, `\midrule`, `\bottomrule`; no vertical rules; no double rules.
- Header states the direction of better (↑/↓) and units.
- Best value per column in bold, second best underlined (ties all marked); computed after
  rounding to the displayed decimals so the marks match what readers see.
- Same decimals within a column; right-align numbers; uncertainty as a small `±` value
  (`pm=` matrix) or in a separate column.
- Group columns with spanning headers and `\cmidrule` (`groups=[("", 1), ("Dev", 2), ("Test", 2)]`).
- Separate blocks of rows (baselines / ours / ablations) with `midrules=[row_index]`.
- Highlight the proposed method's row lightly (`highlight_rows`) — needs `\usepackage[table]{xcolor}`.
- Caption above the table (most styles), stating the dataset, metric and what bold means.
- Tables for exact numbers, figures for patterns: if the reader must compare a trend,
  draw it.
