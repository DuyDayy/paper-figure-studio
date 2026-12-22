"""Carry manual PowerPoint edits over to a newly generated slide (three-way merge).

    base  the slide as the script last generated it (kept in .figstudio/<name>.base.pptx)
    mine  the same slide after someone edited it in PowerPoint
    new   the slide the script generates now, from new data or changed code

Edits are what differs between base and mine. They are found shape by shape and replayed on
`new`: colours, line styles, text formatting and wording, positions of labels, legend and
diagram nodes, deleted shapes and shapes added by hand.

One thing is deliberately not replayed: a changed shape or position of something that
encodes data (a bar, a curve, a point) when the data have changed. That would draw numbers
nobody measured, so the new data win and the report says so. The same holds for a label
whose wording was edited and whose generated text has changed as well.
"""
import copy
import io
import json
import re

from . import pptx_model as pm

NS = pm.NS
LEAVES = ("sp", "cxnSp", "pic", "graphicFrame")
FILLS = ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill")
SP_ORDER = ("xfrm", "custGeom", "prstGeom") + FILLS + ("ln", "effectLst", "effectDag", "scene3d", "sp3d", "extLst")
TOL = 635  # EMU (0.05 pt): below this a box has not moved; other programs round to 1/100 mm
PT = 12700.0


def _tag(el):
    return el.tag.split("}")[1] if isinstance(el.tag, str) else ""


def _nv(el):
    return el.find(".//p:cNvPr", NS)


def _stem(name):
    """'Bar: Ours [3]' -> 'Bar: Ours', 'marker 12' -> 'marker', 'Text: 0.8' -> 'Text'."""
    if name.startswith("Text: "):
        return "Text"
    return re.sub(r"(\s*\[\d+\]|\s+\d+)$", "", name)


class Leaf:
    """One drawable element with its absolute box and the pieces of it people edit."""

    def __init__(self, el, groups, M, theme, blob=None):
        self.el, self.groups, self.theme = el, groups, theme  # groups: [(name, occurrence), ...]
        nv = _nv(el)
        self.id, self.name = nv.get("id"), nv.get("name", "")
        self.kind = _tag(el)
        self.spPr = el.find("p:spPr", NS)
        self.xf = el.find("p:xfrm", NS) if self.kind == "graphicFrame" else (
            self.spPr.find("a:xfrm", NS) if self.spPr is not None else None)
        x = pm._xfrm(self.xf)
        self.box = None
        if x:
            sx, sy, tx, ty = M
            self.box = [x["x"] * sx + tx, x["y"] * sy + ty, x["cx"] * sx, x["cy"] * sy]
            self.turn = (round(x["rot"], 2) % 360, x["fh"], x["fv"])
        self.blob = blob

    # -- semantic views, so rewritten but equivalent XML is not an edit ----------
    def fill(self):
        return _norm(pm._fill(self.spPr, self.el.find("p:style", NS), self.theme)) if self.kind != "graphicFrame" else None

    def line(self):
        return _norm(pm._line(self.spPr, self.el.find("p:style", NS), self.theme,
                              is_line_shape=self.kind == "cxnSp")) if self.kind != "graphicFrame" else None

    def geometry(self):
        if self.kind not in ("sp", "cxnSp"):
            return None
        c = self.spPr.find("a:custGeom", NS)
        if c is not None:
            return _norm([[(op, [(round(x / p["w"], 3), round(y / p["h"], 3)) for x, y in pts]) for op, pts in p["cmds"]]
                          for p in pm._cust_paths(c)])
        g = self.spPr.find("a:prstGeom", NS)
        if g is None:
            return None
        return _norm([g.get("prst"), [(a.get("name"), a.get("fmla")) for a in g.findall("a:avLst/a:gd", NS)]])

    def route(self):
        """Corner points of a connector in EMU: programs store the same route in different ways."""
        x = pm._xfrm(self.xf)
        g = self.spPr.find("a:prstGeom", NS)
        if not x or not self.box or g is None:
            return None
        x.update(x=self.box[0], y=self.box[1], cx=self.box[2], cy=self.box[3])
        adj = {a.get("name"): int(a.get("fmla", "val 0").split()[-1]) for a in g.findall("a:avLst/a:gd", NS)}
        cmds, _ = pm._preset_paths(g.get("prst"), adj)
        return pm._box_affine(x).apply([p for _, pts in cmds for p in pts])

    def effects(self):
        return self.spPr is not None and self.spPr.find("a:effectLst", NS) is not None \
            and len(self.spPr.find("a:effectLst", NS)) > 0

    def text(self):
        """(wording, formatting per run) or (None, None)."""
        t = pm._text(self.el.find("p:txBody", NS), self.theme, None, None)
        if self.kind == "graphicFrame":
            tbl = self.el.find(".//a:tbl", NS)
            return (_norm([["".join(x.text or "" for x in tc.iter("{%s}t" % pm.A)) for tc in tr.findall("a:tc", NS)]
                           for tr in tbl.findall("a:tr", NS)]) if tbl is not None else None), None
        if not t:
            return None, None
        words = "\n".join("".join(r["t"] for r in p["runs"]) for p in t["paras"]).strip("\n")
        fmt = [{k: _norm(v) for k, v in r.items() if k in ("sz", "b", "i", "rgb", "a", "font")}
               for p in t["paras"] for r in p["runs"] if r["t"].strip()]
        return words, fmt

    def glue(self, names):
        return [(names.get(c.get("id")), c.get("idx")) for c in self.el.iter("{%s}stCxn" % pm.A, "{%s}endCxn" % pm.A)]

    @property
    def path(self):
        return tuple(self.groups[1:]) if self.groups and self.groups[0][0].startswith("\0") else tuple(self.groups)


