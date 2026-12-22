# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10", "numpy>=1.26"]
# ///
"""Collect figure statistics from ~200 recent highly cited papers across fields.

Selection: OpenAlex works published 2023-01-01..2025-12-31, sorted by citations, in strata:
  - arXiv (source S4306400194) by OpenAlex subfield/field: CS subfields, physics, statistics,
    mathematics, economics, engineering;
  - open-access PMC articles by field: medicine, biochemistry/genetics, neuroscience, immunology,
    environment, earth, psychology, chemistry, materials, agriculture.
Figures: arXiv HTML (<figure class="ltx_figure">) and the PMC Open Access data on AWS
(pmc-oa-opendata: XML <fig> + figure images).

Per figure we store only derived data (no images, no caption text): type keywords from the
caption, panel count, aspect ratio, colour statistics from pixels, and the link to the paper.
Images are analysed in memory; a 1000-px thumbnail is cached outside the repository
(~/.cache/figstudio-corpus) for visual review and is never committed.

Usage:  uv run corpus/collect.py            (resumable; appends to corpus/*.jsonl)
        uv run corpus/collect.py --dry-run  (list selected papers only)
"""
import argparse, hashlib, html, io, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "figure-studio-corpus-study/0.1 (+https://github.com/DuyDayy/paper-figure-studio)"
ARXIV_SRC = "S4306400194"
YEARS = "from_publication_date:2023-01-01,to_publication_date:2025-12-31"
MAX_FIGS = 8
CACHE = os.environ.get("FIGSTUDIO_CACHE", os.path.expanduser("~/.cache/figstudio-corpus"))  # local only, never committed

# (label, openalex filter, target papers with figures, source)
STRATA = [
    ("cs.ai", "primary_topic.subfield.id:1702", 30, "arxiv"),
    ("cs.cv", "primary_topic.subfield.id:1707", 20, "arxiv"),
    ("cs.software", "primary_topic.subfield.id:1712", 15, "arxiv"),
    ("cs.hci", "primary_topic.subfield.id:1709", 10, "arxiv"),
    ("cs.networks", "primary_topic.subfield.id:1705", 8, "arxiv"),
    ("cs.infosys-security", "primary_topic.subfield.id:1710", 8, "arxiv"),
    ("cs.hardware", "primary_topic.subfield.id:1708", 6, "arxiv"),
    ("cs.graphics", "primary_topic.subfield.id:1704", 6, "arxiv"),
    ("eess.signal", "primary_topic.subfield.id:1711", 6, "arxiv"),
    ("robotics-control", "primary_topic.subfield.id:2207", 8, "arxiv"),
    ("physics", "primary_topic.field.id:31", 20, "arxiv"),
    ("statistics", "primary_topic.subfield.id:2613", 8, "arxiv"),
    ("mathematics", "primary_topic.field.id:26", 5, "arxiv"),
    ("economics", "primary_topic.field.id:20", 5, "arxiv"),
    ("medicine", "primary_topic.field.id:27", 12, "pmc"),
    ("biochem-genetics", "primary_topic.field.id:13", 12, "pmc"),
    ("neuroscience", "primary_topic.field.id:28", 8, "pmc"),
    ("immunology", "primary_topic.field.id:24", 5, "pmc"),
    ("environment", "primary_topic.field.id:23", 5, "pmc"),
    ("earth", "primary_topic.field.id:19", 4, "pmc"),
    ("psychology", "primary_topic.field.id:32", 4, "pmc"),
    ("chemistry", "primary_topic.field.id:16", 3, "pmc"),
    ("materials", "primary_topic.field.id:25", 3, "pmc"),
    ("agri-bio", "primary_topic.field.id:11", 3, "pmc"),
]

