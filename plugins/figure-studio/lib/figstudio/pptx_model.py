"""Read a PowerPoint slide into a flat list of drawable primitives in slide coordinates.

Used twice: to fingerprint a slide (did the user change anything that shows?) and to
redraw an edited slide without PowerPoint. Handles what figstudio writes (freeforms, text
boxes, pictures, groups, tables) and what people commonly add by hand (preset shapes,
connectors and arrows, theme colours, shape styles).
"""
import colorsys
import hashlib
import json
import math

import numpy as np

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"a": A, "p": P, "r": R}
EMU_PT = 12700.0

DEFAULT_THEME = {"dk1": "000000", "lt1": "FFFFFF", "dk2": "44546A", "lt2": "E7E6E6", "accent1": "4472C4",
                 "accent2": "ED7D31", "accent3": "A5A5A5", "accent4": "FFC000", "accent5": "5B9BD5",
                 "accent6": "70AD47", "hlink": "0563C1", "folHlink": "954F72"}
ALIAS = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}


def _q(tag):
    pre, t = tag.split(":")
    return "{%s}%s" % (NS[pre], t)


def theme_colors(slide):
    """Theme colour scheme of the slide's master, falling back to the Office default."""
    try:
        master = slide.slide_layout.slide_master
        for rel in master.part.rels.values():
            if rel.reltype.endswith("/theme"):
                from lxml import etree
                root = etree.fromstring(rel.target_part.blob)
                cs = root.find(".//a:clrScheme", NS)
                out = {}
                for el in cs:
                    name = el.tag.split("}")[1]
                    c = el[0]
                    out[name] = c.get("val") if c.tag.endswith("srgbClr") else c.get("lastClr", "000000")
                return {**DEFAULT_THEME, **out}
    except Exception:
        pass
    return dict(DEFAULT_THEME)


def _apply_mods(rgb, el):
    r, g, b = rgb
    alpha = 1.0
    for m in el:
        tag = m.tag.split("}")[1]
        v = int(m.get("val", "100000")) / 100000
        if tag == "alpha":
            alpha = v
        elif tag in ("lumMod", "lumOff"):
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            l = l * v if tag == "lumMod" else min(1, l + v)
            r, g, b = colorsys.hls_to_rgb(h, l, s)
        elif tag == "shade":
            r, g, b = r * v, g * v, b * v
        elif tag == "tint":
            r, g, b = 1 - (1 - r) * v, 1 - (1 - g) * v, 1 - (1 - b) * v
    return (r, g, b), alpha


def parse_color(el, theme, placeholder=None):
    """A colour choice element (srgbClr, schemeClr, ...) -> ((r,g,b), alpha) or None."""
    if el is None:
        return None
    for c in el:
        tag = c.tag.split("}")[1]
        if tag == "srgbClr":
            hx = c.get("val")
        elif tag == "schemeClr":
            v = c.get("val")
            if v == "phClr" and placeholder is not None:
                return placeholder
            hx = theme.get(ALIAS.get(v, v), "000000")
        elif tag == "sysClr":
            hx = c.get("lastClr", "000000")
        elif tag == "prstClr":
            from matplotlib.colors import to_hex
            try:
                hx = to_hex(c.get("val")).lstrip("#")
            except ValueError:
                hx = "000000"
        else:
            continue
        rgb = tuple(int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4))
        return _apply_mods(rgb, c)
    return None


def _fill(spPr, style, theme):
    """Fill of a shape: None (no fill) or dict."""
    if spPr is not None:
        for f in spPr:
            tag = f.tag.split("}")[1]
            if tag == "noFill":
                return None
            if tag == "solidFill":
                c = parse_color(f, theme)
                return {"rgb": c[0], "a": c[1]} if c else None
            if tag == "gradFill":
                gs = f.find(".//a:gs", NS)
                c = parse_color(gs, theme) if gs is not None else None
                return {"rgb": c[0], "a": c[1]} if c else None
            if tag == "pattFill":
                bg = parse_color(f.find("a:bgClr", NS), theme)
                fg = parse_color(f.find("a:fgClr", NS), theme)
                return {"rgb": bg[0] if bg else (1, 1, 1), "a": bg[1] if bg else 1, "patt": f.get("prst"),
                        "fg": fg[0] if fg else (0, 0, 0)}
            if tag == "blipFill":
                return {"rgb": (0.9, 0.9, 0.9), "a": 1}
    if style is not None:
        ref = style.find("a:fillRef", NS)
        if ref is not None and ref.get("idx", "0") != "0":
            c = parse_color(ref, theme)
            return {"rgb": c[0], "a": c[1]} if c else None
    return None


