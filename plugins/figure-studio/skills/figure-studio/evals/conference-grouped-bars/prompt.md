---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I need the main results figure for our NeurIPS submission, single text-width figure. Accuracy (%) mean ± std over 5 seeds:

MMLU: Base 62.1±0.9, SFT 65.0±0.8, Ours 67.2±0.7
GSM8K: Base 41.3±2.1, SFT 55.2±1.9, Ours 63.4±1.5
HumanEval: Base 30.0±2.2, SFT 38.1±2.0, Ours 45.3±1.8

Our method is the point of the figure. Save it as figures/main_results and give me something I can drop into LaTeX, plus a PowerPoint copy so my co-author can tweak colours.