# caption keyword -> figure type (first match wins, ordered from specific to generic)
TYPE_RULES = [
    ("confusion-matrix", r"confusion matri"),
    ("forest-plot", r"forest plot|odds ratio|hazard ratio"),
    ("kaplan-meier", r"kaplan|survival curve"),
    ("roc-pr", r"\broc\b|precision[- ]recall|auc curve"),
    ("heatmap", r"heat ?map|correlation matri|attention map|attention weights"),
    ("violin", r"violin"),
    ("box", r"box ?plot|boxplot|box-and-whisker"),
    ("histogram", r"histogram|distribution of"),
    ("cdf", r"\bcdf\b|cumulative distribution"),
    ("scatter", r"scatter|correlation between|versus|\bvs\.?\b"),
    ("bar", r"\bbar\b|bar chart|bar plot|bars\b"),
    ("line-curve", r"curve|over time|over training|as a function of|scaling|learning rate|trend|convergence"),
    ("radar", r"radar|spider"),
    ("pie", r"\bpie\b|donut"),
    ("map", r"\bmap\b of|geographic|spatial distribution|world map"),
    ("network-graph", r"network diagram|graph of|knowledge graph|nodes and edges"),
    ("tsne-umap", r"t-?sne|umap|embedding space|pca projection"),
    ("pipeline-overview", r"overview|pipeline|framework|architecture|workflow|schematic|illustration of|diagram|design of|system"),
    ("qualitative-examples", r"example|qualitative|samples? (generated|from)|visuali[sz]ation of|case study|screenshot|prompt"),
    ("microscopy-image", r"microscop|staining|immunofluoresc|histolog|\bscale bar"),
    ("structure", r"crystal structure|cryo-?em|protein structure|molecular structure"),
    ("timeline", r"timeline|chronolog"),
    ("table-figure", r"\btable\b"),
]
TEASER = re.compile(r"overview|framework|pipeline|we propose|our (method|approach|model)|illustration|teaser|comparison of", re.I)


def get(url, binary=False, tries=3, pause=1.0):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = r.read()
                time.sleep(pause)
                return (data if binary else data.decode("utf-8", "replace")), r.geturl()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410):
                return None, url
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    return None, url


def openalex(filter_, src, per_page=60):
    f = f"{YEARS},{filter_},type:article|preprint"
    f += f",primary_location.source.id:{ARXIV_SRC}" if src == "arxiv" else ",has_pmcid:true,open_access.is_oa:true"
    url = ("https://api.openalex.org/works?" + urllib.parse.urlencode({
        "filter": f, "sort": "cited_by_count:desc", "per_page": per_page,
        "select": "id,title,publication_year,cited_by_count,ids,primary_location"}))
    txt, _ = get(url, pause=0.3)
    return json.loads(txt)["results"] if txt else []


# ---------------------------------------------------------------- figure extraction
def arxiv_figures(work):
    land = (work.get("primary_location") or {}).get("landing_page_url") or ""
    m = re.search(r"arxiv\.org/abs/([^v\s/]+)", land)
    if not m:
        return None, []
    aid = m.group(1)
    page, final = get(f"https://arxiv.org/html/{aid}")
    if not page or "ltx_figure" not in page:
        return f"https://arxiv.org/abs/{aid}", []
    figs = []
    for fm in re.finditer(r'<figure id="([^"]+)" class="ltx_figure[^"]*">(.*?)</figure>\s*(?=<|$)', page, re.S):
        fid, body = fm.group(1), fm.group(2)
        if not re.search(r"\.F\d+$", fid):
            continue  # subfigure or table
        cap = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", body, re.S)
        caption = html.unescape(re.sub(r"<[^>]+>", " ", cap.group(1))) if cap else ""
        imgs = re.findall(r'<img[^>]+src="([^"]+)"', body)
        imgs = [urllib.parse.urljoin(final, s) if not s.startswith("http") else s for s in imgs
                if not s.endswith(".svg") or "static" not in s]
        figs.append({"fig_id": fid, "caption": caption, "images": imgs[:4], "n_subimages": len(imgs)})
    return f"https://arxiv.org/abs/{aid}", figs