def _norm(v):
    return json.loads(json.dumps(pm._round(v), default=str))


def read(slide):
    """Leaves of a slide in z-order, plus all group elements."""
    theme, rels = pm.theme_colors(slide), slide.part.rels
    leaves, groups = [], []

    def rec(container, trail, M):
        seen = {}
        for el in container:
            tag = _tag(el)
            if tag not in LEAVES + ("grpSp",):
                continue
            name = _nv(el).get("name", "")
            k = seen[name] = seen.get(name, -1) + 1
            if tag == "grpSp":
                x = pm._xfrm(el.find("p:grpSpPr/a:xfrm", NS))
                m = M
                if x and x["chcx"] and x["chcy"]:
                    sx, sy = x["cx"] / x["chcx"], x["cy"] / x["chcy"]
                    m = (M[0] * sx, M[1] * sy, M[2] + M[0] * (x["x"] - x["chx"] * sx), M[3] + M[1] * (x["y"] - x["chy"] * sy))
                groups.append((el, trail, M))
                # the outermost group carries the file name, which may differ
                rec(el, trail + [("\0root", 0) if not trail and container is slide.shapes._spTree and k == 0
                                 and el.find("p:grpSp", NS) is not None else (name, k)], m)
            else:
                blob = None
                if tag == "pic":
                    blip = el.find(".//a:blip", NS)
                    rid = blip.get("{%s}embed" % pm.R) if blip is not None else None
                    blob = rels[rid].target_part.blob if rid in rels else None
                leaf = Leaf(el, trail, M, theme, blob)
                leaf.occ = k
                leaves.append(leaf)
    rec(slide.shapes._spTree, [], (1.0, 1.0, 0.0, 0.0))
    return leaves, groups


def _pair(a, b, keys):
    """Match leaves of a to leaves of b with a list of key functions, most specific first."""
    out, ra, rb = {}, list(a), list(b)
    for key in keys:
        idx = {}
        for y in rb:
            idx.setdefault(key(y), []).append(y)
        left = []
        for x in ra:
            k = key(x)
            if k is not None and idx.get(k):
                out[id(x)] = idx[k].pop(0)
            else:
                left.append(x)
        ra, used = left, {id(v) for v in out.values()}
        rb = [y for y in rb if id(y) not in used]
    return out, ra, rb


def _positional(leaves):
    """Key for shapes whose name depends on the data (value labels): place among like siblings."""
    groups = {}
    for x in leaves:
        groups.setdefault((x.path, _stem(x.name), x.kind), []).append(x)
    pos = {id(x): (k, i, len(v)) for k, v in groups.items() for i, x in enumerate(v)}
    return lambda x: pos.get(id(x))


def _hex(rgb):
    return "#" + "".join(f"{round(v * 255):02X}" for v in rgb)