DASHES = {"dash": (4, 3), "dashDot": (4, 3, 1, 3), "lgDash": (8, 3), "lgDashDot": (8, 3, 1, 3),
          "lgDashDotDot": (8, 3, 1, 3, 1, 3), "sysDash": (3, 1), "sysDot": (1, 1), "sysDashDot": (3, 1, 1, 1),
          "sysDashDotDot": (3, 1, 1, 1, 1, 1), "dot": (1, 3)}


def _line(spPr, style, theme, is_line_shape=False):
    ln = spPr.find("a:ln", NS) if spPr is not None else None
    color, width = None, None
    ref = style.find("a:lnRef", NS) if style is not None else None
    if ref is not None and ref.get("idx", "0") != "0":
        c = parse_color(ref, theme)
        if c:
            color = c
            width = {"1": 6350, "2": 12700, "3": 19050}.get(ref.get("idx"), 12700)
    dash, head, tail, cap, small = None, None, None, "flat", False
    if ln is not None:
        if ln.get("w"):
            width = int(ln.get("w"))
        cap = ln.get("cap", "flat")
        for f in ln:
            tag = f.tag.split("}")[1]
            if tag == "noFill":
                return None
            if tag == "solidFill":
                color = parse_color(f, theme)
            elif tag == "gradFill":
                gs = f.find(".//a:gs", NS)
                color = parse_color(gs, theme) if gs is not None else color
            elif tag == "prstDash":
                v = f.get("val")
                dash = None if v == "solid" else ("prst", v)
            elif tag == "custDash":
                dash = ("cust", tuple((int(d.get("d")), int(d.get("sp"))) for d in f.findall("a:ds", NS)))
            elif tag == "headEnd" and f.get("type", "none") != "none":
                head, small = f.get("type"), f.get("len") == "sm"
            elif tag == "tailEnd" and f.get("type", "none") != "none":
                tail, small = f.get("type"), f.get("len") == "sm"
    if color is None:
        if is_line_shape:
            color = ((0, 0, 0), 1.0)
        else:
            return None
    if width is None:
        width = 9525
    out = {"rgb": color[0], "a": color[1], "w": width / EMU_PT, "dash": dash, "head": head, "tail": tail, "cap": cap}
    if small:
        out["small_head"] = True
    return out


class Affine:
    """3x3 affine for slide coordinates (EMU, y down)."""

    def __init__(self, m=None):
        self.m = np.eye(3) if m is None else m

    def __matmul__(self, other):
        return Affine(self.m @ other.m)

    def apply(self, pts):
        pts = np.asarray(pts, float).reshape(-1, 2)
        return (np.c_[pts, np.ones(len(pts))] @ self.m.T)[:, :2]

    @staticmethod
    def translate(x, y):
        return Affine(np.array([[1, 0, x], [0, 1, y], [0, 0, 1.0]]))

    @staticmethod
    def scale(sx, sy):
        return Affine(np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1.0]]))

    @staticmethod
    def rotate(deg, cx, cy):
        t = math.radians(deg)
        c, s = math.cos(t), math.sin(t)
        return (Affine.translate(cx, cy) @ Affine(np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]]))
                @ Affine.translate(-cx, -cy))

    def angle(self):
        return math.degrees(math.atan2(self.m[1, 0], self.m[0, 0]))


