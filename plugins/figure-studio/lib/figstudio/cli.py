"""figstudio command line. Run `figstudio help`."""
import argparse
import json
import os
import sys


def cmd_sync(a):
    from .core import _sync as sync  # the package attribute `sync` is the function
    rc = 0
    for t in a.targets:
        r = sync.sync(t, renderer=a.renderer, dpi=a.dpi, dry_run=a.dry_run)
        print(f"{r['figure']}: {r['message']}")
        for c in r.get("changes", [])[:30]:
            print(f"  - {c}")
        if r["status"] in ("no-manifest", "no-pptx"):
            rc = 1
    return rc


def cmd_status(a):
    from .core import _sync as sync  # the package attribute `sync` is the function
    for t in a.targets:
        st, changes = sync.status(sync.base_of(t))
        print(f"{t}: {st}" + (f" ({len(changes)} change(s))" if changes else ""))
        for c in changes[:30]:
            print(f"  - {c}")
    return 0


def cmd_render(a):
    from . import pptx_render
    base = a.out or os.path.splitext(a.pptx)[0] + ".render"
    outs = pptx_render.render_pptx(a.pptx, base, formats=a.formats.split(","), slide_index=a.slide, dpi=a.dpi)
    print("wrote " + ", ".join(outs))
    return 0


def cmd_palettes(a):
    from . import colors, palettes
    if a.check:
        cols = a.check
        print(f"{len(cols)} colours")
        d, p = colors.min_pairwise(cols)
        print(f"  normal vision  min dE2000 {d:5.1f}  ({cols[p[0]]} vs {cols[p[1]]})")
        for k in ("deutan", "protan", "tritan", "gray"):
            d, p = colors.min_pairwise(cols, k)
            flag = "ok" if d >= 10 else ("weak" if d >= 5 else "FAIL")
            print(f"  {k:13s}  min dE2000 {d:5.1f}  ({cols[p[0]]} vs {cols[p[1]]})  {flag}")
        bg = a.background
        for c in cols:
            print(f"  {c}: contrast on {bg} {colors.contrast(c, bg):.2f}:1")
        return 0
    print(f"{'palette':22s} n   normal deutan protan tritan gray")
    for name in palettes.names():
        cols = palettes.get(name)
        k = min(len(cols), a.n or len(cols))
        cols = cols[:k]
        row = [colors.min_pairwise(cols, kind)[0] for kind in (None, "deutan", "protan", "tritan", "gray")]
        print(f"{name:22s} {k:<3d} " + " ".join(f"{v:6.1f}" for v in row))
    print("\nvalues: smallest CIEDE2000 between any two colours; >= 10 distinguishable, < 5 confusable")
    return 0


def cmd_venues(a):
    from .styles import VENUES
    print(f"{'venue':14s} {'single':>8s} {'wide':>8s}  source")
    for k, (s, w, src) in VENUES.items():
        print(f"{k:14s} {s:7.2f}in {w:7.2f}in  {src}")
    return 0


def cmd_presets(a):
    from .styles import PRESETS
    for k, p in PRESETS.items():
        fam = "sans" if "Arial" in p["family"] else "serif"
        print(f"{k:14s} {fam:5s} {p['base']:>4g}pt  lw {p['lw']:<4g} spines {p['spines']:11s} grid {str(p['grid']):5s} "
              f"palette {p['palette']:12s} venue {p['venue']}")
    return 0


def cmd_table(a):
    from .table import from_csv
    better = a.better.split(",") if a.better else None
    if better:
        better = [None if b in ("", "-", "none") else b for b in better]
    t = from_csv(a.csv, better=better, decimals=a.decimals, caption=a.caption, label=a.label)
    base = a.out or os.path.splitext(a.csv)[0]
    with open(base + ".tex", "w", encoding="utf-8") as f:
        f.write(t.to_latex())
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(t.to_markdown())
    t.to_pptx(base + ".pptx")
    print(f"wrote {base}.tex, {base}.md, {base}.pptx")
    return 0


def cmd_refs(a):
    from . import refs
    index = refs.load(a.refresh)
    hits = refs.search(" ".join(a.query), a.kind, a.venue, a.year, a.tier, a.n, index)
    if not hits:
        print("no match; titles are searched, so try the field's usual words (agent, retrieval, diffusion ...)")
        return 1
    paths = refs.fetch(hits, a.fetch) if a.fetch else [None] * len(hits)
    for x, p in zip(hits, paths):
        tier = f", {refs.tier_of(x)}" if refs.tier_of(x) else ""
        print(f"[{x['pattern']}] {' '.join(x['title'].split())} ({x['venue'].upper()} {x['year']}{tier})")
        print(f"    paper {x['paper']}")
        print(f"    {'file ' + p if p else 'image ' + refs.image_url(x)}")
    print("\nFor layout ideas only: the figures belong to their authors, so do not copy or redistribute them.")
    return 0


def cmd_live(a):
    from . import live
    try:
        session, server, url = live.start(a.targets, a.script, a.watch, a.port, a.idle, a.slide - 1)
    except (OSError, live.Refused) as e:
        print(f"cannot open: {e}")
        return 1
    print(f"live view: {url}")
    print("In VS Code: Cmd/Ctrl+Shift+P, 'Simple Browser: Show', paste the address. Stop with Ctrl+C"
          + (f" (stops by itself after {a.idle:g} min without a viewer)." if a.idle else "."), flush=True)
    if a.open:
        import webbrowser
        webbrowser.open(url)
    try:
        session.stop.wait()
    except KeyboardInterrupt:
        pass
    server.shutdown()
    for f in session.figures:
        if f.stale:
            print(f"{f.path} has edits that are not in the pdf/png/svg yet: figstudio sync {f.path}")
    return 0


