"""Small line icons for illustrated diagrams, drawn as paths so they stay editable everywhere.

Each icon lives on a 24 x 24 grid (y up) and is a list of (path, role):
body = tinted fill, paper = white fill, solid = accent fill without outline, line = outline only.
"""
import numpy as np
from matplotlib.path import Path

K = 0.5523  # circle by four cubic curves


def _poly(pts, r=0, closed=True):
    """Polygon or polyline; r rounds the corners of a polygon."""
    pts = [np.array(p, float) for p in pts]
    if not r:
        return Path(pts + pts[:1] * closed, [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY] * closed)
    v, c = [], []
    for i, p in enumerate(pts):
        a, b = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p
        q = min(r, np.hypot(*a) / 2, np.hypot(*b) / 2)
        a, b = p + a / np.hypot(*a) * q, p + b / np.hypot(*b) * q
        v += [a, a + (p - a) * K, b + (p - b) * K, b]
        c += [Path.LINETO if i else Path.MOVETO] + [Path.CURVE4] * 3
    return Path(v + [v[0]], c + [Path.CLOSEPOLY])


def _rect(x, y, w, h, r=0):
    return _poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], r)


def _oval(x, y, rx, ry=None):
    ry = rx if ry is None else ry
    v = [(1, 0), (1, K), (K, 1), (0, 1), (-K, 1), (-1, K), (-1, 0), (-1, -K), (-K, -1), (0, -1), (K, -1), (1, -K), (1, 0), (1, 0)]
    return Path(np.array(v) * (rx, ry) + (x, y), [Path.MOVETO] + [Path.CURVE4] * 12 + [Path.CLOSEPOLY])


def _arc(x, y, rx, ry, a, b):
    p = Path.arc(a, b)
    return Path(p.vertices * (rx, ry) + (x, y), p.codes)


def _lines(*polylines):
    return Path.make_compound_path(*[_poly(p, closed=False) for p in polylines])


def _sheet(dx=0, dy=0):
    p = np.array([(5, 2), (5, 22), (15, 22), (19, 18), (19, 2)]) + (dx, dy)
    return _poly(p), _poly(np.array([(15, 22), (15, 18), (19, 18)]) + (dx, dy))


def _gear():
    t = np.arange(8) * np.pi / 4
    v = [r * np.array([np.cos(a + d), np.sin(a + d)]) + 12 for a in t for r, d in ((7.6, -.24), (10.6, -.17), (10.6, .17), (7.6, .24))]
    return _poly(v)


def _pan(x):
    half = _arc(x, 10.5, 3.6, 3.6, 180, 360)
    return Path(np.vstack([half.vertices, half.vertices[:1]]), np.append(half.codes, Path.CLOSEPOLY))