def _xfrm(el):
    """(x, y, cx, cy, rot_deg, flipH, flipV, chOff, chExt) of an a:xfrm / p:xfrm element."""
    if el is None:
        return None
    off, ext = el.find("a:off", NS), el.find("a:ext", NS)
    if off is None or ext is None:
        return None
    ch_off, ch_ext = el.find("a:chOff", NS), el.find("a:chExt", NS)
    return dict(x=int(off.get("x")), y=int(off.get("y")), cx=int(ext.get("cx")), cy=int(ext.get("cy")),
                rot=int(el.get("rot", "0")) / 60000, fh=el.get("flipH") == "1", fv=el.get("flipV") == "1",
                chx=int(ch_off.get("x")) if ch_off is not None else None,
                chy=int(ch_off.get("y")) if ch_off is not None else None,
                chcx=int(ch_ext.get("cx")) if ch_ext is not None else None,
                chcy=int(ch_ext.get("cy")) if ch_ext is not None else None)


def _box_affine(x):
    """Unit box (0..1) -> slide coordinates, with flips and rotation about the centre."""
    cx, cy = x["x"] + x["cx"] / 2, x["y"] + x["cy"] / 2
    m = Affine.translate(x["x"], x["y"]) @ Affine.scale(x["cx"], x["cy"])
    if x["fh"] or x["fv"]:
        m = Affine.translate(cx, cy) @ Affine.scale(-1 if x["fh"] else 1, -1 if x["fv"] else 1) @ \
            Affine.translate(-cx, -cy) @ m
    if x["rot"]:
        m = Affine.rotate(x["rot"], cx, cy) @ m
    return m


# path fill modes: amount towards black (negative) or white (positive)
SHADES = {"darken": -0.4, "darkenLess": -0.2, "lighten": 0.4, "lightenLess": 0.2}


def _cust_paths(geom):
    """custGeom -> list of (subpaths, w, h, fill, stroke); subpath = list of (op, pts)."""
    out = []
    for p in geom.findall(".//a:path", NS):
        w, h = int(p.get("w", "0")) or 1, int(p.get("h", "0")) or 1
        cmds = []
        for c in p:
            tag = c.tag.split("}")[1]
            pts = [(int(pt.get("x")), int(pt.get("y"))) for pt in c.findall("a:pt", NS)]
            if tag in ("moveTo", "lnTo", "cubicBezTo", "quadBezTo"):
                cmds.append((tag, pts))
            elif tag == "close":
                cmds.append(("close", []))
        d = dict(cmds=cmds, w=w, h=h, fill=p.get("fill", "norm") != "none", stroke=p.get("stroke", "1") != "0")
        if p.get("fill") in SHADES:
            d["shade"] = p.get("fill")
        out.append(d)
    return out


