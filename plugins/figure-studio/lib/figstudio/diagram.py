"""Method, pipeline and architecture diagrams drawn with matplotlib.

Diagrams use the same presets, fonts and export path as charts, so a method figure and a
results figure in the same paper match, and both open in PowerPoint as editable shapes
(each box with its label is one group named after the box key).

    d = Diagram(venue="neurips", span="wide")
    d.box("x", (0, 0), "Input", kind="io")
    d.box("enc", (2.2, 0), "Encoder", kind="model", color="blue")
    d.arrow("x", "enc", "tokens")
    d.group(["enc"], "Trained", color="blue")
    d.save("figures/method")
"""
import textwrap

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import rcParams
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, PathPatch, Polygon, Rectangle
from matplotlib.path import Path
from matplotlib.textpath import TextPath

from . import colors as C
from . import styles
from .core import save as _save
from .icons import ICONS

ACCENT = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73", "red": "#D55E00", "purple": "#CC79A7",
          "sky": "#56B4E9", "yellow": "#F0E442", "gray": "#7F7F7F", "black": "#222222", "teal": "#16A085",
          "navy": "#1F4E79", "violet": "#7A62B3", "rose": "#C75C6A"}
SOFT = ["blue", "green", "violet", "rose", "orange"]  # stages of an illustrated diagram
ORDER = ["blue", "orange", "green", "purple", "sky", "red", "teal", "gray"]
SHEET = 0.09  # how far each sheet of a stack shows above the one in front (diagram units)
MARK = 0.15  # radius of the frozen / trained badge (diagram units)


