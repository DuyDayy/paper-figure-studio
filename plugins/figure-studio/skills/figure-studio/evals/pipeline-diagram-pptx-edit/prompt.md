---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Draw the overview figure for my paper (ACL, full width): a user question goes to a retriever, which searches a document index; the top passages go to a reader LLM; a verifier checks the answer against the passages and either sends it back to the reader or outputs the final answer.

Save it as overview. Then change the label "Reader LLM" to "Generator" directly in the PowerPoint file, as if I had edited it by hand, and bring the PDF up to date without redrawing the figure from the script.
