"""Round trip between a figure's files and its PowerPoint copy.

`save()` writes fig.pdf/.svg/.png/.pptx and a manifest fig.figstudio.json holding the
slide's visible-content fingerprint and the hash of every output. `sync()` later compares
the PowerPoint file with the manifest:

* unchanged (opening and re-saving does not count as a change): every output is left
  byte-for-byte as it was;
* edited: the old outputs are moved to .figstudio-history/<time>/ and new ones are drawn
  from the slide (LibreOffice if present for PDF fidelity, else the built-in renderer);
  the manifest records what changed, and the figure is marked as hand-edited so a later
  `save()` from the script will not overwrite the edits silently.
"""
import datetime as _dt
import hashlib
import json
import os
import shutil
import subprocess
import tempfile

MANIFEST_SUFFIX = ".figstudio.json"


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest_path(base):
    return base + MANIFEST_SUFFIX


def base_of(path):
    for suf in (MANIFEST_SUFFIX, ".pptx", ".pdf", ".svg", ".png", ".pgf", ".tex"):
        if path.endswith(suf):
            return path[: -len(suf)]
    return path


def load_manifest(base):
    p = manifest_path(base)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def write_manifest(base, data):
    with open(manifest_path(base), "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


def slide_state(pptx_path, index=0):
    from pptx import Presentation
    from . import pptx_model
    prs = Presentation(pptx_path)
    fp, items = pptx_model.fingerprint(prs.slides[index])
    shapes = [[n, hashlib.sha1(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:12]]
              for n, d in items]
    return fp, shapes


def record(base, outputs, size_in, source=None, preset=None, venue=None, qa=None):
    """Write the manifest after save(): fingerprint the PPTX and hash every output."""
    data = load_manifest(base) or {"version": 1, "history": []}
    entry = {"saved": _now(), "source": source, "preset": preset, "venue": venue}
    fp = shapes = None
    if os.path.exists(base + ".pptx"):
        fp, shapes = slide_state(base + ".pptx")
    data.update({
        "pptx": os.path.basename(base + ".pptx") if fp else None,
        "fingerprint": fp, "shapes": shapes, "size_in": list(map(float, size_in)),
        "outputs": {os.path.basename(p): file_sha(p) for p in outputs if os.path.exists(p)},
        "edited": False, "source": source, "preset": preset, "venue": venue,
    })
    if qa is not None:
        data["qa"] = qa
    data["history"] = (data.get("history") or [])[-19:] + [dict(entry, event="save")]
    write_manifest(base, data)
    return data


def status(base):
    """'unchanged' | 'edited' | 'no-manifest' | 'no-pptx', plus the list of changed shapes."""
    from . import pptx_model
    m = load_manifest(base)
    if m is None:
        return "no-manifest", []
    if not os.path.exists(base + ".pptx"):
        return "no-pptx", []
    fp, shapes = slide_state(base + ".pptx")
    if fp == m.get("fingerprint"):
        return "unchanged", []
    return "edited", pptx_model.changed_shapes([tuple(s) for s in m.get("shapes") or []], [tuple(s) for s in shapes])


def _soffice():
    for c in ("soffice", "libreoffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        p = shutil.which(c) or (c if os.path.exists(c) else None)
        if p:
            return p
    return None


def _render_with_soffice(pptx, out_pdf):
    exe = _soffice()
    if not exe:
        return False
    with tempfile.TemporaryDirectory() as d:
        try:
            subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", d, pptx],
                           check=True, capture_output=True, timeout=180)
        except Exception:
            return False
        produced = os.path.join(d, os.path.splitext(os.path.basename(pptx))[0] + ".pdf")
        if not os.path.exists(produced):
            return False
        shutil.copyfile(produced, out_pdf)
    return True


def sync(target, renderer="auto", dpi=600, dry_run=False):
    """Bring fig.pdf/.svg/.png in line with fig.pptx. Returns a report dict."""
    base = base_of(target)
    st, changes = status(base)
    report = {"figure": base, "status": st, "changes": changes, "written": [], "kept": []}
    m = load_manifest(base)
    if st in ("no-manifest", "no-pptx"):
        report["message"] = ("no manifest: save the figure with figstudio.save() first" if st == "no-manifest"
                             else "the PowerPoint file is missing")
        return report
    outputs = [os.path.join(os.path.dirname(base) or ".", n) for n in (m.get("outputs") or {})
               if not n.endswith(".pptx")]
    if st == "unchanged":
        for p in outputs:
            ok = os.path.exists(p) and file_sha(p) == m["outputs"][os.path.basename(p)]
            report["kept" if ok else "written"].append(p)
        report["message"] = "slide unchanged: outputs kept as they were"
        missing = [p for p in report["written"]]
        if missing and not dry_run:
            _render(base, missing, m, renderer, dpi)
            report["message"] += f"; re-drew {len(missing)} missing or modified output(s) from the slide"
        return report
    if dry_run:
        report["message"] = "slide edited (dry run, nothing written)"
        return report
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    hist = os.path.join(os.path.dirname(base) or ".", ".figstudio-history", f"{os.path.basename(base)}-{stamp}")
    os.makedirs(hist, exist_ok=True)
    for p in outputs:
        if os.path.exists(p):
            shutil.copy2(p, hist)
    shutil.copy2(manifest_path(base), hist)
    targets = [p for p in outputs if os.path.splitext(p)[1] in (".pdf", ".svg", ".png")]
    if not targets:
        targets = [base + ".pdf", base + ".png"]
    used = _render(base, targets, m, renderer, dpi)
    report["written"] = targets
    report["renderer"] = used
    report["backup"] = hist
    fp, shapes = slide_state(base + ".pptx")
    m.update({"fingerprint": fp, "shapes": shapes, "edited": True,
              "outputs": {**(m.get("outputs") or {}), **{os.path.basename(p): file_sha(p) for p in targets}}})
    for stale in [n for n in m["outputs"] if n.endswith((".pgf", ".tex"))]:
        m.setdefault("stale", []).append(stale)
    m["history"] = (m.get("history") or [])[-19:] + [{"event": "sync", "time": _now(), "changes": changes,
                                                      "renderer": used, "backup": hist}]
    write_manifest(base, m)
    report["message"] = (f"slide edited ({len(changes)} shape change(s)): redrew {len(targets)} output(s) "
                         f"with {used}; previous files in {hist}")
    if m.get("stale"):
        report["message"] += f"; not updated from the slide: {', '.join(sorted(set(m['stale'])))}"
    return report


def _render(base, targets, m, renderer, dpi):
    from . import pptx_render
    pptx = base + ".pptx"
    used = "built-in"
    rest = list(targets)
    # under 1 inch the slide is larger than the figure; only the built-in renderer crops to the figure
    size = m.get("size_in")
    if size and min(size) < 1 and renderer == "auto":
        renderer = "builtin"
    if renderer in ("auto", "soffice") and any(t.endswith(".pdf") for t in targets) and _soffice():
        pdf = [t for t in targets if t.endswith(".pdf")][0]
        if _render_with_soffice(pptx, pdf):
            used = "libreoffice"
            rest = [t for t in targets if t != pdf]
    if rest:
        from pptx import Presentation
        prs = Presentation(pptx)
        size = m.get("size_in") or [prs.slide_width / 914400, prs.slide_height / 914400]
        pptx_render.render_slide(prs.slides[0], (int(size[0] * 914400), int(size[1] * 914400)), rest, dpi=dpi)
    return used


def _now():
    return _dt.datetime.now().isoformat(timespec="seconds")