def pmc_figures(work):
    pmcid = (work.get("ids") or {}).get("pmcid", "")
    pmcid = "PMC" + pmcid.rstrip("/").split("/")[-1].replace("PMC", "") if pmcid else ""
    if not pmcid:
        return None, []
    meta = None
    for v in (1, 2, 3):
        txt, _ = get(f"https://pmc-oa-opendata.s3.amazonaws.com/{pmcid}.{v}/{pmcid}.{v}.json", pause=0.3)
        if txt:
            meta, ver = json.loads(txt), v
        elif meta:
            break
    if not meta or not meta.get("xml_url"):
        return f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/", []
    s3 = lambda u: "https://pmc-oa-opendata.s3.amazonaws.com/" + u.split("s3://pmc-oa-opendata/")[1].split("?")[0]
    xml, _ = get(s3(meta["xml_url"]), pause=0.3)
    if not xml:
        return None, []
    media = {os.path.basename(s3(u)): s3(u) for u in meta.get("media_urls", [])}
    figs = []
    try:
        root = ET.fromstring(xml.encode())
    except ET.ParseError:
        return None, []
    XL = "{http://www.w3.org/1999/xlink}href"
    for fig in root.iter("fig"):
        cap = fig.find("caption")
        caption = " ".join("".join(cap.itertext()).split()) if cap is not None else ""
        imgs = []
        for g in fig.iter("graphic"):
            h = g.get(XL) or ""
            for cand in (h, h + ".jpg", h + ".png", os.path.splitext(h)[0] + ".jpg"):
                if cand in media:
                    imgs.append(media[cand]); break
        figs.append({"fig_id": fig.get("id", ""), "caption": caption, "images": imgs[:2],
                     "n_subimages": len(imgs), "license": meta.get("license_code")})
    return f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/", figs


# ---------------------------------------------------------------- analysis
def classify(caption):
    c = caption.lower()
    types = [t for t, rx in TYPE_RULES if re.search(rx, c)]
    letters = set(re.findall(r"\(([a-h])\)", c)) | set(re.findall(r"(?:^|[.;]\s+)([a-h])[,|]\s", caption))
    return types, max(1, len(letters))


def srgb_to_lab(rgb):
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def kmeans(x, k, iters=12, seed=0):
    rng = np.random.default_rng(seed)
    c = x[rng.choice(len(x), size=min(k, len(x)), replace=False)]
    for _ in range(iters):
        lab = np.argmin(((x[:, None, :] - c[None]) ** 2).sum(-1), 1)
        c = np.array([x[lab == j].mean(0) if np.any(lab == j) else c[j] for j in range(len(c))])
    return c, np.bincount(lab, minlength=len(c)) / len(x)