def _say_line(o, n):
    if o is None or n is None:
        return "outline removed" if n is None else "outline added"
    out = []
    if o["rgb"] != n["rgb"] or o["a"] != n["a"]:
        out.append(f"line colour {_hex(o['rgb'])} -> {_hex(n['rgb'])}")
    if abs(o["w"] - n["w"]) > 0.02:
        out.append(f"line width {o['w']:.2g} -> {n['w']:.2g} pt")
    return ", ".join(out) or "line style changed"


def _say_fill(o, n):
    if o is None or n is None:
        return "fill removed" if n is None else f"fill set to {_hex(n['rgb'])}"
    return f"fill {_hex(o['rgb'])} -> {_hex(n['rgb'])}" if o["rgb"] != n["rgb"] else "fill opacity or pattern changed"


def _line_changed(o, n):
    if (o is None) != (n is None):
        return True
    if o is None:
        return False
    same = lambda k: o.get(k) == n.get(k)
    return not (same("rgb") and abs(o["a"] - n["a"]) < 0.01 and abs(o["w"] - n["w"]) < 0.03 and same("head") and same("tail")
                and (o["dash"] is None) == (n["dash"] is None) and _dash_close(o["dash"], n["dash"]))


def _dash_close(a, b):
    if a == b:
        return True
    if a[0] != "cust" or b[0] != "cust" or len(a[1]) != len(b[1]):
        return False
    return all(abs(x - y) <= 2000 + 0.02 * abs(x) for p, q in zip(a[1], b[1]) for x, y in zip(p, q))


class Edit:
    """What was changed by hand on one generated shape."""

    def __init__(self, base, mine, base_names, mine_names):
        self.base, self.mine, self.say = base, mine, []
        fo, fn, lo, ln = base.fill(), mine.fill(), base.line(), mine.line()
        self.fill = fo != fn
        self.line = _line_changed(lo, ln)
        self.effects = mine.effects() and not base.effects()
        if self.fill:
            self.say.append(_say_fill(fo, fn))
        if self.line:
            self.say.append(_say_line(lo, ln))
        if self.effects:
            self.say.append("effect added")
        (wo, to), (wn, tn) = base.text(), mine.text()
        self.words = wo != wn
        self.run_changes = {}
        if to and tn and to != tn:
            for k in ("sz", "b", "i", "rgb", "a", "font"):
                was, now = [r.get(k) for r in to], [r.get(k) for r in tn]
                if k == "sz" and len(was) == len(now) and all(abs(p - q) <= 0.1 for p, q in zip(was, now)):
                    continue  # LibreOffice stores sizes to 0.1 pt
                if set(map(str, was)) != set(map(str, now)):
                    self.run_changes[k] = now[0] if len(set(map(str, now))) == 1 else None
        if self.words:
            self.say.append(f"text {_short(wo)} -> {_short(wn)}")
        if self.run_changes:
            label = {"sz": "text size", "b": "bold", "i": "italic", "rgb": "text colour", "a": "text opacity", "font": "font"}
            self.say.append(", ".join(label[k] for k in self.run_changes) + " changed")
        self.reshape = base.geometry() != mine.geometry() and base.kind != "cxnSp"
        self.move = None
        if base.box and mine.box:
            d = [m - b for m, b in zip(mine.box, base.box)]
            moved = max(map(abs, d)) > TOL or base.turn != mine.turn
            if base.kind == mine.kind == "cxnSp":
                p, q = base.route(), mine.route()
                moved = p is None or q is None or not _same_route(p, q)
            if moved:
                self.move = d
                self.say.append("rotated" if base.turn != mine.turn else
                                ("resized" if max(abs(d[2]), abs(d[3])) > TOL else
                                 f"moved by ({d[0] / PT:+.1f}, {d[1] / PT:+.1f}) pt"))
        if self.reshape:
            self.say.append("outline changed")
        self.reglued = base.kind == "cxnSp" and mine.kind == "cxnSp" and base.glue(base_names) != mine.glue(mine_names)
        if self.reglued:
            self.say.append("connected to other shapes")
        self.image = base.blob is not None and mine.blob is not None and base.blob != mine.blob
        if self.image:
            self.say.append("picture replaced or recompressed")

    def __bool__(self):
        return bool(self.say)

    def style_key(self):
        return json.dumps([self.fill and self.mine.fill(), self.line and self.mine.line(), self.run_changes], sort_keys=True,
                          default=str)