class Diagram:
    def __init__(self, venue=None, span="single", height=None, preset=None, unit=None, fontsize=None,
                 illustrate=None):
        """height: inches, or None to fit the content's aspect ratio when saving.
        unit: inches per diagram unit (default: chosen at save time to fill the width).
        illustrate: None (plain boxes) | "auto" (as much as the venue bears) | "light" | "full"; see icon()."""
        if illustrate not in (None, "auto", "light", "full"):
            raise ValueError(f"illustrate={illustrate!r}: use None, 'auto', 'light' or 'full'")
        preset = preset or styles.current_preset()
        self.p = styles.apply(preset)
        self.preset = preset
        self.venue = venue or self.p["venue"]
        self.span = span
        level = styles.ILLUSTRATION.get(self.venue, "light") if illustrate == "auto" else illustrate
        self.level = None if level == "none" else level
        self.width = styles.width(self.venue, span)
        self.height = height
        self.unit = unit
        self.fs = fontsize or self.p["base"]
        self.nodes = {}
        self.items = []  # (zorder, callable(ax))
        self._key = None
        self._k = 0

    # -- elements -------------------------------------------------------------
    def _color(self, color):
        if color is None:
            color = ORDER[len(self.nodes) % len(ORDER)]
        return ACCENT.get(color, color)

    def box(self, key, xy, text="", kind="process", color=None, w=None, h=None, wrap=None, fontsize=None,
            bold=None, fill=None, edge=None, image=None, mark=None, stack=0):
        """Add a node centred at xy (diagram units).

        kind: process | model | encoder | decoder | data | io | decision | note | tensor | circle | text | image
        color: a name (blue, orange, green, purple, sky, red, teal, gray, navy) or hex.
        wrap: wrap text at this many characters.
        mark: "frozen" (snowflake) or "trained" (flame), a badge on the top right corner.
        stack: number of sheets behind the box, for a block that repeats (write the count in the text).
        """
        if mark not in (None, "frozen", "trained"):
            raise ValueError(f"mark={mark!r}: use 'frozen' or 'trained'")
        if stack and kind not in ("process", "model"):
            raise ValueError("stack= works with kind='process' and kind='model'")
        defaults = {"circle": (0.5, 0.5), "decision": (1.6, 1.0), "tensor": (0.9, 1.4), "text": (1.6, 0.5)}
        dw, dh = defaults.get(kind, (1.6, 0.8))
        w, h = w or dw, h or dh
        acc = self._color(color)
        if wrap:
            text = "\n".join(textwrap.wrap(text, wrap))
        node = dict(key=key, x=xy[0], y=xy[1], w=w, h=h, kind=kind, acc=acc, text=text,
                    fs=fontsize or (self.fs if kind != "note" else self.fs - 1),
                    bold=bold if bold is not None else kind in ("model", "encoder", "decoder"),
                    fill=fill or (C.to_hex(C.tint(acc, 0.72 if kind in ("model", "encoder", "decoder") else 0.85))),
                    edge=edge or self.p.get("node_edge") or C.to_hex(C.shade(acc, 0.15)), image=image, mark=mark,
                    stack=int(stack), z=2 + 0.01 * self._k)
        self._k += 1
        self.nodes[key] = node
        self.items.append(node)
        return node

    def icon(self, key, xy, name, text="", color=None, w=1.4, h=None, **box_kw):
        """A card with a small icon above its label, for a thing the reader can picture (a document, an agent).

        name: one of figstudio.icons.ICONS. color: by default the colour of the stage it belongs to.
        Without `illustrate`, or at a venue that asks for no icons, this is an ordinary box with the same text.
        """
        if name not in ICONS:
            raise ValueError(f"no icon {name!r}; there are {', '.join(ICONS)}")
        if self.level is None:
            return self.box(key, xy, text, color=color or "gray", w=w, h=h and min(h, 0.8), **box_kw)
        lines = text.count("\n") + 1 if text else 0
        node = self.box(key, xy, text, kind="icon", color=color or "gray", w=w, h=h or 0.86 + 0.25 * lines, fill="white", **box_kw)
        node.update(icon=name, auto=color is None)
        return node

    def tokens(self, key, xy, cells, color=None, size=0.4, fontsize=None):
        """A strip of token cells centred at xy, e.g. cells=["a", "b", "...", "c"] or cells=6 for empty ones.

        color: one name for the strip, or a list with one name per cell (to show kinds of tokens).
        Arrows attach to the strip as a whole.
        """
        cells = [""] * cells if isinstance(cells, int) else [str(c) for c in cells]
        if not cells:
            raise ValueError("tokens() needs at least one cell")
        cols = list(color) if isinstance(color, (list, tuple)) else [color or "gray"] * len(cells)
        if len(cols) != len(cells):
            raise ValueError(f"{len(cols)} colours for {len(cells)} cells")
        node = self.box(key, xy, kind="tokens", color=cols[0], w=size * len(cells), h=size, fontsize=fontsize)
        node.update(cells=cells, cell_colors=[self._color(c) for c in cols])
        return node

    def text(self, key, xy, text, fontsize=None, color="#333333", ha="center", italic=False, bold=False):
        node = dict(key=key, x=xy[0], y=xy[1], w=0.1, h=0.1, kind="label", text=text, fs=fontsize or self.fs,
                    color=color, ha=ha, italic=italic, bold=bold, z=2.5 + 0.01 * self._k)
        self._k += 1
        self.nodes[key] = node
        self.items.append(node)
        return node

    def arrow(self, src, dst, text=None, style="straight", sides=None, color=None, dashed=False, bend=0.3,
              both=False, lw=None, text_pos=0.5, text_offset=(0, 0), loop=0.45):
        """Connect two nodes. style: straight | elbow (right angles) | curve.
        sides: ('r', 'l') etc. to force the attachment sides. An elbow that leaves and enters on the
        same side, e.g. ('b', 'b'), is routed around the boxes at distance `loop`: use it for feedback."""
        if self.level == "full":  # quiet but wide, so that the flow shows without competing with the icons
            color, lw = color or "#6B7280", lw or max(0.6, rcParams["axes.linewidth"] * 1.4) * 1.25
        color = color or "#333333"
        self.items.append(dict(kind="arrow", src=src, dst=dst, text=text, style=style, sides=sides, color=color,
                               dashed=dashed, bend=bend, both=both, lw=lw, text_pos=text_pos,
                               text_offset=text_offset, loop=loop, z=1.5 + 0.001 * len(self.items)))

    def group(self, keys, label=None, color="gray", pad=0.25, dashed=True, label_loc="top-left"):
        """Background container around nodes (a module, a stage, a trained part)."""
        self.items.append(dict(kind="group", keys=list(keys), label=label, acc=self._color(color), pad=pad,
                               dashed=dashed, label_loc=label_loc, z=0.5 + 0.001 * len(self.items)))

    def stages(self, specs, pad=0.25):
        """Solid tinted containers for the stages of a method, all with the same height (or, for stages
        stacked in rows, the same width). specs: [(keys, title), ...] or [(keys, title, color), ...].
        Leave more than 2 * pad between the nodes of neighbouring stages (rows also need 0.25 for the title).
        """
        order = SOFT if self.level else ORDER
        specs = [(list(s[0]), s[1], s[2] if len(s) > 2 else order[i % len(order)]) for i, s in enumerate(specs)]
        for keys, _, color in specs:
            for k in keys:
                if self.nodes[k].get("auto"):
                    self.nodes[k]["acc"] = self._color(color)
        mid = [np.mean([(self.nodes[k]["x"], self.nodes[k]["y"]) for k in keys], axis=0) for keys, _, _ in specs]
        axis = "x" if np.ptp([m[0] for m in mid]) >= np.ptp([m[1] for m in mid]) else "y"
        shared = [k for keys, _, _ in specs for k in keys]
        for keys, title, color in specs:
            self.group(keys, title, color=color, pad=pad, dashed=False, label_loc="top")
            self.items[-1].update(align=axis, shared=shared)

    def key(self, entries):
        """A key under the diagram. entries: [(what, meaning), ...], where what is "frozen", "trained",
        "solid" or "dashed" (arrows), or a colour name."""
        self._key = [(str(w), str(m)) for w, m in entries]

    def row(self, keys_texts, start=(0, 0), gap=0.6, arrows=True, **box_kw):
        """Lay out boxes left to right and chain them with arrows. keys_texts: [(key, text), ...]."""
        x, y = start
        prev = None
        for key, text in keys_texts:
            w = box_kw.get("w", 1.6)
            n = self.box(key, (x + w / 2, y), text, **box_kw)
            if prev and arrows:
                self.arrow(prev, key)
            prev = key
            x += n["w"] + gap
        return self

    # -- geometry --------------------------------------------------------------
    def _anchor(self, n, side):
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        if n["kind"] == "circle":
            r = w / 2
            return {"r": (x + r, y), "l": (x - r, y), "t": (x, y + r), "b": (x, y - r)}[side]
        if n["kind"] == "tensor":  # the front sheet of the stack
            x, y, w, h = x - 0.12, y - 0.12, w - 0.24, h - 0.24
        slant = 0.09 * w if n["kind"] == "io" else 0  # slanted side at mid-height
        if n["kind"] in ("encoder", "decoder"):  # sloping top and bottom, at mid-width
            h *= 0.78
        if n.get("stack") and side == "t":
            return x, y + h / 2 + SHEET * n["stack"]
        return {"r": (x + w / 2 - slant, y), "l": (x - w / 2 + slant, y), "t": (x, y + h / 2), "b": (x, y - h / 2)}[side]

    def _sides(self, a, b):
        dx, dy = b["x"] - a["x"], b["y"] - a["y"]
        if abs(dx) >= abs(dy) * 0.8:
            return ("r", "l") if dx >= 0 else ("l", "r")
        return ("t", "b") if dy >= 0 else ("b", "t")

    def _loop_route(self, a):
        """Corner points of a same-side elbow (feedback loop), or None for any other arrow."""
        if a["style"] != "elbow" or not a["sides"] or a["sides"][0] != a["sides"][1]:
            return None
        side = a["sides"][0]
        p1, p2 = (self._anchor(self.nodes[a[k]], side) for k in ("src", "dst"))
        if side in ("t", "b"):
            y = max(p1[1], p2[1]) + a["loop"] if side == "t" else min(p1[1], p2[1]) - a["loop"]
            return [p1, (p1[0], y), (p2[0], y), p2]
        x = max(p1[0], p2[0]) + a["loop"] if side == "r" else min(p1[0], p2[0]) - a["loop"]
        return [p1, (x, p1[1]), (x, p2[1]), p2]

    def _bounds(self):
        xs, ys = [], []
        for it in self.items:
            route = self._loop_route(it) if it["kind"] == "arrow" else None
            if route:
                xs += [q[0] for q in route]
                ys += [q[1] for q in route] + ([max(q[1] for q in route) + 0.25] if it["text"] else [])
        for n in self.nodes.values():
            xs += [n["x"] - n["w"] / 2, n["x"] + n["w"] / 2]
            ys += [n["y"] - n["h"] / 2, _top(n)]
            if n.get("mark"):
                xs.append(n["x"] + n["w"] / 2 + MARK / 2)
        for it in self.items:
            if it["kind"] == "group":
                gx0, gx1, gy0, gy1 = self._group_box(it)
                xs += [gx0, gx1]
                ys += [gy0, gy1 + (0.05 if it["label"] else 0)]
        m = 0.08
        return min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m

    def _group_box(self, g):
        def span(keys):
            ns = [self.nodes[k] for k in keys]
            return (min(n["x"] - n["w"] / 2 for n in ns) - g["pad"], max(n["x"] + n["w"] / 2 for n in ns) + g["pad"],
                    min(n["y"] - n["h"] / 2 for n in ns) - g["pad"],
                    max(_top(n) for n in ns) + g["pad"] + (0.25 if g["label"] else 0))
        x0, x1, y0, y1 = span(g["keys"])
        if g.get("align"):
            a = span(g["shared"])
            x0, x1, y0, y1 = (x0, x1, a[2], a[3]) if g["align"] == "x" else (a[0], a[1], y0, y1)
        return x0, x1, y0, y1

    # -- drawing ---------------------------------------------------------------
    def draw(self):
        x0, x1, y0, y1 = self._bounds()
        bw, bh = x1 - x0, y1 - y0
        unit = self.unit or self.width / bw
        key = self._layout_key(unit) if self._key else None
        if key:
            y0 -= key["height"]
            bh = y1 - y0
        height = self.height or bh * unit
        fig = plt.figure(figsize=(self.width, height))
        fig.set_layout_engine("none")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_axis_off()
        ax.set_xlim(x0, x0 + self.width / unit)
        ax.set_ylim(y0, y0 + height / unit)
        if self.height:  # centre content vertically
            extra = height / unit - bh
            ax.set_ylim(y0 - extra / 2, y1 + extra / 2)
        self.unit_in, self.unit_pt = unit, unit * 72
        for it in sorted(self.items, key=lambda i: i["z"]):
            k = it["kind"]
            if k == "group":
                self._draw_group(ax, it)
            elif k == "arrow":
                self._draw_arrow(ax, it)
            elif k == "label":
                ax.text(it["x"], it["y"], it["text"], ha=it["ha"], va="center", fontsize=it["fs"], color=it["color"],
                        style="italic" if it["italic"] else "normal", fontweight="bold" if it["bold"] else "normal",
                        zorder=it["z"], gid=f"{it['key']}::text")
            else:
                self._draw_node(ax, it)
        if key:
            self._draw_key(ax, key, x0, y0)
        fig._figstudio = {"preset": self.preset, "venue": self.venue, "span": self.span}
        if self.level:
            fig._figstudio["icons"] = (sum(n["kind"] == "icon" for n in self.nodes.values()), styles.MAX_ICONS[self.level])
        fig._figstudio_diagram = self._pptx_meta
        self.fig, self.ax = fig, ax
        return fig, ax

    def _arrow_name(self, a):
        same = [i for i in self.items if i["kind"] == "arrow" and (i["src"], i["dst"]) == (a["src"], a["dst"])]
        k = next(j for j, i in enumerate(same) if i is a)
        return f"arrow {a['src']}->{a['dst']}" + (f" ({k + 1})" if k else "")

    def _pptx_meta(self, width_pt, height_pt):
        """Node boxes and arrow routes in points, for the PowerPoint export (pptx_diagram)."""
        (x0, x1), (y0, y1) = self.ax.get_xlim(), self.ax.get_ylim()

        def pt(q):
            return (q[0] - x0) / (x1 - x0) * width_pt, (q[1] - y0) / (y1 - y0) * height_pt
        nodes = {}
        for k, n in self.nodes.items():
            if n["kind"] != "label":
                nodes[k] = dict(kind=n["kind"], composite=bool(n.get("mark") or n.get("stack") or n["kind"] == "icon"), box=pt((n["x"] - n["w"] / 2, n["y"] - n["h"] / 2))
                                + pt((n["x"] + n["w"] / 2, n["y"] + n["h"] / 2)))
        arrows = {}
        for a in self.items:
            if a["kind"] == "arrow":
                pts, sides = self._route(a)
                arrows[self._arrow_name(a)] = dict(
                    src=a["src"], dst=a["dst"], sides=sides, both=a["both"],
                    pts=None if a["style"] == "curve" else [pt(q) for q in pts])  # arcs have no connector equivalent
        return {"nodes": nodes, "arrows": arrows}

    def _route(self, a):
        """Corner points of an arrow and its two attachment sides."""
        src, dst = self.nodes[a["src"]], self.nodes[a["dst"]]
        s1, s2 = a["sides"] or self._sides(src, dst)
        p1, p2 = self._anchor(src, s1), self._anchor(dst, s2)
        if a["style"] != "elbow":
            return [p1, p2], (s1, s2)
        route = self._loop_route(a)
        if route is None and s1 in ("r", "l") and s2 in ("r", "l"):
            mx = (p1[0] + p2[0]) / 2
            route = [p1, (mx, p1[1]), (mx, p2[1]), p2]
        elif route is None and s1 in ("t", "b") and s2 in ("t", "b"):
            my = (p1[1] + p2[1]) / 2
            route = [p1, (p1[0], my), (p2[0], my), p2]
        elif route is None:
            route = [p1, (p2[0], p1[1]), p2] if s1 in ("r", "l") else [p1, (p1[0], p2[1]), p2]
        return route, (s1, s2)

    def _draw_node(self, ax, n):
        x, y, w, h, k = n["x"], n["y"], n["w"], n["h"], n["kind"]
        lw = max(0.6, rcParams["axes.linewidth"] * 1.2)
        gid = f"{n['key']}::shape"
        z = n["z"]
        if n.get("mark") or n.get("stack") or k == "icon":
            gid = f"{n['key']}::layer0"  # the part arrows are glued to when the node is a PowerPoint group
        kw = dict(facecolor=n["fill"], edgecolor=n["edge"], lw=lw, zorder=z, gid=gid)
        if k in ("process", "model", "image"):
            r = min(w, h) * 0.18
            for i in range(n["stack"], 0, -1):  # like a deck of cards seen from the front
                cut = 0.07 * i
                ax.add_patch(FancyBboxPatch((x - w / 2 + cut, y - h / 2 + SHEET * i), w - 2 * cut, h,
                                            boxstyle=f"round,pad=0,rounding_size={r}",
                                            **dict(kw, zorder=z - 0.0001 * i, gid=f"{n['key']}::sheet{i}")))
            ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f"round,pad=0,rounding_size={r}", **kw))
            if k == "image":
                if n["image"] is not None:
                    ax.imshow(n["image"], extent=(x - w / 2 + 0.05, x + w / 2 - 0.05, y - h / 2 + 0.05,
                                                  y + h / 2 - 0.05), zorder=z + 0.001, aspect="auto", gid=f"{n['key']}::image")
                else:
                    ax.add_patch(Rectangle((x - w / 2 + 0.06, y - h / 2 + 0.06), w - 0.12, h - 0.12, facecolor="none",
                                           edgecolor=n["edge"], hatch="///", lw=0, zorder=z + 0.001, alpha=0.5))
        elif k == "icon":
            grey = self.level == "light"
            kw["edgecolor"] = "#B8BDC4" if grey else C.to_hex(C.tint(n["acc"], 0.45))
            ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.1", **kw))
            size = min(0.66, w - 0.2)
            to = np.array([x, y + h / 2 - 0.1 - size / 2]) if n["text"] else np.array([x, y])
            acc, ink = ("#7F7F7F", "#444444") if grey else (n["acc"], "#2B3445")
            for i, (path, role) in enumerate(ICONS[n["icon"]]):
                fill = {"body": C.to_hex(C.tint(acc, 0.85 if grey else 0.6)), "paper": "white", "solid": acc, "line": "none"}[role]
                ax.add_patch(PathPatch(Path((path.vertices - 12) / 24 * size + to, path.codes), facecolor=fill,
                                       edgecolor="none" if role == "solid" else ink, lw=max(0.5, size * self.unit_pt / 24),
                                       capstyle="round", joinstyle="round", zorder=z + 0.0002 * (i + 1), gid=f"{n['key']}::icon{i + 1}"))
        elif k in ("encoder", "decoder"):
            s = 0.22 * h
            left, right = (0, s) if k == "encoder" else (s, 0)
            ax.add_patch(Polygon([(x - w / 2, y + h / 2 - left), (x + w / 2, y + h / 2 - right),
                                  (x + w / 2, y - h / 2 + right), (x - w / 2, y - h / 2 + left)], closed=True, **kw))
        elif k == "tokens":
            cw = w / len(n["cells"])
            ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, facecolor="white", edgecolor=n["edge"], lw=lw,
                                   zorder=z, gid=f"{n['key']}::layer0"))
            for i, (t, acc) in enumerate(zip(n["cells"], n["cell_colors"])):
                fill = C.to_hex(C.tint(acc, 0.65))
                x0, zi = x - w / 2 + i * cw, z + 0.0004 * (i + 1) / len(n["cells"])
                gap = t in ("...", "\u2026")
                if not gap:
                    ax.add_patch(Rectangle((x0, y - h / 2), cw, h, facecolor=fill, edgecolor=C.to_hex(C.shade(acc, 0.15)),
                                           lw=lw, zorder=zi, gid=f"{n['key']}::cell{i + 1}"))
                if t:
                    ax.text(x0 + cw / 2, y, "\u2026" if gap else t, ha="center", va="center", fontsize=n["fs"],
                            color="#222222" if gap else C.text_on(fill), zorder=zi, gid=f"{n['key']}::text{i + 1}")
        elif k == "data":  # cylinder
            e = min(0.18 * h, 0.15)
            verts = [(x - w / 2, y + h / 2 - e), (x - w / 2, y - h / 2 + e)]
            path = _cylinder(x, y, w, h, e)
            ax.add_patch(PathPatch(path, **kw))
            top = _ellipse_path(x, y + h / 2 - e, w / 2, e)
            ax.add_patch(PathPatch(top, facecolor=C.to_hex(C.shade(n["fill"], 0.2)), edgecolor=n["edge"], lw=lw,
                                   zorder=z + 0.001, gid=f"{n['key']}::top"))
        elif k == "io":
            s = 0.18 * w
            ax.add_patch(Polygon([(x - w / 2 + s, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2 - s, y - h / 2),
                                  (x - w / 2, y - h / 2)], closed=True, **kw))
        elif k == "decision":
            ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)], closed=True, **kw))
        elif k == "circle":
            ax.add_patch(Circle((x, y), w / 2, **kw))
        elif k == "tensor":
            d = 0.12
            for i in (2, 1, 0):
                ax.add_patch(Rectangle((x - w / 2 + i * d, y - h / 2 + i * d), w - 2 * d, h - 2 * d,
                                       facecolor=C.to_hex(C.tint(n["acc"], 0.6 + 0.1 * i)), edgecolor=n["edge"], lw=lw,
                                       zorder=z + (2 - i) * 0.001, gid=f"{n['key']}::layer{i}"))
        elif k == "note":
            ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.05",
                                        facecolor="#FFFBEA", edgecolor="#C9B458", lw=lw * 0.8, ls="--", zorder=z, gid=gid))
        if n["text"]:
            color = C.text_on(n["fill"]) if k not in ("text",) else "#222222"
            ty = y + (0.12 * n["h"] if k == "image" and n["image"] is None else 0)
            if k == "data":
                ty -= min(0.18 * h, 0.15) * 0.6  # below the cylinder's lid
            elif k == "icon":
                ty = y - h / 2 + (h - 0.76) / 2
            ax.text(x, ty, n["text"], ha="center", va="center", fontsize=n["fs"], color=color, linespacing=1.15,
                    fontweight="bold" if n["bold"] else "normal", style="italic" if k == "note" else "normal",
                    zorder=z + 0.005, gid=f"{n['key']}::text")
        if n.get("mark"):
            top = y + h / 2 - (0.22 * h if k == "encoder" else 0)
            _badge(ax, x + w / 2 - MARK / 2, top - MARK / 3, MARK, n["mark"], z + 0.006, n["key"], lw)

    # -- key -------------------------------------------------------------------
    def _layout_key(self, unit):
        """Row-wise layout of the key in diagram units: [(row, x, what, meaning, text width)]."""
        upt = unit * 72
        fs = max(self.fs - 1, 6)
        prop = FontProperties(family=rcParams["font.family"])
        icon, gap, sep = 1.5 * fs / upt, 0.4 * fs / upt, 1.6 * fs / upt
        limit = self.width / unit - 0.2
        rows, used = [[]], 0.0
        for what, meaning in self._key:
            tw = TextPath((0, 0), meaning, size=fs, prop=prop).get_extents().width / upt
            need = icon + gap + tw
            if rows[-1] and used + sep + need > limit:
                rows.append([])
                used = 0.0
            x = used + (sep if rows[-1] else 0)
            rows[-1].append((x, what, meaning))
            used = x + need
            rows[-1][0] = rows[-1][0][:3] + (used,)
        line = 1.7 * fs / upt
        return dict(rows=rows, fs=fs, icon=icon, gap=gap, line=line, height=line * len(rows) + 0.5 * line)

    def _draw_key(self, ax, key, x0, y0):
        lw = max(0.6, rcParams["axes.linewidth"] * 1.2)
        i = 0
        for r, row in enumerate(key["rows"]):
            y = y0 + key["line"] * (len(key["rows"]) - r - 0.5) + 0.15 * key["line"]
            left = x0 + (self.width / self.unit_in - row[0][3]) / 2
            for entry in row:
                x, what, meaning = entry[:3]
                z, i = 3 + 0.01 * i, i + 1
                cx, name, s = left + x + key["icon"] / 2, f"key {meaning}", key["icon"]
                if what in ("frozen", "trained"):
                    _badge(ax, cx, y, s * 0.42, what, z, name, lw)
                elif what in ("solid", "dashed"):
                    ax.add_patch(FancyArrowPatch((cx - s / 2, y), (cx + s / 2, y), arrowstyle="-|>", mutation_scale=lw * 6,
                                                 color="#333333", lw=lw, ls="--" if what == "dashed" else "-", shrinkA=0,
                                                 shrinkB=0, zorder=z, gid=f"{name}::line"))
                else:
                    acc = self._color(what)
                    ax.add_patch(Rectangle((cx - s * 0.36, y - s * 0.28), s * 0.72, s * 0.56, lw=lw, zorder=z,
                                           facecolor=C.to_hex(C.tint(acc, 0.72)), gid=f"{name}::swatch",
                                           edgecolor=self.p.get("node_edge") or C.to_hex(C.shade(acc, 0.15))))
                ax.text(left + x + s + key["gap"], y, meaning, ha="left", va="center", fontsize=key["fs"],
                        color="#222222", zorder=z + 0.005, gid=f"{name}::text")

    def _draw_arrow(self, ax, a):
        verts, _ = self._route(a)
        p1, p2 = verts[0], verts[-1]
        name = self._arrow_name(a)
        lw = a["lw"] or max(0.6, rcParams["axes.linewidth"] * 1.4)
        if a["style"] == "elbow":
            path = Path(verts)
            arr = FancyArrowPatch(path=path, arrowstyle="<|-|>" if a["both"] else "-|>", mutation_scale=lw * 6,
                                  color=a["color"], lw=lw, ls="--" if a["dashed"] else "-", zorder=a["z"],
                                  shrinkA=0, shrinkB=0, joinstyle="miter", gid=name)
            mid = verts[len(verts) // 2] if len(verts) % 2 else np.mean(verts[len(verts) // 2 - 1:len(verts) // 2 + 1], axis=0)
        else:
            cs = f"arc3,rad={a['bend'] if a['style'] == 'curve' else 0}"
            arr = FancyArrowPatch(p1, p2, arrowstyle="<|-|>" if a["both"] else "-|>", mutation_scale=lw * 6,
                                  color=a["color"], lw=lw, ls="--" if a["dashed"] else "-", connectionstyle=cs,
                                  zorder=a["z"], shrinkA=0, shrinkB=0, gid=name)
            t = a["text_pos"]
            mid = (p1[0] * (1 - t) + p2[0] * t, p1[1] * (1 - t) + p2[1] * t)
            if a["style"] == "curve":  # label at the apex of the arc (matplotlib arc3 geometry)
                f = a["bend"]
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                mid = (mid[0] + f / 2 * dy, mid[1] - f / 2 * dx)
        ax.add_patch(arr)
        if a["text"]:
            horiz = abs(p2[0] - p1[0]) >= abs(p2[1] - p1[1])
            off = a["text_offset"]
            below = a["style"] == "curve" and (a["bend"] * (p2[0] - p1[0]) > 0)  # apex under the chord
            va = ("top" if below else "bottom") if horiz else "center"
            dy_pt = (-3 if below else 3) if horiz else 0
            ax.annotate(a["text"], mid, xytext=(off[0], off[1] + dy_pt) if horiz else (4 + off[0], off[1]),
                        textcoords="offset points", ha="center" if horiz else "left", va=va,
                        fontsize=self.fs - 1, color="#333333", style="italic", zorder=a["z"] + 0.01,
                        bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.9),
                        gid=f"{name} label::text")

    def _draw_group(self, ax, g):
        x0, x1, y0, y1 = self._group_box(g)
        name = g["label"] or "group"
        fill, edge, ink = (C.to_hex(c) for c in (C.tint(g["acc"], 0.93), C.tint(g["acc"], 0.35), C.shade(g["acc"], 0.25)))
        if self.level == "full":
            fill, ink = C.to_hex(C.tint(g["acc"], 0.86)), C.to_hex(C.shade(g["acc"], 0.4))
        elif self.level == "light":
            fill, edge, ink = "#F6F7F8", "#B8BDC4", "#333333"
        ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=0.12",
                                    facecolor=fill, edgecolor=edge,
                                    lw=max(0.5, rcParams["axes.linewidth"]), ls=(0, (4, 2)) if g["dashed"] else "-",
                                    zorder=g["z"], gid=f"group {name}::shape"))
        if g["label"]:
            left = g["label_loc"] == "top-left"
            ax.text(x0 + 0.1 if left else (x0 + x1) / 2, y1 - 0.06, g["label"], ha="left" if left else "center",
                    va="top", fontsize=self.fs - 0.5, fontweight="bold", color=ink,
                    zorder=g["z"] + 0.0005, gid=f"group {name}::text")

    def save(self, path, **kw):
        if not hasattr(self, "fig"):
            self.draw()
        kw.setdefault("source", None)
        return _save(self.fig, path, **kw)


