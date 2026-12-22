# Method, pipeline and architecture diagrams

`fs.Diagram` draws boxes-and-arrows figures in matplotlib with the same fonts and colours
as the charts, and exports them like any figure (PDF, PNG, SVG, editable PPTX where each
node and its label form one named group).

```python
import figstudio as fs
fs.apply("neurips")
d = fs.Diagram(venue="neurips", span="wide")          # height fitted to content
d.box("q",   (0, 0),   "User\nquery", kind="io", color="gray")
d.box("ret", (2.4, 0), "Retriever", color="sky")
d.box("db",  (2.4, -1.3), "Corpus\nindex", kind="data", color="gray")
d.box("lm",  (5.0, 0), "Policy LM", kind="model", color="blue")
d.box("rm",  (5.0, 1.5), "Reward\nmodel", kind="model", color="orange")
d.arrow("q", "ret", "query")
d.arrow("db", "ret")
d.arrow("ret", "lm", "top-k passages")
d.arrow("lm", "rm", "samples", sides=("t", "b"))
d.group(["lm", "rm"], "RL fine-tuning", color="blue")
d.save("figures/method")
```

## Before drawing: look at a few published ones

```bash
figstudio refs retrieval agent memory --kind pipeline -n 6 --fetch /tmp/refs
```

This searches paper titles in an index of about 5,600 method figures from ICLR, ICML, NeurIPS,
CVPR, ACL and AAAI (kinds: architecture, conceptual, framework, pipeline, taxonomy, teaser;
also `--venue`, `--year`, `--tier oral|spotlight|best`). Open 3 to 6 of the downloaded images and
note the layout, how stages are marked and what is left out. Then draw the user's own method.

- The figures belong to their authors. Take layout ideas, never a copy or a trace, and do not
  put the images in the paper or the repository. Tell the user which papers you looked at.
- The search runs locally; only the index and the chosen images are downloaded. Do not paste
  an unpublished method into an online figure generator unless the user asks for that.
- Skip this step when there is no network or the user already has a layout.

## Elements

- `box(key, (x, y), text, kind=..., color=..., w=, h=, wrap=)` — centred at (x, y) in
  diagram units (a default box is 1.6 × 0.8). Kinds: `process` (rounded), `model` (bold,
  stronger fill: main components), `encoder` and `decoder` (trapezoids that narrow and widen
  to the right), `data` (cylinder: datasets, databases, memory),
  `io` (parallelogram: inputs/outputs), `decision` (diamond), `tensor` (stacked layers),
  `circle` (operators such as ⊕), `note` (dashed, italic), `image` (placeholder or
  `image=array`), `text`.
  `mark="frozen"` or `mark="trained"` adds a snowflake or flame badge; `stack=2` draws sheets behind
  a repeated block (write "× N" in its text).
- `tokens(key, (x, y), ["a", "b", "...", "c"], color=...)` — a strip of token cells; a list of
  colours shows kinds of tokens, a number gives empty cells.
- `stages([(keys, "1. Encode", "blue"), (keys, "2. Align", "orange")])` — solid tinted regions of
  equal height (equal width when stacked in rows), one per stage. Leave more than 0.5 units
  between the nodes of neighbouring stages, 0.75 between rows.
- `key([("frozen", "frozen"), ("dashed", "inference only"), ("blue", "image tokens")])` — a key
  under the diagram. Use it whenever a mark, line style or colour carries meaning.
- `arrow(src, dst, text=None, style="straight"|"elbow"|"curve", sides=("r","l"),
  dashed=False, both=False)` — attaches to box sides; labels sit on a white backing so
  they stay legible over lines. Dashed arrows for optional or inference-only paths.
  For a feedback loop use `style="elbow", sides=("b","b")` (or `("t","t")`): the arrow goes
  around the boxes at distance `loop=0.45`.
  On the slide, straight and elbow arrows are connectors glued to the boxes and follow when
  a box is moved. Curved arrows are plain shapes, so avoid them if the user wants to
  rearrange the diagram by hand.