def _same_route(p, q, tol=PT):
    """Both routes pass through each other's corners (extra corners on a straight stretch do not count)."""
    def dist(pt, line):
        best = float("inf")
        for a, b in zip(line, line[1:]):
            ab, L = b - a, float((b - a) @ (b - a))
            t = 0 if L == 0 else min(1, max(0, float((pt - a) @ ab) / L))
            best = min(best, float(((a + t * ab - pt) ** 2).sum()) ** 0.5)
        return best
    ends = max(abs(p[0] - q[0]).max(), abs(p[-1] - q[-1]).max())
    return ends <= tol and all(dist(x, q) <= tol for x in p) and all(dist(x, p) <= tol for x in q)


def _short(s):
    s = " ".join(str(s or "").split())
    return repr(s if len(s) <= 32 else s[:29] + "...")


def _names(leaves):
    return {x.id: x.name for x in leaves}


def compare(base_slide, mine_slide):
    """Edits between a generated slide and its hand-edited copy."""
    base, _ = read(base_slide)
    mine, mgroups = read(mine_slide)
    pairs, deleted, added = _pair(base, mine, [
        lambda x: (x.id, x.name, x.kind), lambda x: (x.path, x.name, x.occ, x.kind), lambda x: (x.name, x.kind),
        lambda x: (x.id, x.kind)])
    bn, mn = _names(base), _names(mine)
    edits = [e for e in (Edit(b, pairs[id(b)], bn, mn) for b in base if id(b) in pairs) if e]
    return dict(base=base, mine=mine, mgroups=mgroups, pairs=pairs, edits=edits, deleted=deleted, added=added)


def describe_edits(base_pptx, mine_pptx):
    """Readable list of the manual edits in a slide."""
    from pptx import Presentation
    c = compare(Presentation(base_pptx).slides[0], Presentation(mine_pptx).slides[0])
    out = _condense([(e.base, "; ".join(e.say)) for e in c["edits"]])
    return out + _condense([(x, "deleted") for x in c["deleted"]]) + [f"{x.name or x.kind}: added by hand" for x in c["added"]]


def _condense(items):
    """'Bar: Ours [0..3]: fill ...' once instead of one line per bar."""
    groups = {}
    for leaf, what in items:
        where = next((g for g, _ in reversed(leaf.groups) if g.startswith(("Panel", "Legend")) or g.endswith("-axis")), "")
        groups.setdefault((where, _stem(leaf.name), what), []).append(leaf.name)
    out = []
    for (where, stem, what), names in groups.items():
        label = names[0] if len(names) == 1 else f"{stem} ({len(names)} shapes)"
        out.append(f"{where + ' > ' if where else ''}{label}: {what}")
    return out


# -- writing into the new slide --------------------------------------------------------
def _put(spPr, el):
    """Insert el into spPr at its place in the schema order, replacing its counterpart."""
    tag = _tag(el)
    family = FILLS if tag in FILLS else (("custGeom", "prstGeom") if tag in ("custGeom", "prstGeom") else (tag,))
    for old in [c for c in spPr if _tag(c) in family]:
        spPr.remove(old)
    rank = SP_ORDER.index(tag)
    at = sum(1 for c in spPr if _tag(c) in SP_ORDER and SP_ORDER.index(_tag(c)) < rank)
    spPr.insert(at, el)


def _copy_style(e, leaf):
    if leaf.spPr is None:
        return
    if e.fill:
        src = next((c for c in e.mine.spPr if _tag(c) in FILLS), None)
        if src is not None:
            _put(leaf.spPr, copy.deepcopy(src))
    if e.line:
        src = e.mine.spPr.find("a:ln", NS)
        if src is not None:
            _put(leaf.spPr, copy.deepcopy(src))
    if e.effects:
        _put(leaf.spPr, copy.deepcopy(e.mine.spPr.find("a:effectLst", NS)))