def cmd_doctor(a):
    import platform
    ok = True
    print(f"python {platform.python_version()}")
    for mod in ("matplotlib", "numpy", "pptx", "PIL", "lxml"):
        try:
            m = __import__(mod)
            print(f"  {mod:10s} {getattr(m, '__version__', 'ok')}")
        except ImportError:
            ok = False
            print(f"  {mod:10s} MISSING")
    from matplotlib import font_manager as fm
    for f in ("Arial", "Times New Roman", "Liberation Sans", "DejaVu Sans"):
        try:
            fm.findfont(fm.FontProperties(family=f), fallback_to_default=False)
            print(f"  font {f}: found")
        except Exception:
            print(f"  font {f}: not found")
    import shutil
    for exe in ("pdflatex", "soffice", "pdftocairo"):
        print(f"  {exe}: {shutil.which(exe) or 'not found'}")
    print("DOCTOR OK" if ok else "DOCTOR: install the missing modules")
    return 0 if ok else 1


def cmd_manifest(a):
    from .core import _sync as sync  # the package attribute `sync` is the function
    m = sync.load_manifest(sync.base_of(a.target))
    print(json.dumps(m, indent=2) if m else "no manifest")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="figstudio", description="Publication figures with an editable PowerPoint round trip.")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("sync", help="redraw pdf/png/svg from an edited .pptx (unchanged slides keep their files)")
    s.add_argument("targets", nargs="+")
    s.add_argument("--renderer", default="auto", choices=["auto", "builtin", "soffice"])
    s.add_argument("--dpi", type=int, default=600)
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(f=cmd_sync)
    s = sub.add_parser("status", help="report whether each figure's .pptx was edited since it was saved")
    s.add_argument("targets", nargs="+")
    s.set_defaults(f=cmd_status)
    s = sub.add_parser("render", help="draw any .pptx slide to pdf/png/svg without PowerPoint")
    s.add_argument("pptx")
    s.add_argument("--out")
    s.add_argument("--formats", default="pdf,png,svg")
    s.add_argument("--slide", type=int, default=0)
    s.add_argument("--dpi", type=int, default=600)
    s.set_defaults(f=cmd_render)
    s = sub.add_parser("palettes", help="list palettes with colour-vision scores, or --check your colours")
    s.add_argument("--check", nargs="+", metavar="HEX")
    s.add_argument("--background", default="#ffffff")
    s.add_argument("-n", type=int, help="score only the first n colours")
    s.set_defaults(f=cmd_palettes)
    s = sub.add_parser("venues", help="column and text widths per venue")
    s.set_defaults(f=cmd_venues)
    s = sub.add_parser("presets", help="style presets")
    s.set_defaults(f=cmd_presets)
    s = sub.add_parser("table", help="CSV -> booktabs .tex, .md and editable .pptx table")
    s.add_argument("csv")
    s.add_argument("--better", help="per column: max,min or - (first column is the label), e.g. -,max,max,min")
    s.add_argument("--decimals", type=int, default=1)
    s.add_argument("--caption")
    s.add_argument("--label")
    s.add_argument("--out")
    s.set_defaults(f=cmd_table)
    s = sub.add_parser("refs", help="find published method figures (Figure 1s) to look at before drawing one")
    s.add_argument("query", nargs="*", help="words to look for in paper titles; the search runs on this machine")
    s.add_argument("--kind", choices=["architecture", "conceptual", "framework", "pipeline", "taxonomy", "teaser"])
    s.add_argument("--venue", choices=["iclr", "icml", "neurips", "cvpr", "acl", "aaai"])
    s.add_argument("--year", type=int)
    s.add_argument("--tier", choices=["best", "oral", "spotlight"])
    s.add_argument("-n", type=int, default=8)
    s.add_argument("--fetch", metavar="DIR", help="also download the figures found into DIR, for viewing")
    s.add_argument("--refresh", action="store_true", help="download the index again")
    s.set_defaults(f=cmd_refs)
    s = sub.add_parser("live", help="show a slide in the browser or editor, edit it there and follow PowerPoint edits")
    s.add_argument("targets", nargs="+")
    s.add_argument("--script", help="plotting script to run again whenever it is saved")
    s.add_argument("--watch", nargs="+", default=[], metavar="FILE", help="more files (data) that trigger the script")
    s.add_argument("--open", action="store_true", help="open the page in the default browser")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--slide", type=int, default=1, help="slide number (default 1)")
    s.add_argument("--idle", type=float, default=30, help="stop after this many minutes without a viewer (0: never)")
    s.set_defaults(f=cmd_live)
    s = sub.add_parser("manifest", help="print a figure's manifest")
    s.add_argument("target")
    s.set_defaults(f=cmd_manifest)
    s = sub.add_parser("doctor", help="check dependencies, fonts and optional tools")
    s.set_defaults(f=cmd_doctor)
    sub.add_parser("help", help="show this help")
    a = ap.parse_args(argv)
    if getattr(a, "check", None):
        a.check = [c for part in a.check for c in part.split(",") if c]
    if not getattr(a, "f", None):
        ap.print_help()
        print("\n  figstudio run SCRIPT.py [args]   run a figure script with figstudio importable")
        return 0
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
