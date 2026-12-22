You are helping build an open-source figure-making tool for scientific papers. Your job: look at
published research figures (images in a local cache) and extract STYLE FEATURES only.

Input list (tab-separated: image path, key, figure number, field stratum): {LIST}
Write your results to: {OUT_JSONL}  (one JSON object per line, one line per image)
Then write a short field summary to: {OUT_MD}

For each image, open it with the Read tool and record this JSON (keys exactly):
{"key": "...", "stratum": "...",
 "chart_types": [...],        // from: line, bar, grouped-bar, stacked-bar, horizontal-bar, scatter, bubble, box, violin, strip, histogram, density, ecdf, heatmap, confusion-matrix, matrix-of-plots, pie, donut, radar, area, errorbar-dots, forest, kaplan-meier, volcano, roc-pr, tsne-umap, map, network, tree, pipeline-diagram, architecture-diagram, flowchart, conceptual-illustration, timeline, qualitative-examples, image-grid, microscopy, photo, molecular-structure, screenshot, table-as-figure, equation-or-text, other
 "n_panels": int, "panel_labels": "none|lowercase-bold|uppercase-bold|parenthesized|other",
 "legend": "none|inside|outside-top|outside-right|outside-other|direct-labels|colorbar-only",
 "font": "sans|serif|mixed|unclear", "text_size_vs_body": "smaller|similar|larger|unclear",
 "axes_style": "box|left-bottom|none|grid-panel|na", "gridlines": "none|light|heavy|na",
 "background": "white|light-gray|colored|dark",
 "n_categorical_colors": int, "colormap": "none|sequential|diverging|rainbow|categorical-fills",
 "palette_feel": "short phrase, e.g. 'muted blue/orange', 'tableau default', 'pastel diagram fills', 'grayscale'",
 "emphasis": "none|highlight-one-series|bold-ours|annotations|color-coded-roles",
 "annotations": [ ... ],      // from: value-labels, arrows, callouts, significance-stars, reference-line, shaded-region, inset, zoom-box, scale-bar, numbered-steps, icons, math-notation
 "diagram_style": "na or short phrase: box shape, fills, icons, arrow style, color by role",
 "quality": 1-5,              // 5 = exemplary clarity and polish at print size
 "good": "<= 15 words: the most reusable good practice in this figure",
 "bad": "<= 15 words: the most important flaw, or 'none'"}

Rules:
- Describe style only. Do NOT transcribe captions, titles, author names, or any text/data from
  the figure beyond generic words ("accuracy axis"). No paper identification.
- If an image fails to open, write {"key": "...", "error": "unreadable"}.
- Be fast: one look per image is enough; do not re-open images.
- {OUT_MD}: 10-15 bullet points summarising recurring conventions in this set (chart types,
  layout, colour, typography, annotation, diagram style) and 5 bullets of concrete,
  reusable advice for making figures in this field. Count-based statements ("18/30 use ...")
  are preferred over vague ones.
Finally reply with one line: the number of images processed and the path of the two files.