def _preset_paths(prst, adj):
    """Unit-box outlines for common preset shapes: list of (cmds) with coordinates in 0..1."""
    def poly(pts, close=True):
        c = [("moveTo", [pts[0]])] + [("lnTo", [p]) for p in pts[1:]]
        return c + ([("close", [])] if close else [])
    k = 0.5523
    ellipse = [("moveTo", [(1, .5)]), ("cubicBezTo", [(1, .5 + k / 2), (.5 + k / 2, 1), (.5, 1)]),
               ("cubicBezTo", [(.5 - k / 2, 1), (0, .5 + k / 2), (0, .5)]),
               ("cubicBezTo", [(0, .5 - k / 2), (.5 - k / 2, 0), (.5, 0)]),
               ("cubicBezTo", [(.5 + k / 2, 0), (1, .5 - k / 2), (1, .5)]), ("close", [])]
    if prst in ("ellipse", "flowChartConnector"):
        return ellipse, True
    if prst in ("line", "straightConnector1", "bentConnector2", "bentConnector3", "curvedConnector3"):
        if prst == "bentConnector3":
            a = adj.get("adj1", 50000) / 100000
            return poly([(0, 0), (a, 0), (a, 1), (1, 1)], close=False), False
        if prst == "bentConnector2":
            return poly([(0, 0), (1, 0), (1, 1)], close=False), False
        if prst == "curvedConnector3":
            return [("moveTo", [(0, 0)]), ("cubicBezTo", [(.5, 0), (.5, 1), (1, 1)])], False
        return poly([(0, 0), (1, 1)], close=False), False
    if prst == "triangle":
        return poly([(.5, 0), (1, 1), (0, 1)]), True
    if prst in ("diamond", "flowChartDecision"):
        return poly([(.5, 0), (1, .5), (.5, 1), (0, .5)]), True
    if prst in ("parallelogram", "flowChartInputOutput"):
        return poly([(.25, 0), (1, 0), (.75, 1), (0, 1)]), True
    if prst == "hexagon":
        return poly([(.25, 0), (.75, 0), (1, .5), (.75, 1), (.25, 1), (0, .5)]), True
    if prst in ("rightArrow", "leftArrow"):
        pts = [(0, .25), (.6, .25), (.6, 0), (1, .5), (.6, 1), (.6, .75), (0, .75)]
        if prst == "leftArrow":
            pts = [(1 - x, y) for x, y in pts]
        return poly(pts), True
    if prst in ("upArrow", "downArrow"):
        pts = [(.25, 1), (.25, .4), (0, .4), (.5, 0), (1, .4), (.75, .4), (.75, 1)]
        if prst == "downArrow":
            pts = [(x, 1 - y) for x, y in pts]
        return poly(pts), True
    if prst in ("chevron", "homePlate"):
        pts = [(0, 0), (.8, 0), (1, .5), (.8, 1), (0, 1)] + ([(.2, .5)] if prst == "chevron" else [])
        return poly(pts), True
    if prst in ("roundRect", "flowChartAlternateProcess", "snipRoundRect", "round2SameRect"):
        r = min(.5, adj.get("adj", 16667) / 100000)
        return ("roundrect", r), True
    if prst == "can":
        return poly([(0, .1), (0, .9), (.5, 1), (1, .9), (1, .1), (.5, 0)]), True
    return poly([(0, 0), (1, 0), (1, 1), (0, 1)]), True


def _text(txBody, theme, style_font_color, xf):
    if txBody is None:
        return None
    body = txBody.find("a:bodyPr", NS)
    paras = []
    for p in txBody.findall("a:p", NS):
        ppr = p.find("a:pPr", NS)
        algn = ppr.get("algn", "l") if ppr is not None else "l"
        runs = []
        for r in p:
            tag = r.tag.split("}")[1]
            if tag not in ("r", "fld"):
                if tag == "br":
                    runs.append({"t": "\n"})
                continue
            t = r.find("a:t", NS)
            rpr = r.find("a:rPr", NS)
            run = {"t": t.text or "" if t is not None else ""}
            if rpr is not None:
                run["sz"] = int(rpr.get("sz", "1800")) / 100
                run["b"] = rpr.get("b") == "1"
                run["i"] = rpr.get("i") == "1"
                run["bl"] = int(rpr.get("baseline", "0"))
                c = parse_color(rpr.find("a:solidFill", NS), theme)
                if c:
                    run["rgb"], run["a"] = c
                lat = rpr.find("a:latin", NS)
                if lat is not None:
                    run["font"] = lat.get("typeface")
            run.setdefault("sz", 18.0)
            run.setdefault("rgb", style_font_color[0] if style_font_color else (0, 0, 0))
            run.setdefault("a", style_font_color[1] if style_font_color else 1.0)
            runs.append(run)
        if not runs:
            end = p.find("a:endParaRPr", NS)
            sz = int(end.get("sz", "1800")) / 100 if end is not None else 18.0
            runs = [{"t": "", "sz": sz, "rgb": (0, 0, 0), "a": 1}]
        paras.append({"algn": algn, "runs": runs})
    if not any(r["t"].strip() for pp in paras for r in pp["runs"]):
        return None
    ins = lambda k, d: int(body.get(k, d)) if body is not None else int(d)
    return {"paras": paras, "anchor": body.get("anchor", "t") if body is not None else "t",
            "wrap": (body.get("wrap", "square") if body is not None else "square"),
            "ins": (ins("lIns", 91440), ins("tIns", 45720), ins("rIns", 91440), ins("bIns", 45720)),
            "vert": body.get("vert") if body is not None else None}


