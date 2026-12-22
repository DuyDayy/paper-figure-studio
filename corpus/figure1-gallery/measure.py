"""Sample 600 figures of the Top-Conf Paper Figure Gallery and measure them.

    uv run corpus/figure1-gallery/measure.py WORKDIR     # needs curl; about 85 MB, into WORKDIR

Writes pixels.jsonl next to this file. Figures stay in WORKDIR: they belong to their authors.
"""
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
import collections
import json
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

RAW = "https://raw.githubusercontent.com/qwdwqfwq/topconf-paper-figure-gallery/main/"
HERE = os.path.dirname(os.path.abspath(__file__))
SEED, PER_KIND = 20261222, 100  # the first 16 of each kind were also reviewed by eye (labels.jsonl)


def sample(index):
    rnd, by = random.Random(SEED), collections.defaultdict(list)
    for x in sorted(index, key=lambda x: x["id"]):
        by[x["pattern"]].append(x)
    return [x for kind in sorted(by) for x in rnd.sample(by[kind], PER_KIND)]


def measure(job):
    x, path = job
    im = Image.open(path).convert("RGB")
    im.thumbnail((900, 900))
    a = np.asarray(im).astype(float) / 255
    mx, mn = a.max(2), a.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    white = mn > 0.965
    hue = np.asarray(im.convert("HSV"))[..., 0].astype(int)[(sat > 0.12) & (mx > 0.35)]
    share = np.bincount(hue * 12 // 256, minlength=12) / mx.size
    return dict(id=x["id"], pattern=x["pattern"], year=x["year"], aspect=round(x["w"] / x["h"], 3),
                white=round(float(white.mean()), 3),
                pastel=round(float((~white & (mx > 0.85) & (sat > 0.03) & (sat < 0.35)).mean()), 3),
                strong=round(float(((sat >= 0.5) & (mx > 0.35)).mean()), 3), hues=int((share >= 0.01).sum()))


def main(work):
    os.makedirs(work, exist_ok=True)
    index = os.path.join(work, "figures.json")
    if not os.path.exists(index):
        subprocess.run(["curl", "-sfL", "--max-time", "120", RAW + "data/figures.json", "-o", index], check=True)
    with open(index, encoding="utf-8") as f:
        items = sample(json.load(f))
    jobs = []
    for x in items:
        if not re.fullmatch(r"images/[\w./-]+", x["image"]) or not re.fullmatch(r"[\w.-]+", x["id"]) or ".." in x["image"]:
            raise SystemExit(f"unexpected entry {x['id']!r}")
        jobs.append((x, os.path.join(work, x["id"] + ".jpg")))
    todo = [(x, p) for x, p in jobs if not os.path.exists(p)]
    if todo:
        cfg = os.path.join(work, "curl.txt")
        with open(cfg, "w", encoding="utf-8") as f:
            f.writelines(f'url = "{RAW}{x["image"]}"\noutput = "{p}"\n' for x, p in todo)
        subprocess.run(["curl", "-sfL", "--parallel", "--parallel-max", "12", "--max-time", "60", "-K", cfg], check=True)
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        rows = list(pool.map(measure, jobs, chunksize=10))
    with open(os.path.join(HERE, "pixels.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    print(f"{len(rows)} figures measured")


if __name__ == "__main__":
    main(sys.argv[1])
