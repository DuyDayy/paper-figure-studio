"""Find published method figures to look at before drawing one.

The index is the metadata of the Top-Conf Paper Figure Gallery
(github.com/qwdwqfwq/topconf-paper-figure-gallery, about 5,600 figures from ICLR, ICML, NeurIPS,
CVPR, ACL and AAAI papers). It is downloaded once and searched on this machine, so the
description of an unpublished paper is never sent anywhere.

The figures belong to the authors and publishers of the papers. Look at them for layout ideas;
do not copy, trace or redistribute them.
"""
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request

RAW = "https://raw.githubusercontent.com/qwdwqfwq/topconf-paper-figure-gallery/main/"
KINDS = ("architecture", "conceptual", "framework", "pipeline", "taxonomy", "teaser")
STOP = set("a an and are as at based by can do for from how in into is it its of on or our that the their this to "
           "towards toward using via we what when where which with without new method model models paper approach".split())


def _cache():
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "figstudio", "figure1_index.json")


def _get(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "figstudio"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{url} is larger than expected")
    return data


def load(refresh=False):
    """The index as a list of dicts. $FIGSTUDIO_GALLERY names a local figures.json to use instead."""
    path = os.environ.get("FIGSTUDIO_GALLERY") or _cache()
    if not os.environ.get("FIGSTUDIO_GALLERY") and (refresh or not os.path.exists(path)):
        data = _get(RAW + "data/figures.json", 40_000_000)
        json.loads(data)  # never cache a broken download
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _words(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP or len(w) < 2:
            continue
        for end in ("ization", "ations", "ation", "ing", "ers", "er", "ies", "es", "s", "ed", "y"):
            if w.endswith(end) and len(w) - len(end) >= 4:
                w = w[:-len(end)]
                break
        out.append(w)
    return out


def tier_of(x):
    return "best" if x.get("award") else x.get("tier")


def search(query="", kind=None, venue=None, year=None, tier=None, n=8, index=None):
    """Best matches first. The query is matched against paper titles (the index has no abstracts)."""
    index = load() if index is None else index
    docs = [set(_words(x["title"])) for x in index]
    want = list(dict.fromkeys(_words(query)))
    df = {w: sum(w in d for d in docs) for w in want}
    hits = []
    for x, d in zip(index, docs):
        if (kind and x.get("pattern") != kind) or (venue and x.get("venue") != venue.lower()) \
                or (year and x.get("year") != int(year)) or (tier and tier_of(x) != tier):
            continue
        found = [w for w in want if w in d]
        if want and not found:
            continue
        # rare words count more, and titles matching several words beat one rare word
        s = sum(math.log(1 + len(index) / df[w]) for w in found) * len(found) / max(1, len(want))
        hits.append((s + {"best": .3, "oral": .2, "spotlight": .1}.get(tier_of(x), 0), x.get("year", 0), x["id"], x))
    hits.sort(key=lambda h: (-h[0], -h[1], h[2]))
    return [h[3] for h in hits[:n]]


def image_url(x):
    p = x["image"]
    if not re.fullmatch(r"images/[\w./-]+\.(jpg|jpeg|png|webp)", p, re.I) or ".." in p:
        raise ValueError(f"unexpected image path {p!r}")
    return RAW + urllib.parse.quote(p)


def fetch(items, folder):
    """Download the figures for viewing, with a SOURCES.md naming each paper. Returns the paths."""
    os.makedirs(folder, exist_ok=True)
    out, lines = [], ["# Reference figures", "", "For looking at only. Each figure belongs to the authors or publisher of its paper;",
                      "do not copy, trace or redistribute it, and keep this folder out of version control.", ""]
    for x in items:
        url = image_url(x)
        name = re.sub(r"[^\w.-]", "_", x["id"])[:80] + os.path.splitext(url)[1].lower()
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            data = _get(url, 30_000_000)
            if not data.startswith((b"\xff\xd8", b"\x89PNG", b"RIFF")):
                raise ValueError(f"{url} is not an image")
            with open(path, "wb") as f:
                f.write(data)
            time.sleep(0.1)
        out.append(path)
        lines.append(f"- `{name}`: {' '.join(x['title'].split())} ({x['venue'].upper()} {x['year']}), {x['paper']}")
    with open(os.path.join(folder, "SOURCES.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(folder, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("*\n")
    return out