def walk(slide):
    """Yield primitives (dicts) in z-order with absolute slide coordinates (EMU).

    "els" holds the XML elements from the outermost group down to the shape itself.
    """
    theme = theme_colors(slide)
    rels = slide.part.rels

    def rec(container, M, path, up):
        for el in container:
            els = up + (el,)
            tag = el.tag.split("}")[1]
            nv = el.find(".//p:cNvPr", NS)
            name = nv.get("name", "") if nv is not None else ""
            if tag == "grpSp":
                x = _xfrm(el.find("p:grpSpPr/a:xfrm", NS))
                G = M
                if x and x["chcx"] and x["chcy"]:
                    sx, sy = x["cx"] / x["chcx"], x["cy"] / x["chcy"]
                    inner = Affine.translate(x["x"], x["y"]) @ Affine.scale(sx, sy) @ Affine.translate(-x["chx"], -x["chy"])
                    cx, cy = x["x"] + x["cx"] / 2, x["y"] + x["cy"] / 2
                    if x["fh"] or x["fv"]:
                        inner = Affine.translate(cx, cy) @ Affine.scale(-1 if x["fh"] else 1, -1 if x["fv"] else 1) \
                            @ Affine.translate(-cx, -cy) @ inner
                    if x["rot"]:
                        inner = Affine.rotate(x["rot"], cx, cy) @ inner
                    G = M @ inner
                yield from rec(el, G, path + [name], els)
            elif tag in ("sp", "cxnSp"):
                spPr = el.find("p:spPr", NS)
                style = el.find("p:style", NS)
                x = _xfrm(spPr.find("a:xfrm", NS)) if spPr is not None else None
                if x is None:
                    continue
                box = M @ _box_affine(x)
                geom_c = spPr.find("a:custGeom", NS)
                geom_p = spPr.find("a:prstGeom", NS)
                prst = geom_p.get("prst") if geom_p is not None else ("cust" if geom_c is not None else "rect")
                is_line = prst in ("line", "straightConnector1", "bentConnector2", "bentConnector3", "curvedConnector3")
                fill = None if is_line else _fill(spPr, style, theme)
                line = _line(spPr, style, theme, is_line_shape=is_line)
                font_ref = style.find("a:fontRef", NS) if style is not None else None
                font_color = parse_color(font_ref, theme) if font_ref is not None else None
                prim = dict(kind="shape", name=name, group=path, els=els, prst=prst, fill=fill, line=line,
                            box=box.m.tolist(), w=x["cx"], h=x["cy"])
                if geom_c is not None:
                    prim["paths"] = [dict(p, cmds=[(op, [(px / p["w"], py / p["h"]) for px, py in pts])
                                                   for op, pts in p["cmds"]]) for p in _cust_paths(geom_c)]
                else:
                    adj = {g.get("name"): int(g.get("fmla", "val 0").split()[-1])
                           for g in (geom_p.findall("a:avLst/a:gd", NS) if geom_p is not None else [])}
                    cmds, closed = _preset_paths(prst, adj)
                    prim["paths"] = [dict(cmds=cmds, w=1, h=1, fill=closed, stroke=True)]
                if fill is not None or line is not None:
                    yield prim
                txt = _text(el.find("p:txBody", NS), theme, font_color, x)
                if txt:
                    yield dict(kind="text", name=name, group=path, els=els, box=box.m.tolist(), w=x["cx"], h=x["cy"],
                               angle=box.angle(), **txt)
            elif tag == "pic":
                x = _xfrm(el.find("p:spPr/a:xfrm", NS))
                blip = el.find(".//a:blip", NS)
                if x is None or blip is None:
                    continue
                rid = blip.get("{%s}embed" % R)
                blob = rels[rid].target_part.blob if rid in rels else b""
                yield dict(kind="image", name=name, group=path, els=els, box=(M @ _box_affine(x)).m.tolist(),
                           w=x["cx"], h=x["cy"], sha=hashlib.sha1(blob).hexdigest(), blob=blob)
            elif tag == "graphicFrame":
                x = _xfrm(el.find("p:xfrm", NS))
                tbl = el.find(".//a:tbl", NS)
                if x is None or tbl is None:
                    continue
                yield dict(kind="table", name=name, group=path, els=els, box=(M @ _box_affine(x)).m.tolist(),
                           w=x["cx"], h=x["cy"], **_table(tbl, theme))

    yield from rec(slide.shapes._spTree, Affine(), [], ())


