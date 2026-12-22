"""Show a figure's slide in the browser (or an editor's built-in browser) and edit it there.

    figstudio live figures/fig2.pptx --script make_fig2.py

The page shows the .pptx itself. Edits made on the page are written to the .pptx at once; edits
saved in PowerPoint and new runs of the script appear on the page within a second. The other
files (pdf, svg, png) are updated by the button on the page or by `figstudio sync`.

Marks that encode data can be restyled but not moved, as in merge.py: moving a bar or a point
would draw a number nobody measured.

The server listens on 127.0.0.1 only and every request needs the random token in the page's URL.
"""
import copy
import hmac
import io
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import numpy as np

from . import merge, pptx_diagram, pptx_render
from . import pptx_model as pm
from .core import _sync as sync

NS, A = pm.NS, pm.A
PT = 12700.0
BACKGROUNDS = ("figure background", "background")
HEX = re.compile(r"#[0-9a-fA-F]{6}\Z")
UNDO = 100


class Refused(Exception):
    """An edit that cannot be done; the message is shown on the page."""


def _hex(rgb):
    return "#" + "".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in rgb)


def _qn(prefix, tag):
    return "{%s}%s" % (NS[prefix], tag)


def _new(parent, tag, at=None, **attrs):
    el = parent.makeelement(_qn("a", tag), {k: str(v) for k, v in attrs.items()})
    parent.append(el) if at is None else parent.insert(at, el)
    return el


def _recolour(holder, value, at=0):
    """Set the solidFill inside `holder` (spPr, ln or rPr) to a plain colour, keeping its transparency."""
    old = holder.find("a:solidFill", NS)
    alpha = old.find(".//a:alpha", NS) if old is not None else None
    fill = holder.makeelement(_qn("a", "solidFill"), {})
    clr = _new(fill, "srgbClr", val=value[1:].upper())
    if alpha is not None:
        clr.append(copy.deepcopy(alpha))
    if holder.tag == _qn("p", "spPr"):
        merge._put(holder, fill)
    else:
        for c in [c for c in holder if merge._tag(c) in merge.FILLS]:
            at = list(holder).index(c)
            holder.remove(c)
        holder.insert(at, fill)


