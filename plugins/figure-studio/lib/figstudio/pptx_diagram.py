"""Turn a diagram's drawn shapes into real PowerPoint diagram objects.

A chart is exported shape by shape, which is what one wants for restyling. A diagram is
rearranged by hand instead, so its slide has to behave like one drawn in PowerPoint: a
node is a single shape holding its own text, and an arrow is a connector glued to the
connection sites of its two nodes, so moving a box takes the arrows along.
"""
import itertools

import numpy as np

# connection-site index of the (t, l, b, r) side for each geometry
SITES = {"ellipse": {"t": 0, "l": 2, "b": 4, "r": 6}}
FOUR = {"t": 0, "l": 1, "b": 2, "r": 3}
# where the sites of our own outlines sit, as fractions of the width and height
OUTLINE_SITES = {"io": {"t": (.5, 0), "l": (.09, .5), "b": (.5, 1), "r": (.91, .5)},
                 "encoder": {"t": (.5, .11), "l": (0, .5), "b": (.5, .89), "r": (1, .5)},
                 "decoder": {"t": (.5, .11), "l": (0, .5), "b": (.5, .89), "r": (1, .5)},
                 "default": {"t": (.5, 0), "l": (0, .5), "b": (.5, 1), "r": (1, .5)}}
ANGLE = {"t": 16200000, "l": 10800000, "b": 5400000, "r": 0}


def connection_sites_xml(kind):
    """(gdLst, cxnLst) contents for a custom outline."""
    pos = OUTLINE_SITES.get(kind, OUTLINE_SITES["default"])
    gd, cx = "", ""
    for k, side in enumerate("tlbr"):
        fx, fy = pos[side]
        gd += f'<a:gd name="cx{k}" fmla="*/ w {round(fx * 1000)} 1000"/><a:gd name="cy{k}" fmla="*/ h {round(fy * 1000)} 1000"/>'
        cx += f'<a:cxn ang="{ANGLE[side]}"><a:pos x="cx{k}" y="cy{k}"/></a:cxn>'
    return gd, cx


def site_index(prst, side):
    return SITES.get(prst, FOUR)[side]


def connector_geometry(pts):
    """Corner points (y down) of a straight, L, Z or U route -> preset connector.

    Returns dict(prst, adj, off, ext, rot, flipH, flipV) or None when no connector fits.
    """
    p = np.asarray(pts, float)
    a, b = p[0], p[-1]
    lo, d = np.minimum(a, b), np.abs(b - a)
    if len(p) == 2 or (np.ptp(p[:, 0]) < 1e-6) or (np.ptp(p[:, 1]) < 1e-6 and len(p) == 3):
        return dict(prst="straightConnector1", adj=None, off=lo, ext=d, rot=0, flipH=b[0] < a[0], flipV=b[1] < a[1])
    if len(p) not in (3, 4):
        return None
    centre = (a + b) / 2
    first_vertical = abs(p[1][0] - p[0][0]) < 1e-6
    eps = 0.1  # pt: a U-turn has no extent along its legs, and the adjustment is relative to it
    along = max(d[1] if first_vertical else d[0], eps)
    across = d[0] if first_vertical else d[1]
    rots = (90, 270) if first_vertical else (0, 180)
    leg = p[1] - p[0]
    best = None
    for rot, fh, fv in itertools.product(rots, (False, True), (False, True)):
        t = np.radians(rot)
        R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])

        def place(u, v, R=R, fh=fh, fv=fv):  # unit box -> slide, as PowerPoint does: flip, then rotate
            q = np.array([(u - .5) * (-1 if fh else 1) * along, (v - .5) * (-1 if fv else 1) * across])
            return centre + R @ q
        direction = place(1, 0) - place(0, 0)
        adj = float(leg @ direction / (direction @ direction))
        shape = [(0, 0), (1, 0), (1, 1)] if len(p) == 3 else [(0, 0), (adj, 0), (adj, 1), (1, 1)]
        err = max(np.abs(place(*u) - q).max() for u, q in zip(shape, p))
        if best is None or err < best[0] - 1e-9:
            best = (err, rot, fh, fv, adj)
    err, rot, fh, fv, adj = best
    if err > 0.3:
        return None
    ext = np.array([along, across])
    return dict(prst="bentConnector2" if len(p) == 3 else "bentConnector3",
                adj=None if len(p) == 3 else int(round(adj * 100000)), off=centre - ext / 2, ext=ext,
                rot=rot, flipH=fh, flipV=fv)


def restructure(tree, meta, node_cls):
    """Rewrite the shape tree of a diagram: flat list of nodes, connectors, groups and labels."""
    nodes, arrows = meta["nodes"], meta["arrows"]
    out = []

    def leaves(n):
        if isinstance(n, dict):
            return [n]
        return [x for c in n.children for x in leaves(c)]

    def visit(n):
        name = n.get("name", "") if isinstance(n, dict) else n.name
        if name in arrows and arrows[name]["pts"] is not None:
            a = arrows[name]
            line = next(x for x in leaves(n) if x["type"] == "path")
            out.append(dict(line, kind="connector", arrow=a, name=name))
            return
        ls = leaves(n)
        shapes, texts = [x for x in ls if x["type"] == "path"], [x for x in ls if x["type"] == "text"]
        others = [x for x in ls if x["type"] == "image"]
        info = nodes.get(name)
        single = (info is not None and info["kind"] not in ("tensor", "image", "tokens") and not info.get("composite")) or name.startswith("group ") \
            or name.endswith(" label")
        if single and not others and (shapes or info) and (texts or shapes) and len(shapes) <= 2:
            out.append(dict(type="path", kind="node", name=name, outline=info["kind"] if info else "box",
                            shape=shapes[0] if shapes else None, lid=shapes[1] if len(shapes) == 2 else None,
                            texts=texts, box=info["box"] if info else None))
            return
        if isinstance(n, dict) or name in nodes or name in arrows or name.startswith("key "):
            for part in shapes:
                if info and part.get("name") == "layer0":
                    part["outline"] = info["kind"]
            if info and info.get("composite") and texts:  # the label belongs to the box, so it is retyped as one text
                n.children = [dict(c, kind="node", shape=c, lid=None, texts=texts, box=info["box"])
                              if isinstance(c, dict) and c.get("name") == "layer0" else c
                              for c in n.children if not all(x["type"] == "text" for x in leaves(c))]
            out.append(n)
            return
        for c in n.children:
            visit(c)
    visit(tree)
    root = node_cls("root", "Figure")
    root.children = out
    return root