def _top(n):
    return n["y"] + n["h"] / 2 + SHEET * (n.get("stack") or 0)


def _badge(ax, x, y, r, mark, z, name, lw):
    """Snowflake (frozen) or flame (trained) on a white disc; told apart by shape, not only by colour."""
    col = "#1F6FB2" if mark == "frozen" else "#C2410C"
    ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor=col, lw=lw * 0.8, zorder=z, gid=f"{name}::badge"))
    if mark == "frozen":
        v, c = [], []
        for t in np.pi / 2 + np.arange(6) * np.pi / 3:
            u, p = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
            fork = 0.42 * u
            v += [(0, 0), 0.72 * u, 0.66 * u + 0.2 * p, fork, 0.66 * u - 0.2 * p]
            c += [Path.MOVETO, Path.LINETO, Path.MOVETO, Path.LINETO, Path.LINETO]
        path = Path(np.array(v) * r + (x, y), c)
        ax.add_patch(PathPatch(path, facecolor="none", edgecolor=col, lw=lw * 0.8, zorder=z + 0.001, gid=f"{name}::{mark}"))
    else:
        v = [(0.05, 0.78), (0.1, 0.35), (0.55, 0.25), (0.5, -0.2), (0.47, -0.55), (0.2, -0.7), (0, -0.7),
             (-0.3, -0.7), (-0.52, -0.48), (-0.5, -0.15), (-0.48, 0.1), (-0.3, 0.2), (-0.25, 0.4),
             (-0.15, 0.3), (-0.1, 0.2), (-0.1, 0.1), (0.05, 0.3), (0.1, 0.5), (0.05, 0.78), (0.05, 0.78)]
        c = [Path.MOVETO] + [Path.CURVE4] * 18 + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(np.array(v) * r + (x, y), c), facecolor=col, edgecolor="none", zorder=z + 0.001,
                               gid=f"{name}::{mark}"))