- `group(keys, label, color)` — tinted, dashed container for a stage or module.
- `row([(key, text), ...], start=(x, y), gap=0.6)` — lay out and chain a sequence.
- `text(key, (x, y), "label")` — free annotation.

## Illustrated look, as much as the venue bears

`fs.Diagram(venue=..., illustrate="auto")` turns on icon cards and pastel stages, inspired by the
examples of [AutoFigure-Edit](https://github.com/ResearAI/AutoFigure-Edit) but toned down. The
venue sets how far it goes, so the same script serves a conference and a journal:

| Level | Venues | What changes |
|---|---|---|
| `full` | NeurIPS, ICLR, ICML, ACL, CVPR, slides, posters | icons in the colour of their stage, pastel regions, wider grey arrows |
| `light` | IEEE, ACM, LNCS, Elsevier, PLOS and all others | grey line icons on white cards, neutral regions, thin arrows |
| none | Nature, Science, Cell, PNAS | no icons: `icon()` draws a plain box with the same text |

```python
d = fs.Diagram(venue="neurips", span="wide", illustrate="auto")
d.icon("lib", (0, 0), "documents", "Corpus")          # colour comes from the stage
d.icon("ag", (2.4, 0), "agent", "Solver\nagent")
d.stages([(["lib"], "1. Retrieve"), (["ag"], "2. Solve")])
```

Icons: agent, chart, chat, check, clock, code, database, document, documents, gear, globe, idea,
image, model, scales, search, shield, user.

- **When to use it.** The overview figure of a paper about agents, tools, retrieval, data or people,
  at a `full` or `light` venue, or when the user asks. Not for theory, network architectures or
  equations, and never on charts. One illustrated figure per paper is enough. In a double-blind
  venue leave out logos and anything else that points to the authors.
- **Icons are for things a reader can picture**, 3 to 6 of them, each with a label and one meaning
  throughout the paper. Steps, losses and modules stay plain boxes. QA warns above 8 (`full`) or
  5 (`light`). In our review of 96 method figures, icons did not make figures clearer by themselves.
- **Not taken over**: mascots, pixel art, speech bubbles, several icons per step, and
  icons in many colours.
- The levels are our judgement, except for Nature, whose
  [figure guide](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/)
  asks to remove superfluous icons and to prefer words. CHI papers use the `acm-sigconf` width but
  welcome illustration: pass `illustrate="full"` there. An explicit level always wins.

## Design rules

- Give each input stream one colour and keep it
  through its encoder; use a new colour where the streams merge. In an RL or pre-training
  pipeline mark what is frozen and what is trained (`mark=`) and add a `key`.
- To compare two ideas, draw the same base picture twice and change only the part that
  differs; colour the words like the arrows they describe.

- From a study of ML method figures (`corpus/figure1-gallery/` in the repository): most are 1.6
  to 3 times as wide as high (median 2.25), more than half white, with 3 or 4 hues; 82 of 96 title
  their stages and 71 of 96 frame them. The clearest ones hold less and keep one main direction.
- Flow left → right (or top → bottom); one main path, side paths visually lighter.
- Colour by role, not decoration: e.g. blue = trained, grey = frozen/data, orange = reward
  or loss, green = output. Say what colours mean in the caption or a small key.
- 5–12 boxes; more becomes a wall. Split into overview + detail panels if needed.
- Same box size for nodes of the same kind; align centres on a grid (use round
  coordinates); equal gaps.
- Text inside boxes is 1–3 words; details belong in the caption or the text.
- Use the paper's notation in labels (e.g. $\pi_\theta$, $r_\phi$) consistently with the
  equations.
- Prefer real thumbnails (`kind="image", image=array`) over clip-art icons for inputs
  such as images or documents.

## Finishing in PowerPoint

Diagrams often need a final touch (icons, a screenshot). Save, open the `.pptx`, edit —
each node is a group named after its key — then run `figstudio sync figures/method.pptx`
to regenerate the PDF/PNG/SVG from the slide.