def _copy_runs(e, leaf):
    """Apply changed text attributes to every run, leaving the wording alone."""
    body = leaf.el.find("p:txBody", NS)
    src = next((r.find("a:rPr", NS) for r in e.mine.el.iter("{%s}r" % pm.A) if (r.findtext("a:t", "", NS) or "").strip()), None)
    if body is None or src is None:
        return
    for rpr in body.iter("{%s}rPr" % pm.A):
        for key, attr in (("sz", "sz"), ("b", "b"), ("i", "i")):
            if e.run_changes.get(key) is not None:
                if src.get(attr) is None:
                    rpr.attrib.pop(attr, None)
                else:
                    rpr.set(attr, src.get(attr))
        if e.run_changes.get("rgb") is not None or e.run_changes.get("a") is not None:
            new = src.find("a:solidFill", NS)
            old = rpr.find("a:solidFill", NS)
            if new is not None:
                if old is not None:
                    rpr.replace(old, copy.deepcopy(new))
                else:
                    rpr.insert(0, copy.deepcopy(new))
        if e.run_changes.get("font") is not None:
            for t in ("latin", "cs", "ea"):
                new, old = src.find(f"a:{t}", NS), rpr.find(f"a:{t}", NS)
                if new is not None and old is not None:
                    rpr.replace(old, copy.deepcopy(new))
                elif new is not None:
                    rpr.append(copy.deepcopy(new))


def _set_box(leaf, box, turn=None):
    off, ext = leaf.xf.find("a:off", NS), leaf.xf.find("a:ext", NS)
    off.set("x", str(round(box[0]))), off.set("y", str(round(box[1])))
    ext.set("cx", str(max(0, round(box[2])))), ext.set("cy", str(max(0, round(box[3]))))
    if turn is not None:
        for k, v in (("rot", str(int(turn[0] * 60000)) if turn[0] else None), ("flipH", "1" if turn[1] else None),
                     ("flipV", "1" if turn[2] else None)):
            leaf.xf.attrib.pop(k, None)
            if v:
                leaf.xf.set(k, v)
    leaf.box = list(box)


def _movable(leaf, diagram):
    """Annotations may move freely; marks that encode data may not."""
    if diagram or any(g == "Legend" for g, _ in leaf.groups):
        return True
    c = leaf.el.find(".//p:cNvSpPr", NS)
    return c is not None and c.get("txBox") == "1"


def _is_panel(names):
    return bool({"x-axis", "y-axis"} & names)


def _panel_moves(cmp):
    """Whole panels dragged as one: {group path: (dx, dy)}. Moving everything together distorts nothing."""
    out, groups = {}, {}
    for b in cmp["base"]:
        for k in range(1, len(b.path) + 1):
            groups.setdefault(b.path[:k], []).append(b)
    for path, members in groups.items():
        inner = {b.path[len(path)][0] for b in members if len(b.path) > len(path)}
        if not _is_panel(inner) or any(id(b) not in cmp["pairs"] or not b.box for b in members):
            continue
        d = [[m - q for m, q in zip(cmp["pairs"][id(b)].box, b.box)] for b in members]
        if max(abs(d[0][0]), abs(d[0][1])) > TOL and all(max(abs(u - v) for u, v in zip(d[0], q)) <= 2 * TOL for q in d):
            out[path] = (d[0][0], d[0][1])
    return out


