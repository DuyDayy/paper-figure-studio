---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Can you make a two-panel figure for a Nature Medicine paper, double column. Files are in the current folder.

a) survival.csv has columns time (months), event (1 = death), arm. Kaplan-Meier curves for the two arms.
b) response.csv has arm and tumour_change (percent change from baseline). Show every patient, there are only 12 per arm.

Save as fig2.

Input files: survival.csv, response.csv
