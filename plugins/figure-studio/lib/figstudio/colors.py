"""Colour science: sRGB <-> CIELAB, CIEDE2000, colour-vision-deficiency simulation, contrast."""
import math

import numpy as np

# Machado, Oliveira & Fernandes (2009), severity 1.0, applied in linear RGB.
_CVD = {
    "protan": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
    "deutan": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
    "tritan": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]),
}


def to_rgb(c):
    """Accept '#rrggbb', (r,g,b) in 0..1 or 0..255, or a matplotlib colour name."""
    if isinstance(c, str):
        if c.startswith("#") and len(c) in (7, 9):
            return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
        from matplotlib.colors import to_rgb as _m
        return _m(c)
    c = tuple(c[:3])
    return tuple(v / 255 for v in c) if max(c) > 1 else c


def to_hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(max(0, min(1, v)) * 255)) for v in rgb[:3])


def _lin(v):
    v = np.asarray(v, float)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def _delin(v):
    v = np.clip(np.asarray(v, float), 0, 1)
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def lab(c):
    r = _lin(to_rgb(c))
    M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    x, y, z = (M @ r) / np.array([0.95047, 1.0, 1.08883])
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def de2000(c1, c2):
    """CIEDE2000 colour difference between two colours."""
    L1, a1, b1 = lab(c1)
    L2, a2, b2 = lab(c2)
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    if C1p * C2p == 0:
        dh = 0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbp = (h1p + h2p) / 2
    else:
        hbp = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    dth = 30 * math.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dth)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def simulate(c, kind):
    """Simulate how colour c looks with protan/deutan/tritan deficiency, or 'gray'."""
    rgb = np.array(to_rgb(c))
    if kind == "gray":
        L = lab(c)[0]
        return (L / 100,) * 3 if L > 0 else (0, 0, 0)
    return tuple(_delin(_CVD[kind] @ _lin(rgb)))


def min_pairwise(colors, kind=None):
    """Smallest CIEDE2000 between any two colours, optionally after CVD simulation."""
    cs = [simulate(c, kind) if kind else to_rgb(c) for c in colors]
    best, pair = float("inf"), None
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)):
            d = de2000(cs[i], cs[j])
            if d < best:
                best, pair = d, (i, j)
    return best, pair


def luminance(c):
    r, g, b = _lin(to_rgb(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(c1, c2):
    """WCAG 2 contrast ratio."""
    l1, l2 = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def tint(c, amount):
    """Mix colour with white (amount 0..1); used for diagram fills and bands."""
    r = to_rgb(c)
    return tuple(1 - (1 - v) * (1 - amount) for v in r)


def shade(c, amount):
    r = to_rgb(c)
    return tuple(v * (1 - amount) for v in r)


def text_on(c):
    """Black or white text, whichever contrasts more with background c."""
    return "#000000" if contrast(c, "#000000") >= contrast(c, "#ffffff") else "#ffffff"