def merge(base_pptx, mine_pptx, new_pptx, out_pptx):
    """Write new_pptx with the manual edits of mine_pptx applied. Returns a report dict."""
    from pptx import Presentation
    prs = Presentation(mine_pptx)  # the edited file is the container: its theme and pasted media stay valid
    npr = Presentation(new_pptx)
    slide, nslide = prs.slides[0], npr.slides[0]
    cmp = compare(Presentation(base_pptx).slides[0], slide)
    report = {"applied": [], "skipped": [], "count": len(cmp["edits"]) + len(cmp["deleted"]) + len(cmp["added"])}
    additions = _lift_additions(cmp)

    # 1. the new slide's shapes replace the old ones
    tree = slide.shapes._spTree
    for el in [c for c in tree if _tag(c) in LEAVES + ("grpSp",)]:
        tree.remove(el)
    for el in [c for c in nslide.shapes._spTree if _tag(c) in LEAVES + ("grpSp",)]:
        el = copy.deepcopy(el)
        for blip in el.iter("{%s}blip" % pm.A):
            rid = "{%s}embed" % pm.R
            blob = nslide.part.rels[blip.get(rid)].target_part.blob
            blip.set(rid, slide.part.get_or_add_image_part(io.BytesIO(blob))[1])
        tree.append(el)
    prs.slide_width, prs.slide_height = npr.slide_width, npr.slide_height
    new, _ = read(slide)
    diagram = not any(x.groups for x in new if x.name.startswith("figure background"))

    # 2. match the old generated shapes to the new ones
    base = cmp["base"]
    pb, pn = _positional(base), _positional(new)
    where = {id(x): pb(x) for x in base} | {id(x): pn(x) for x in new}
    twin, gone, fresh = _pair(base, new, [lambda x: (x.path, x.name, x.occ, x.kind), lambda x: where[id(x)]])
    panels = _panel_moves(cmp)
    for path, (dx, dy) in panels.items():
        for x in new:
            if x.path[:len(path)] == path and x.box:
                _set_box(x, [x.box[0] + dx, x.box[1] + dy] + x.box[2:])
        report["applied"].append(f"{path[-1][0]}: moved by ({dx / PT:+.1f}, {dy / PT:+.1f}) pt")

    applied, skipped = [], []
    new_names = _names(new)
    new_ids = {}
    for x in new:
        new_ids.setdefault(x.name, x.id)
    for e in cmp["edits"]:
        t = twin.get(id(e.base))
        if t is None:
            skipped.append((e.base, "; ".join(e.say) + " (this shape no longer exists)"))
            continue
        done, lost = _replay(e, t, diagram, panels, cmp, new_ids)
        if done:
            applied.append((e.base, "; ".join(done)))
        if lost:
            skipped.append((e.base, "; ".join(lost)))
    # new members of a series restyled as a whole get the same style
    series = {}
    for b in base:
        series.setdefault((b.path, _stem(b.name), b.kind), []).append(b)
    by_base = {id(e.base): e for e in cmp["edits"]}
    for x in fresh:
        old = series.get((x.path, _stem(x.name), x.kind)) or []
        es = [by_base.get(id(b)) for b in old]
        if es and all(es) and len({e.style_key() for e in es}) == 1 and (es[0].fill or es[0].line or es[0].run_changes):
            _copy_style(es[0], x)
            _copy_runs(es[0], x)
            applied.append((x, "new, styled like the rest of its series"))
    # a whole series deleted by hand (all grid lines, say) stays deleted if the new data have more of it
    removed = {id(b) for b in cmp["deleted"]}
    for x in fresh:
        old = series.get((x.path, _stem(x.name), x.kind)) or []
        if len(old) > 1 and _stem(x.name) not in (x.name, "Text") and all(id(b) in removed for b in old):
            x.el.getparent().remove(x.el)
    for b in cmp["deleted"]:
        t = twin.get(id(b))
        if t is not None and t.el.getparent() is not None:
            t.el.getparent().remove(t.el)
            applied.append((b, "deleted"))

    # 3. shapes added by hand
    _insert_additions(additions, cmp, twin, tree, report)
    _tidy(tree, slide, new_names, cmp)
    report["applied"] += _condense(applied)
    report["skipped"] += _condense(skipped)
    prs.save(out_pptx)
    return report