class Figure:
    """One slide open for viewing and editing. Not thread-safe: the server holds a lock."""

    def __init__(self, target, slide=0):
        self.base = sync.base_of(target)
        self.path = self.base + ".pptx"
        self.index = slide
        self.rev = 0
        self.undo, self.redo = [], []
        self.last_key, self.last_time, self.saved_copy = None, 0.0, False
        self.load()

    # -- file ------------------------------------------------------------------
    def _signature(self):
        s = os.stat(self.path)
        return s.st_mtime_ns, s.st_size

    def load(self):
        sig = self._signature()
        with open(self.path, "rb") as f:
            data = f.read()
        self._open(data)
        self.signature = sig

    def _open(self, data):
        from pptx import Presentation
        prs = Presentation(io.BytesIO(data))
        if self.index >= len(prs.slides):
            raise Refused(f"the file has {len(prs.slides)} slide(s)")
        self.prs, self.data, self.slide = prs, data, prs.slides[self.index]
        self.rev += 1
        self._describe()

    def poll(self):
        """Reload when another program wrote the file. Returns True when the page has to redraw."""
        try:
            if self._signature() == self.signature:
                return False
            self.load()
        except Exception:  # half-written or replaced at this moment: try again on the next poll
            return False
        self.undo, self.redo, self.last_key = [], [], None  # undo must not take back someone else's work
        return True

    def lock_file(self):
        """The marker that PowerPoint or LibreOffice leaves next to a file it has open."""
        d, n = os.path.split(self.path)
        for name in (f"~${n}", f".~lock.{n}#"):
            if os.path.exists(os.path.join(d, name)):
                return "LibreOffice" if name.startswith(".") else "PowerPoint"
        return None

    def _write(self, data):
        tmp = f"{self.path}.{os.getpid()}.tmp"
        try:
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        self.signature = self._signature()

    # -- description for the page ----------------------------------------------------
    def _describe(self):
        m = sync.load_manifest(self.base) if self.index == 0 else None
        size = (m or {}).get("size_in") or [self.prs.slide_width / 914400, self.prs.slide_height / 914400]
        self.svg, prims = pptx_render.render_tagged_svg(self.slide, tuple(int(v * 914400) for v in size))
        self.els = [el for el in self.slide.shapes._spTree.iter() if isinstance(el.tag, str)
                    and merge._tag(el) in merge.LEAVES + ("grpSp",)]
        number = {el: i for i, el in enumerate(self.els)}
        leaves, groups = merge.read(self.slide)
        self.leaf = {number[x.el]: x for x in leaves}
        self.scale = {number[el]: M for el, _, M in groups}
        self.diagram = not any(x.groups for x in leaves if x.name.startswith("figure background"))  # as in merge.py
        generated = self._generated_names()
        nodes = {}
        for i, el in enumerate(self.els):
            up = el.getparent()
            nodes[i] = dict(name=merge._nv(el).get("name", ""), group=merge._tag(el) == "grpSp", parent=number.get(up))
        for i, x in self.leaf.items():
            n = nodes[i]
            n["added"] = generated is not None and (x.path, x.name) not in generated
            n["background"] = x.name in BACKGROUNDS
            n["movable"] = not n["background"] and x.xf is not None and (
                n["added"] or (merge._movable(x, self.diagram) and not self._glued(x)))
            axis = x.name.startswith("spine") or any(g in ("x-axis", "y-axis") for g, _ in x.path)
            n["data"] = not (n["movable"] or n["background"] or self.diagram or axis)
            n.update(self._style(x))
        kids = {}
        for i, n in nodes.items():
            kids.setdefault(n["parent"], []).append(i)

        def inside(i):
            return [i] if not nodes[i]["group"] else [k for c in kids.get(i, []) for k in inside(c)]
        for i, n in nodes.items():
            if not n["group"]:
                continue
            members = inside(i)
            names = {nodes[c]["name"] for c in kids.get(i, [])}
            whole = any(nodes[k]["name"] == "figure background" for k in members)
            n["movable"] = bool(members) and not whole and (merge._is_panel(names) or all(nodes[k]["movable"] for k in members))
            n["data"] = n["background"] = n["added"] = False
            n["unit"] = n["name"] == "Legend" or (self.diagram and n["parent"] is None)
            if n["unit"] and n["name"] != "Legend":  # a box made of several shapes answers for its main parts
                n["main"] = next((k for k in members if nodes[k]["name"] == "layer0"), None)
                texts = [k for k in members if nodes[k].get("text") is not None]
                n["label"] = texts[0] if len(texts) == 1 else None
        self.nodes, self.inside = nodes, inside
        self.prims = [[number[e] for e in p["els"]] for p in prims]
        self.size_pt = [size[0] * 72, size[1] * 72]
        self.manifest = m is not None
        self.stale = False
        if m is not None:
            self.stale = pm.fingerprint(self.slide)[0] != m.get("fingerprint")

    def _generated_names(self):
        """Names on the slide as the script drew it, to recognise shapes added by hand."""
        path = sync.pristine_path(self.base)
        if self.index or not os.path.exists(path):
            return None
        from pptx import Presentation
        sig = os.stat(path).st_mtime_ns
        if getattr(self, "_gen", (None,))[0] != sig:
            leaves, _ = merge.read(Presentation(path).slides[0])
            self._gen = (sig, {(x.path, x.name) for x in leaves})
        return self._gen[1]

    def _glued(self, x):
        return x.kind == "cxnSp" and bool(x.glue({}))

    def _style(self, x):
        out = {}
        if x.kind != "graphicFrame":
            style = x.el.find("p:style", NS)
            fill = pm._fill(x.spPr, style, x.theme) if x.kind == "sp" else None
            line = pm._line(x.spPr, style, x.theme, is_line_shape=x.kind == "cxnSp")
            if fill and not fill.get("patt"):
                out["fill"] = _hex(fill["rgb"])
            if line:
                out["line"], out["width"] = _hex(line["rgb"]), round(line["w"], 2)
            t = pm._text(x.el.find("p:txBody", NS), x.theme, None, None)
            if t:
                runs = [r for p in t["paras"] for r in p["runs"] if r["t"].strip()]
                out.update(text="\n".join("".join(r["t"] for r in p["runs"]) for p in t["paras"]), size=runs[0]["sz"],
                           bold=bool(runs[0].get("b")), italic=bool(runs[0].get("i")), color=_hex(runs[0]["rgb"]))
        return out

    def page(self):
        return dict(svg=self.svg, nodes=self.nodes, prims=self.prims, size=self.size_pt,
                    diagram=self.diagram, undo=len(self.undo), redo=len(self.redo), **self.state())

    def state(self):
        return dict(rev=self.rev, open_in=self.lock_file(), stale=self.stale, manifest=self.manifest)

    # -- edits -------------------------------------------------------------------
    def edit(self, op):
        """Apply one edit, save the file and redraw."""
        kind = op.get("op")
        if kind in ("undo", "redo"):
            src, dst = (self.undo, self.redo) if kind == "undo" else (self.redo, self.undo)
            if not src:
                raise Refused(f"nothing to {kind}")
            dst.append(self.data)
            data = src.pop()
            self._write(data)
            self._open(data)
            self.last_key = None
            return
        handler = {"move": self._move, "text": self._text, "color": self._color, "width": self._width,
                   "font": self._font, "delete": self._delete}.get(kind)
        ids = op.get("ids")
        if handler is None or not isinstance(ids, list) or not ids or len(ids) > 5000 \
                or not all(isinstance(i, int) and not isinstance(i, bool) and i in self.nodes for i in ids):
            raise Refused("unknown edit")
        ids = [i for i in dict.fromkeys(ids) if not self._above(i) & set(ids)]  # a group covers its parts
        before = self.data
        try:
            handler(ids, op)
            buf = io.BytesIO()
            self.prs.save(buf)
        except Exception:
            self._open(before)  # drop a half-done edit
            self.rev -= 1       # the slide is the one the page already shows
            raise
        if not self.saved_copy:  # keep the slide as it was before this session
            sync.backup(self.base, [self.path])
            self.saved_copy = True
        self._write(buf.getvalue())
        key, now = op.get("key"), time.time()
        if not (key and key == self.last_key and now - self.last_time < 3):  # one undo step per gesture
            self.undo = self.undo[1 - UNDO:] + [before]
        self.redo, self.last_key, self.last_time = [], key, now
        self._open(buf.getvalue())

    def _above(self, i):
        out, p = set(), self.nodes[i]["parent"]
        while p is not None:
            out.add(p)
            p = self.nodes[p]["parent"]
        return out

    def _move(self, ids, op):
        dx, dy = (float(op[k]) * PT for k in ("dx", "dy"))
        if not (np.isfinite([dx, dy]).all() and max(abs(dx), abs(dy)) < 1e8):
            raise Refused("bad distance")
        fixed = [self.nodes[i]["name"] for i in ids if not self.nodes[i]["movable"]]
        if fixed:
            raise Refused("arrows follow the boxes they connect" if self.diagram else
                          f"{fixed[0]}: its position comes from the data, so change the script instead")
        for i in ids:
            el = self.els[i]
            if self.nodes[i]["group"]:
                M, xf = self.scale[i], el.find("p:grpSpPr/a:xfrm", NS)
            else:
                xf = self.leaf[i].xf
                M = self.scale_of(i)
            off = xf.find("a:off", NS) if xf is not None else None
            if off is None:
                raise Refused("this group has no position of its own; select its parts")
            off.set("x", str(int(off.get("x")) + round(dx / M[0]))), off.set("y", str(int(off.get("y")) + round(dy / M[1])))
        if self.diagram:
            self._reroute({k for i in ids for k in self.inside(i)}, dx, dy)

    def scale_of(self, i):
        """(sx, sy, tx, ty) from the coordinates of node i's parent to the slide."""
        M, chain, p = (1.0, 1.0, 0.0, 0.0), [], self.nodes[i]["parent"]
        while p is not None:
            chain.append(p)
            p = self.nodes[p]["parent"]
        for p in reversed(chain):
            x = pm._xfrm(self.els[p].find("p:grpSpPr/a:xfrm", NS))
            if x and x["chcx"] and x["chcy"]:
                M = (M[0] * x["cx"] / x["chcx"], M[1] * x["cy"] / x["chcy"], 0, 0)
        return M

    def _reroute(self, moved, dx, dy):
        """Move the ends of connectors along with the boxes they are glued to, as PowerPoint does."""
        ids = {self.leaf[k].id for k in moved}
        labels = {n["name"]: i for i, n in self.nodes.items() if n["name"].endswith(" label") and i not in moved}
        for i, x in self.leaf.items():
            if x.kind != "cxnSp" or i in moved or self.nodes[i]["parent"] is not None:
                continue
            a, b = (x.el.find(f".//a:{t}", NS) for t in ("stCxn", "endCxn"))
            ends = [e is not None and e.get("id") in ids for e in (a, b)]
            pts = x.route()
            if not any(ends) or pts is None:
                continue
            new = _bend(np.asarray(pts, float) / PT, ends, np.array([dx, dy]) / PT)
            g = pptx_diagram.connector_geometry(new)
            if g is None:
                continue
            geom = x.spPr.find("a:prstGeom", NS)
            geom.set("prst", g["prst"])
            av = geom.find("a:avLst", NS)
            if av is None:
                av = _new(geom, "avLst")
            for old in list(av):
                av.remove(old)
            if g["adj"] is not None:
                _new(av, "gd", name="adj1", fmla=f"val {g['adj']}")
            box = [v * PT for v in (*g["off"], *g["ext"])]
            merge._set_box(x, box, (g["rot"], g["flipH"], g["flipV"]))
            j = labels.get(x.name + " label")
            if j is not None:
                box = self.leaf[j].box
                shift = _follow(np.asarray(pts, float) / PT, np.asarray(new, float), np.array([box[0] + box[2] / 2, box[1] + box[3] / 2]) / PT)
                off = self.leaf[j].xf.find("a:off", NS)
                off.set("x", str(int(off.get("x")) + round(shift[0] * PT)))
                off.set("y", str(int(off.get("y")) + round(shift[1] * PT)))

    def _parts(self, ids, role):
        """Leaves an edit applies to; a box made of several shapes stands for its main shape or its label."""
        out = []
        for i in ids:
            n = self.nodes[i]
            if not n["group"]:
                out.append(i)
            elif n.get(role) is not None:
                k = n[role]
                same = self.nodes[k].get("fill")
                out += [c for c in self.inside(i) if c == k or (role == "main" and same and self.nodes[c].get("fill") == same)]
            else:
                out += self.inside(i)
        return out

    def _text(self, ids, op):
        text = op.get("text")
        if not isinstance(text, str) or len(text) > 5000:
            raise Refused("bad text")
        text = re.sub(r"[^\t\n\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]", "", text)
        if not text.strip():
            raise Refused("empty text: delete the shape instead")
        parts = self._parts(ids, "label")
        if len(parts) != 1 or self.nodes[parts[0]].get("text") is None:
            raise Refused("select one text")
        body = self.leaf[parts[0]].el.find("p:txBody", NS)
        paras, lines = body.findall("a:p", NS), text.split("\n")
        old = self.nodes[parts[0]]["text"].split("\n")
        model = next(p for p in paras if p.find("a:r", NS) is not None)
        if len(paras) != len(lines) or len(old) != len(paras):
            at = list(body).index(paras[0])
            fresh = [copy.deepcopy(paras[k] if k < len(paras) and paras[k].find("a:r", NS) is not None else model)
                     for k in range(len(lines))]
            for p in paras:
                body.remove(p)
            for k, p in enumerate(fresh):
                body.insert(at + k, p)
            paras, old = fresh, [None] * len(lines)
        for p, line, was in zip(paras, lines, old):
            if line == was:  # keep mixed formatting (subscripts, italics) of untouched lines
                continue
            runs = p.findall("a:r", NS)
            if not runs:
                r = copy.deepcopy(model.find("a:r", NS))
                p.insert(1 if p.find("a:pPr", NS) is not None else 0, r)
                runs = [r]
            for extra in runs[1:] + p.findall("a:br", NS) + p.findall("a:fld", NS):
                p.remove(extra)
            runs[0].find("a:t", NS).text = line

    def _color(self, ids, op):
        value, target = op.get("value"), op.get("target")
        if not isinstance(value, str) or not HEX.match(value) or target not in ("fill", "line", "color"):
            raise Refused("bad colour")
        parts = [i for i in self._parts(ids, "label" if target == "color" else "main") if self.nodes[i].get(target)]
        if not parts:
            raise Refused("nothing here has that colour")
        jobs = [(i, target) for i in parts]
        if op.get("everywhere"):  # a method keeps one colour in marks, legend and labels
            old = {self.nodes[i][target] for i in parts}
            grey = {c for c in old if max(b := bytes.fromhex(c[1:])) - min(b) < 24}  # white edges, black text: not a series colour
            series = {self.nodes[i]["name"].split(" [")[0] for i in parts}
            jobs = [(i, t) for i in self.leaf for t in ("fill", "line", "color")
                    if self.nodes[i].get(t) in old and not self.nodes[i]["background"]
                    and (self.nodes[i][t] not in grey or t == target and self.nodes[i]["name"].split(" [")[0] in series)]
        for i, t in jobs:
            x = self.leaf[i]
            if t == "fill":
                _recolour(x.spPr, value)
            elif t == "line":
                _recolour(self._ln(x), value)
            else:
                for rpr in x.el.iter(_qn("a", "rPr")):
                    ln = rpr.find("a:ln", NS)
                    _recolour(rpr, value, at=0 if ln is None else 1)

    def _ln(self, x):
        ln = x.spPr.find("a:ln", NS)
        if ln is None:  # the outline comes from the shape's style
            ln = x.spPr.makeelement(_qn("a", "ln"), {"w": str(round(self.nodes_width(x) * PT))})
            merge._put(x.spPr, ln)
        return ln

    def nodes_width(self, x):
        line = pm._line(x.spPr, x.el.find("p:style", NS), x.theme, is_line_shape=x.kind == "cxnSp")
        return line["w"] if line else 1.0

    def _width(self, ids, op):
        w = float(op["value"])
        parts = [i for i in self._parts(ids, "main") if self.nodes[i].get("line")]
        if not 0.1 <= w <= 20 or not parts:
            raise Refused("line width must be between 0.1 and 20 pt")
        for i in parts:
            ln = self._ln(self.leaf[i])
            if ln.find("a:solidFill", NS) is None:
                _recolour(ln, self.nodes[i]["line"])
            ln.set("w", str(round(w * PT)))

    def _font(self, ids, op):
        parts = [i for i in self._parts(ids, "label") if self.nodes[i].get("text") is not None]
        if not parts:
            raise Refused("no text here")
        attrs = {}
        if "size" in op:
            size = float(op["size"])
            if not 1 <= size <= 200:
                raise Refused("font size must be between 1 and 200 pt")
            attrs["sz"] = str(round(size * 100))
        for k in ("bold", "italic"):
            if k in op:
                attrs[k[0]] = "1" if op[k] else "0"
        for i in parts:
            for rpr in self.leaf[i].el.iter(_qn("a", "rPr"), _qn("a", "endParaRPr")):
                for k, v in attrs.items():
                    rpr.set(k, v)

    def _delete(self, ids, op):
        if any(self.nodes[k]["name"] == "figure background" for i in ids for k in self.inside(i)):
            raise Refused("the figure itself cannot be deleted")
        gone = {self.leaf[k].id for i in ids for k in self.inside(i)}
        for x in self.leaf.values():
            for e in list(x.el.iter(_qn("a", "stCxn"), _qn("a", "endCxn"))):
                if e.get("id") in gone:
                    e.getparent().remove(e)
        for i in ids:
            el = self.els[i]
            up = el.getparent()
            up.remove(el)
            while merge._tag(up) == "grpSp" and not any(merge._tag(c) in merge.LEAVES + ("grpSp",) for c in up):
                up, empty = up.getparent(), up
                up.remove(empty)

    def update_outputs(self):
        if not self.manifest:
            raise Refused("this file was not saved by figstudio; use `figstudio render` to draw it")
        report = sync.sync(self.base)
        self._describe()
        self.rev += 1
        return report["message"]