def _build():
    page, fold = _sheet()
    front, corner = _sheet(2, -1.2)
    text = [[(8, 14), (16, 14)], [(8, 10.5), (16, 10.5)], [(8, 7), (13, 7)]]
    tick = _lines([(7.6, 12), (10.8, 8.6), (16.6, 15.4)])
    return {
        "document": [(page, "paper"), (fold, "body"), (_lines(*text), "line")],
        "documents": [(_sheet(-2, 1.2)[0], "body"), (front, "paper"), (corner, "body"),
                      (_lines(*[[(a + 2, b - 1.2) for a, b in s] for s in text]), "line")],
        "database": [(Path(np.vstack([[(3.5, 19)], [(3.5, 5)], _arc(12, 5, 8.5, 3, 180, 360).vertices[1:], [(20.5, 19)], [(3.5, 19)]]),
                           [Path.MOVETO, Path.LINETO, *_arc(12, 5, 8.5, 3, 180, 360).codes[1:], Path.LINETO, Path.CLOSEPOLY]), "body"),
                     (_oval(12, 19, 8.5, 3), "paper"),
                     (Path.make_compound_path(_arc(12, 14.3, 8.5, 3, 180, 360), _arc(12, 9.6, 8.5, 3, 180, 360)), "line")],
        "search": [(_lines([(14.8, 9.2), (21, 3)]), "line"), (_oval(10, 14, 7), "body"), (_arc(10, 14, 4.2, 4.2, 100, 170), "line")],
        "chat": [(_poly([(2, 21), (22, 21), (22, 8), (12, 8), (7, 3), (7, 8), (2, 8)], 1.6), "body"),
                 (Path.make_compound_path(*[_oval(x, 14.5, 1.25) for x in (7.5, 12, 16.5)]), "solid")],
        "user": [(Path([(3.5, 2.5), (3.5, 8), (6.8, 11), (12, 11), (17.2, 11), (20.5, 8), (20.5, 2.5), (3.5, 2.5)],
                       [Path.MOVETO] + [Path.CURVE4] * 6 + [Path.CLOSEPOLY]), "body"), (_oval(12, 16.8, 4.6), "paper")],
        "agent": [(_lines([(12, 17), (12, 20)], [(2, 9), (2, 12.5)], [(22, 9), (22, 12.5)]), "line"), (_oval(12, 21, 1.4), "solid"),
                  (_rect(4.4, 4, 15.2, 13, 3.4), "body"),
                  (Path.make_compound_path(_oval(9, 11.6, 1.5), _oval(15, 11.6, 1.5)), "solid"), (_lines([(9.6, 7.6), (14.4, 7.6)]), "line")],
        "model": [(_lines(*[[(x, 2), (x, 22)] for x in (8.5, 12, 15.5)], *[[(2, y), (22, y)] for y in (8.5, 12, 15.5)]), "line"),
                  (_rect(5, 5, 14, 14, 1.6), "body"), (_rect(9, 9, 6, 6, 0.8), "solid")],
        "gear": [(_gear(), "body"), (_oval(12, 12, 3.6), "paper")],
        "code": [(_rect(2, 3.5, 20, 17, 1.8), "paper"), (_lines([(2, 16.6), (22, 16.6)]), "line"),
                 (_lines([(8.4, 13), (5.6, 10), (8.4, 7)], [(15.6, 13), (18.4, 10), (15.6, 7)], [(13.2, 13.4), (10.8, 6.6)]), "line")],
        "chart": [(_rect(5.6, 3, 4, 7), "body"), (_rect(11, 3, 4, 11), "body"), (_rect(16.4, 3, 4, 16), "solid"),
                  (_lines([(3, 21), (3, 3), (22, 3)]), "line")],
        "check": [(_oval(12, 12, 9.8), "body"), (tick, "line")],
        "idea": [(_rect(9, 2.4, 6, 5.5, 1), "paper"), (_oval(12, 14.6, 7), "body"),
                 (_lines([(12, 7.8), (12, 12.4)], [(9.6, 14.6), (12, 12.4), (14.4, 14.6)], [(9, 5.2), (15, 5.2)]), "line")],
        "globe": [(_oval(12, 12, 9.8), "body"), (Path.make_compound_path(
            _oval(12, 12, 4.4, 9.8), _lines([(2.2, 12), (21.8, 12)], [(3.6, 16.8), (20.4, 16.8)], [(3.6, 7.2), (20.4, 7.2)])), "line")],
        "shield": [(_poly([(12, 22), (20.5, 19), (20.5, 11), (12, 2), (3.5, 11), (3.5, 19)], 2), "body"), (tick, "line")],
        "scales": [(_lines([(12, 3), (12, 20.5)], [(7.5, 3), (16.5, 3)], [(4.6, 18.4), (19.4, 18.4)],
                           [(1.4, 10.5), (4.6, 18.4), (7.8, 10.5)], [(16.2, 10.5), (19.4, 18.4), (22.6, 10.5)]), "line"),
                   (_pan(4.6), "body"), (_pan(19.4), "body")],
        "clock": [(_oval(12, 12, 9.8), "body"), (_lines([(12, 18), (12, 12), (16.4, 9.4)]), "line")],
        "image": [(_rect(2, 3.5, 20, 17, 1.8), "paper"), (_poly([(3, 4.5), (9, 12.5), (13, 8), (16, 11), (21, 4.5)]), "body"),
                  (_oval(16.6, 16, 1.9), "solid")],
    }


ICONS = _build()