def _replay(e, t, diagram, panels, cmp, new_ids):
    """Apply one Edit to its counterpart t in the new slide. Returns (done, lost) descriptions."""
    done, lost = [], []
    fo, fn = e.base.fill(), e.mine.fill()
    if e.fill or e.line or e.effects:
        _copy_style(e, t)
        done += ([_say_fill(fo, fn)] if e.fill else []) + ([_say_line(e.base.line(), e.mine.line())] if e.line else []) \
            + (["effect added"] if e.effects else [])
    wb, wt = e.base.text()[0], t.text()[0]
    if e.words or e.run_changes:
        body, src = t.el.find("p:txBody", NS), e.mine.el.find("p:txBody", NS)
        if wb == wt and (body is not None or src is not None) and e.base.kind != "graphicFrame":
            if body is not None:
                body.getparent().remove(body)
            if src is not None:
                src = copy.deepcopy(src)
                t.el.append(src)
            done.append(next((s for s in e.say if s.startswith("text ")), "text format"))
        else:
            if e.run_changes:
                _copy_runs(e, t)
                done.append("text format")
            if e.words:
                lost.append(f"text {_short(wb)} -> {_short(e.mine.text()[0])} (the script now writes {_short(wt)})")
    if e.reglued:
        dst = t.el.find(".//p:cNvCxnSpPr", NS)
        names = _names(cmp["mine"])
        for c in list(dst):
            dst.remove(c)
        for c in e.mine.el.find(".//p:cNvCxnSpPr", NS):
            c = copy.deepcopy(c)
            if c.get("id") in names and names[c.get("id")] in new_ids:
                c.set("id", new_ids[names[c.get("id")]])
                dst.append(c)
        done.append("connected to other shapes")
    if (e.move or e.reshape or e.reglued) and t.box:
        moved_by_panel = [d for p, d in panels.items() if e.base.path[:len(p)] == p]
        same = all(abs(a - b) <= 4000 for a, b in zip(t.box, e.base.box)) and t.geometry() == e.base.geometry() \
            and t.turn == e.base.turn
        if moved_by_panel and not e.reshape:
            pass
        elif same or e.reglued:
            for g in (("custGeom", "prstGeom") if e.reshape or t.kind == "cxnSp" else ()):
                src = e.mine.spPr.find(f"a:{g}", NS)
                if src is not None:
                    _put(t.spPr, copy.deepcopy(src))
            _set_box(t, e.mine.box, e.mine.turn)
            done.append(next((s for s in e.say if s.startswith(("moved", "resized", "rotated", "outline"))), "position"))
        elif e.move and not e.reshape and _movable(t, diagram):
            b, m = e.base.box, e.mine.box
            size = [v * (m[i] / b[i]) if b[i] > 0 and abs(m[i] - b[i]) > TOL else v for i, v in ((2, t.box[2]), (3, t.box[3]))]
            turn = e.mine.turn if e.mine.turn != e.base.turn else None
            _set_box(t, [t.box[0] + e.move[0], t.box[1] + e.move[1]] + size, turn)
            done.append(next(s for s in e.say if s.startswith(("moved", "resized", "rotated"))))
        else:
            lost.append("position or outline (it encodes data that changed; the new data are drawn)")
    if e.image:
        if t.blob == e.base.blob:
            rid = "{%s}embed" % pm.R
            t.el.find(".//a:blip", NS).set(rid, e.mine.el.find(".//a:blip", NS).get(rid))
            done.append("picture replaced")
        else:
            lost.append("replaced picture (the script now draws a different one)")
    return done, lost


def _lift_additions(cmp):
    """Topmost hand-added elements in absolute coordinates, each with its z-order predecessor."""
    new_ids = {id(x.el) for x in cmp["added"]}
    leaf_of = {id(x.el): x for x in cmp["mine"]}
    out, last = [], [None]

    def all_added(el):
        ls = [c for c in el.iter() if id(c) in leaf_of]
        return bool(ls) and all(id(c) in new_ids for c in ls)

    def rec(container, M):
        for el in container:
            tag = _tag(el)
            if tag in LEAVES:
                if id(el) in new_ids:
                    out.append((_absolute(el, M), last[0], _nv(el).get("name") or tag))
                else:
                    last[0] = leaf_of[id(el)]
            elif tag == "grpSp":
                if all_added(el):
                    out.append((_absolute(el, M), last[0], _nv(el).get("name") or "group"))
                    continue
                x = pm._xfrm(el.find("p:grpSpPr/a:xfrm", NS))
                m = M
                if x and x["chcx"] and x["chcy"]:
                    sx, sy = x["cx"] / x["chcx"], x["cy"] / x["chcy"]
                    m = (M[0] * sx, M[1] * sy, M[2] + M[0] * (x["x"] - x["chx"] * sx), M[3] + M[1] * (x["y"] - x["chy"] * sy))
                rec(el, m)
    if cmp["mine"]:
        root = cmp["mine"][0].el.getroottree().getroot().find(".//p:spTree", NS)
        rec(root, (1.0, 1.0, 0.0, 0.0))
    return out


def _absolute(el, M):
    el = copy.deepcopy(el)
    xf = next((x for x in (el.find("p:grpSpPr/a:xfrm", NS), el.find("p:spPr/a:xfrm", NS), el.find("p:xfrm", NS))
               if x is not None), None)
    if xf is not None:
        off, ext = xf.find("a:off", NS), xf.find("a:ext", NS)
        off.set("x", str(round(int(off.get("x")) * M[0] + M[2]))), off.set("y", str(round(int(off.get("y")) * M[1] + M[3])))
        ext.set("cx", str(round(int(ext.get("cx")) * M[0]))), ext.set("cy", str(round(int(ext.get("cy")) * M[1])))
    return el