def _bend(pts, ends, d):
    """New corner points of a straight, L, Z or U route after one or both ends moved by d."""
    a, b = pts[0] + d * ends[0], pts[-1] + d * ends[1]
    if len(pts) == 2:
        return [a, b]
    v = 0 if abs(pts[1][0] - pts[0][0]) < 1e-3 and abs(pts[1][1] - pts[0][1]) > 1e-3 else 1  # 0: leaves vertically
    run = 1 - v  # the axis along which the first leg runs
    if len(pts) == 3:
        corner = np.empty(2)
        corner[v], corner[run] = a[v], b[run]
        return [a, corner, b]
    p, q, m = pts[0][run], pts[-1][run], pts[1][run]
    lo, hi = min(p, q), max(p, q)
    if lo - 1e-6 <= m <= hi + 1e-6 and hi - lo > 1e-6:  # Z: the middle leg keeps its share of the way
        mid = a[run] + (m - p) / (q - p) * (b[run] - a[run])
    elif m > hi:  # U: it keeps its distance from the outermost end
        mid = max(a[run], b[run]) + m - hi
    else:
        mid = min(a[run], b[run]) - (lo - m)
    c1, c2 = a.copy(), b.copy()
    c1[run] = c2[run] = mid
    return [a, c1, c2, b]