def analyse_image(data):
    im = Image.open(io.BytesIO(data))
    w, h = im.size
    im = im.convert("RGB")
    im.thumbnail((360, 360))
    px = np.asarray(im, dtype=np.float64).reshape(-1, 3)
    mx, mn = px.max(1), px.min(1)
    chroma = mx - mn
    white = (mn > 235).mean()
    gray = ((chroma < 18) & (mn <= 235)).mean()
    colored = px[(chroma >= 30) & (mn <= 235)]
    sat = float((chroma[(chroma >= 30)] / np.maximum(mx[(chroma >= 30)], 1)).mean()) if len(colored) else 0.0
    hues, dom = 0, []
    if len(colored) >= 50:
        r, g, b = colored[:, 0], colored[:, 1], colored[:, 2]
        cmx, cmn = colored.max(1), colored.min(1)
        d = np.maximum(cmx - cmn, 1e-9)
        hue = np.where(cmx == r, ((g - b) / d) % 6, np.where(cmx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
        hist = np.bincount((hue // 30).astype(int) % 12, minlength=12) / len(hue)
        hues = int((hist >= 0.04).sum())
        sample = colored[np.random.default_rng(1).choice(len(colored), size=min(4000, len(colored)), replace=False)]
        cent, share = kmeans(srgb_to_lab(sample), 6)
        # map centroids back to the nearest sample colour for an exact sRGB hex
        lab_s = srgb_to_lab(sample)
        for c, s in sorted(zip(cent, share), key=lambda z: -z[1]):
            if s < 0.05:
                continue
            rgb = sample[np.argmin(((lab_s - c) ** 2).sum(1))]
            dom.append({"hex": "#%02x%02x%02x" % tuple(int(v) for v in rgb), "share": round(float(s), 3)})
    uniq = len(np.unique((px // 8).astype(np.int32) @ np.array([1024, 32, 1]))) / len(px)
    kind = "photo-like" if (white < 0.15 and uniq > 0.25) else "plot-or-diagram"
    return {"w": w, "h": h, "aspect": round(w / h, 3) if h else None, "white_share": round(float(white), 3),
            "gray_share": round(float(gray), 3), "colored_share": round(len(colored) / len(px), 3),
            "hue_families": hues, "mean_saturation": round(sat, 3), "dominant": dom, "pixel_kind": kind}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", help="comma-separated strata labels")
    a = ap.parse_args()
    pp, fp = os.path.join(HERE, "papers.jsonl"), os.path.join(HERE, "figures.jsonl")
    done = set()
    if os.path.exists(pp):
        done = {json.loads(l)["openalex_id"] for l in open(pp)}
    for label, flt, target, src in STRATA:
        if a.only and label not in a.only.split(","):
            continue
        have = sum(1 for l in open(pp) if json.loads(l)["stratum"] == label) if os.path.exists(pp) else 0
        if have >= target:
            print(f"[{label}] already {have}/{target}"); continue
        works = openalex(flt, src)
        print(f"[{label}] {len(works)} candidates, need {target - have}", flush=True)
        for w in works:
            if have >= target:
                break
            if w["id"] in done:
                continue
            if a.dry_run:
                print("   ", w["cited_by_count"], w["title"][:80]); have += 1; continue
            url, figs = (arxiv_figures if src == "arxiv" else pmc_figures)(w)
            figs = [f for f in figs if f["images"]][:MAX_FIGS]
            if not figs:
                continue
            recs = []
            for i, f in enumerate(figs):
                types, panels = classify(f["caption"])
                data, _ = get(f["images"][0], binary=True, pause=0.6)
                if not data:
                    continue
                try:
                    stats = analyse_image(data)
                    key = hashlib.sha1(f["images"][0].encode()).hexdigest()[:16]
                    os.makedirs(CACHE, exist_ok=True)
                    th = Image.open(io.BytesIO(data)).convert("RGB"); th.thumbnail((1000, 1000))
                    th.save(os.path.join(CACHE, key + ".png"))
                except Exception:
                    continue
                recs.append({"openalex_id": w["id"], "stratum": label, "source": src, "fig_index": i + 1,
                             "fig_id": f["fig_id"], "types": types, "panels_caption": panels,
                             "n_subimages": f["n_subimages"], "teaser_like": bool(i == 0 and TEASER.search(f["caption"])),
                             "caption_sha1": hashlib.sha1(f["caption"].encode()).hexdigest()[:12],
                             "caption_words": len(f["caption"].split()), "img_key": key, "license": f.get("license"), **stats})
            if not recs:
                continue
            with open(fp, "a") as fh:
                for r in recs:
                    fh.write(json.dumps(r) + "\n")
            with open(pp, "a") as fh:
                fh.write(json.dumps({"openalex_id": w["id"], "stratum": label, "source": src, "url": url,
                                     "title": w["title"], "year": w["publication_year"],
                                     "cited_by_count": w["cited_by_count"], "n_figures_analysed": len(recs)}) + "\n")
            done.add(w["id"]); have += 1
            print(f"   + {have}/{target} {w['title'][:70]} ({len(recs)} figs)", flush=True)


if __name__ == "__main__":
    main()
