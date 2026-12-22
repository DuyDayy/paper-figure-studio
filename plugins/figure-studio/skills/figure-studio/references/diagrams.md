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

## Elements

- `box(key, (x, y), text, kind=..., color=..., w=, h=, wrap=)` — centred at (x, y) in
  diagram units (a default box is 1.6 × 0.8). Kinds: `process` (rounded), `model` (bold,
  stronger fill: trained components), `data` (cylinder: datasets, databases, memory),
  `io` (parallelogram: inputs/outputs), `decision` (diamond), `tensor` (stacked layers),
  `circle` (operators such as ⊕), `note` (dashed, italic), `image` (placeholder or
  `image=array`), `text`.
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

## Design rules

- House look: near-black edges on pastel fills. Give each input stream one colour and keep it
  through its encoder; use a new colour where the streams merge. In an RL or pre-training
  pipeline mark what is frozen and what is trained, in words or with one icon each.
- To compare two ideas, draw the same base picture twice and change only the part that
  differs; colour the words like the arrows they describe.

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