def _insert_additions(additions, cmp, twin, tree, report):
    base_of = {id(m): b for b in cmp["base"] for m in [cmp["pairs"].get(id(b))] if m is not None}
    order = {id(m): k for k, m in enumerate(cmp["mine"])}
    spots = {}
    for el, prev, name in additions:
        # nearest shape below it that still exists; climb out of groups it sat on top of
        anchor = None
        below = [m for m in cmp["mine"] if prev is not None and order[id(m)] <= order[id(prev)] and id(m) in base_of]
        for m in reversed(below):
            t = twin.get(id(base_of[id(m)]))
            if t is not None and t.el.getparent() is not None:
                anchor = t.el
                break
        if anchor is None:
            at = next((k for k, c in enumerate(tree) if _tag(c) in LEAVES + ("grpSp",)), len(tree))
            tree.insert(at + spots.get("first", 0), el)
            spots["first"] = spots.get("first", 0) + 1
        else:
            while anchor.getparent() is not tree and not any(
                    _tag(s) in LEAVES + ("grpSp",) for s in anchor.itersiblings()):
                anchor = anchor.getparent()
            key = id(anchor)
            after = spots.get(key, anchor)
            after.addnext(el)
            spots[key] = el
        el.set("figstudio-added", "1")
        report["applied"].append(f"{name}: added by hand")


def _tidy(tree, slide, new_names, cmp):
    """Unique ids, connector references, group extents, unused media."""
    mine_names = _names(cmp["mine"])
    added = [el for el in tree.iter() if el.get("figstudio-added")]
    old_to_new, nodes = {}, {}
    inside = {id(c) for a in added for c in a.iter()}
    for k, c in enumerate(tree.iter("{%s}cNvPr" % pm.P)):
        new_id = str(k + 1)
        if id(c) in inside:
            old_to_new[("added", c.get("id"))] = new_id
        else:
            old_to_new[("gen", c.get("id"))] = new_id
            nodes.setdefault(c.get("name"), new_id)
        c.set("id", new_id)
    for end in list(tree.iter("{%s}stCxn" % pm.A, "{%s}endCxn" % pm.A)):
        ref = end.get("id")
        if id(end) in inside:  # drawn by hand: ids refer to the edited file
            target = old_to_new.get(("added", ref)) or nodes.get(mine_names.get(ref))
        else:
            target = old_to_new.get(("gen", ref))
        if target:
            end.set("id", target)
        else:
            end.getparent().remove(end)
    for el in added:
        del el.attrib["figstudio-added"]

    def fit(g):
        boxes = []
        for c in g:
            tag = _tag(c)
            if tag == "grpSp":
                b = fit(c)
            elif tag in LEAVES:
                x = pm._xfrm(c.find("p:spPr/a:xfrm", NS) if tag != "graphicFrame" else c.find("p:xfrm", NS))
                b = (x["x"], x["y"], x["x"] + x["cx"], x["y"] + x["cy"]) if x else None
            else:
                continue
            if b:
                boxes.append(b)
        if not boxes:
            return None
        b = (min(q[0] for q in boxes), min(q[1] for q in boxes), max(q[2] for q in boxes), max(q[3] for q in boxes))
        xf = g.find("p:grpSpPr/a:xfrm", NS)
        if xf is None:
            return b
        x = pm._xfrm(xf)
        if (x["x"], x["y"], x["cx"], x["cy"]) != (x["chx"], x["chy"], x["chcx"], x["chcy"]):  # hand-made, scaled group
            return (x["x"], x["y"], x["x"] + x["cx"], x["y"] + x["cy"])
        for t, (u, v) in (("off", b[:2]), ("chOff", b[:2])):
            xf.find(f"a:{t}", NS).set("x", str(u)), xf.find(f"a:{t}", NS).set("y", str(v))
        for t in ("ext", "chExt"):
            xf.find(f"a:{t}", NS).set("cx", str(max(1, b[2] - b[0]))), xf.find(f"a:{t}", NS).set("cy", str(max(1, b[3] - b[1])))
        return b
    for g in [c for c in tree if _tag(c) == "grpSp"]:
        fit(g)
    for g in list(tree.iter("{%s}grpSp" % pm.P)):  # emptied by deletions
        if not any(_tag(c) in LEAVES for c in g.iter()) and g.getparent() is not None:
            g.getparent().remove(g)
    used = {v for el in tree.iter() for k, v in el.attrib.items() if k.startswith("{%s}" % pm.R)}
    for rid, rel in list(slide.part.rels.items()):
        if rel.reltype.endswith("/image") and rid not in used:
            slide.part.drop_rel(rid)