def _follow(old, new, at):
    """How far a label at `at` moves so that it stays by the same spot of its route."""
    best = None
    for k in range(len(old) - 1):
        leg = old[k + 1] - old[k]
        t = float(np.clip(np.dot(at - old[k], leg) / max(np.dot(leg, leg), 1e-9), 0, 1))
        gap = np.hypot(*(at - old[k] - t * leg))
        if best is None or gap < best[0] - 1e-6:
            best = gap, new[k] + t * (new[k + 1] - new[k]) - old[k] - t * leg
    return best[1]


class Session:
    """The open figures, the optional plotting script and the lock around all of it."""

    def __init__(self, targets, script=None, watch=(), slide=0):
        self.lock = threading.RLock()
        self.figures = [Figure(t, slide) for t in targets]
        self.script = os.path.abspath(script) if script else None
        self.watch = [os.path.abspath(p) for p in ([script] if script else []) + list(watch)]
        self.seen = self._stamps()
        self.running, self.log, self.failed = False, "", False
        self.last_request = time.time()
        self.token = secrets.token_urlsafe(18)
        self.stop = threading.Event()

    def _stamps(self):
        out = []
        for p in self.watch:
            try:
                out.append(os.stat(p).st_mtime_ns)
            except OSError:  # an editor may replace the file: compare again on the next round
                return getattr(self, "seen", None)
        return out

    def loop(self, idle):
        while not self.stop.wait(0.4):
            with self.lock:
                for f in self.figures:
                    f.poll()
            now = self._stamps()
            if self.script and now != self.seen:
                self.seen = now
                self.run_script()
            if idle and time.time() - self.last_request > idle * 60:
                self.stop.set()

    def run_script(self):
        with self.lock:  # let an edit in progress finish; later ones are refused until the script is done
            self.running = True
        try:
            r = subprocess.run([sys.executable, self.script], capture_output=True, text=True, timeout=900,
                               encoding="utf-8", errors="replace")
            self.failed, self.log = r.returncode != 0, (r.stdout + r.stderr)[-6000:]
        except subprocess.TimeoutExpired:
            self.failed, self.log = True, "the script did not finish within 15 minutes"
        finally:
            self.running = False
        with self.lock:
            for f in self.figures:
                f.poll()

    def state(self, f):
        return dict(f.state(), running=self.running, failed=self.failed, log=self.log,
                    script=os.path.basename(self.script) if self.script else None)

    def edit(self, f, op):
        if self.running:
            raise Refused("the script is running; try again in a moment")
        if f.poll() or op.get("rev") != f.rev:
            raise Refused("the slide has just changed; the page shows the new version")
        other = f.lock_file()
        if other and not op.get("force"):
            raise Refused(f"the file is open in {other}: edit it there, or close it first")
        f.edit(op)