def _table(tbl, theme):
    cols = [int(g.get("w")) for g in tbl.findall("a:tblGrid/a:gridCol", NS)]
    rows = []
    for tr in tbl.findall("a:tr", NS):
        cells = []
        for tc in tr.findall("a:tc", NS):
            tcpr = tc.find("a:tcPr", NS)
            borders = {}
            fill = None
            if tcpr is not None:
                for side in ("lnL", "lnR", "lnT", "lnB"):
                    ln = tcpr.find(f"a:{side}", NS)
                    if ln is not None and ln.find("a:noFill", NS) is None and ln.find("a:solidFill", NS) is not None:
                        c = parse_color(ln.find("a:solidFill", NS), theme)
                        borders[side] = {"w": int(ln.get("w", "12700")) / EMU_PT, "rgb": c[0]}
                sf = tcpr.find("a:solidFill", NS)
                if sf is not None:
                    c = parse_color(sf, theme)
                    fill = {"rgb": c[0], "a": c[1]}
            txt = _text(tc.find("a:txBody", NS), theme, None, None)
            cells.append(dict(text=txt, borders=borders, fill=fill, span=int(tc.get("gridSpan", "1")),
                              hmerge=tc.get("hMerge") == "1",
                              anchor=(tcpr.get("anchor", "t") if tcpr is not None else "t"),
                              mar=(int(tcpr.get("marL", "91440")) if tcpr is not None else 91440,
                                   int(tcpr.get("marR", "91440")) if tcpr is not None else 91440)))
        rows.append(dict(h=int(tr.get("h")), cells=cells))
    return dict(cols=cols, rows=rows)


def _round(o):
    if isinstance(o, float):
        return round(o, 3)
    if isinstance(o, dict):
        return {k: _round(v) for k, v in sorted(o.items()) if k not in ("name", "group", "blob", "els")}
    if isinstance(o, (list, tuple)):
        return [_round(v) for v in o]
    return o


def describe(prim):
    """Visible content of a primitive, rounded so XML noise does not count as a change."""
    d = dict(prim)
    d["box"] = [[round(v / 127) if abs(v) > 2 else round(v, 4) for v in row] for row in d["box"]]
    d["w"], d["h"] = round(d["w"] / 127), round(d["h"] / 127)
    if d["kind"] == "text":
        merged = []
        for p in d["paras"]:
            runs = []
            for r in p["runs"]:
                key = {k: v for k, v in r.items() if k != "t"}
                if runs and runs[-1][0] == key:
                    runs[-1] = (key, runs[-1][1] + r["t"])
                else:
                    runs.append((key, r["t"]))
            merged.append({"algn": p["algn"], "runs": [dict(k, t=t) for k, t in runs]})
        d["paras"] = merged
    return _round(d)


def fingerprint(slide):
    """SHA-256 of the slide's visible content, plus per-shape descriptions."""
    items = [(p.get("name", ""), describe(p)) for p in walk(slide)]
    blob = json.dumps([d for _, d in items], sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode()).hexdigest(), items


def changed_shapes(old_items, new_items):
    """Names of shapes whose visible content differs (by position in z-order, then by name)."""
    old = {}
    for n, d in old_items:
        old.setdefault(n, []).append(json.dumps(d, sort_keys=True, default=str))
    new = {}
    for n, d in new_items:
        new.setdefault(n, []).append(json.dumps(d, sort_keys=True, default=str))
    out = []
    for n in sorted(set(old) | set(new)):
        a, b = old.get(n, []), new.get(n, [])
        if sorted(a) != sorted(b):
            if not a:
                out.append(f"added: {n or '(unnamed)'}")
            elif not b:
                out.append(f"removed: {n or '(unnamed)'}")
            else:
                out.append(f"changed: {n or '(unnamed)'}")
    return out