def _ellipse_path(cx, cy, rx, ry):
    k = 0.5523
    v = [(cx + rx, cy), (cx + rx, cy + k * ry), (cx + k * rx, cy + ry), (cx, cy + ry), (cx - k * rx, cy + ry),
         (cx - rx, cy + k * ry), (cx - rx, cy), (cx - rx, cy - k * ry), (cx - k * rx, cy - ry), (cx, cy - ry),
         (cx + k * rx, cy - ry), (cx + rx, cy - k * ry), (cx + rx, cy), (cx + rx, cy)]
    codes = [Path.MOVETO] + [Path.CURVE4] * 12 + [Path.CLOSEPOLY]
    return Path(v, codes)


def _cylinder(x, y, w, h, e):
    k = 0.5523
    rx = w / 2
    top, bot = y + h / 2 - e, y - h / 2 + e
    v = [(x - rx, top), (x - rx, bot),
         (x - rx, bot - k * e), (x - k * rx, bot - e), (x, bot - e),
         (x + k * rx, bot - e), (x + rx, bot - k * e), (x + rx, bot),
         (x + rx, top), (x - rx, top), (x - rx, top)]
    codes = [Path.MOVETO, Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CURVE4,
             Path.LINETO, Path.LINETO, Path.CLOSEPOLY]
    return Path(v, codes)