def _handler(session):
    with open(os.path.join(os.path.dirname(__file__), "live.html"), encoding="utf-8") as fh:
        html = fh.read()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, body, kind="application/json", nonce=None):
            data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if nonce:
                self.send_header("Content-Security-Policy", f"default-src 'none'; script-src 'nonce-{nonce}'; style-src "
                                 "'unsafe-inline'; img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)

        def allowed(self, token):
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]  # another site's name pointing here is refused
            return host in ("127.0.0.1", "localhost") and hmac.compare_digest((token or "").encode(), session.token.encode())

        def do_GET(self):
            url = urlsplit(self.path)
            q = parse_qs(url.query)
            if url.path == "/":
                if not self.allowed(q.get("t", [""])[0]):
                    return self.reply(403, "Open the full address that figstudio live printed.", "text/plain")
                nonce = secrets.token_urlsafe(12)
                return self.reply(200, html.replace("__NONCE__", nonce), "text/html", nonce)
            self.api(url.path, q, None)

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if size > 1_000_000 or "json" not in (self.headers.get("Content-Type") or ""):
                return self.reply(400, {"error": "bad request"})
            try:
                body = json.loads(self.rfile.read(size))
            except ValueError:
                body = None
            if not isinstance(body, dict):
                return self.reply(400, {"error": "bad request"})
            self.api(urlsplit(self.path).path, parse_qs(urlsplit(self.path).query), body)

        def api(self, path, q, body):
            if not self.allowed(self.headers.get("X-Figstudio-Token")):
                return self.reply(403, {"error": "wrong or missing token"})
            session.last_request = time.time()
            try:
                f = session.figures[max(0, int(q.get("f", ["0"])[0]))]
            except (ValueError, IndexError):
                return self.reply(404, {"error": "no such figure"})
            with session.lock:
                try:
                    if path == "/state" and body is None:
                        return self.reply(200, session.state(f))
                    if path == "/doc" and body is None:
                        names = [os.path.basename(x.path) for x in session.figures]
                        return self.reply(200, {**f.page(), **session.state(f), "figures": names})
                    if path == "/edit" and body is not None:
                        session.edit(f, body)
                        return self.reply(200, {**f.page(), **session.state(f)})
                    if path == "/sync" and body is not None:
                        if session.running:
                            raise Refused("the script is running; try again in a moment")
                        f.poll()
                        message = f.update_outputs()
                        return self.reply(200, {**f.page(), **session.state(f), "message": message})
                except Refused as e:
                    return self.reply(409, {"error": str(e)})
                except (KeyError, TypeError, ValueError) as e:
                    return self.reply(400, {"error": f"bad request: {e}"})
                except Exception as e:  # keep serving: the page shows what went wrong
                    return self.reply(500, {"error": f"{type(e).__name__}: {e}"})
            self.reply(404, {"error": "not found"})
    return Handler


def start(targets, script=None, watch=(), port=8765, idle=30, slide=0):
    """Start serving in background threads. Returns (session, server, url)."""
    session = Session(targets, script, watch, slide)
    handler = _handler(session)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    except OSError:  # port taken, for example by another live session
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=session.loop, args=(idle,), daemon=True).start()
    return session, server, f"http://127.0.0.1:{server.server_address[1]}/?t={session.token}"
