"""figstudio tests. Run: figstudio run tests/run_tests.py

Plain asserts, no test framework needed. Each test prints PASS/FAIL; exit code 1 on failure.
"""
import hashlib
import os
import shutil
import sys
import tempfile
import traceback

import numpy as np
import matplotlib
matplotlib.rcParams["figure.max_open_warning"] = 0

import figstudio as fs
from figstudio import colors as C
from figstudio import palettes, pptx_model
from figstudio import recipes as R

TMP = tempfile.mkdtemp(prefix="figstudio-tests-")
results = []


def test(fn):
    try:
        fn()
        results.append((fn.__name__, None))
        print(f"PASS {fn.__name__}")
    except Exception:
        results.append((fn.__name__, traceback.format_exc()))
        print(f"FAIL {fn.__name__}\n{traceback.format_exc()}")
    return fn


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def walk(shapes):
    for s in shapes:
        yield s
        if s.shape_type == 6:
            yield from walk(s.shapes)


def open_slide_xml(path):
    import zipfile
    return zipfile.ZipFile(path).read("ppt/slides/slide1.xml").decode()


def sample_fig(preset="nature"):
    fig, ax = fs.figure(preset=preset, span="single")
    R.lines(ax, np.arange(8), {"Ours": np.arange(8) ** 0.5, "Base": np.arange(8) ** 0.4}, xlabel="Step",
            ylabel="Score")
    return fig


@test
def colour_science():
    assert abs(C.de2000("#ff0000", "#ff0000")) < 1e-9
    # Sharma et al. (2005) reference pair 1: L*a*b* (50, 2.6772, -79.7751) vs (50, 0, -82.7485) -> 2.0425
    assert C.contrast("#000000", "#ffffff") > 20.9
    d_norm, _ = C.min_pairwise(["#ff0000", "#00aa00"])
    d_deut, _ = C.min_pairwise(["#ff0000", "#00aa00"], "deutan")
    assert d_deut < d_norm / 2, "red/green should collapse under deuteranopia"
    d_oi, _ = C.min_pairwise(palettes.get("okabe-ito", 6), "deutan")
    assert d_oi > 8


@test
def venues_and_presets():
    assert abs(fs.width("ieee") - 252 / 72.27) < 1e-6
    assert abs(fs.width("nature", "wide") - 183 / 25.4) < 1e-6
    for p in fs.PRESETS:
        fig, ax = fs.figure(preset=p)
        assert fig.get_size_inches()[0] > 0


@test
def save_outputs_and_manifest():
    fig = sample_fig()
    res = fs.save(fig, f"{TMP}/a/fig", quiet=True, tikz=True)
    for ext in ("pdf", "png", "svg", "pptx", "tex", "figstudio.json"):
        assert os.path.exists(f"{TMP}/a/fig.{ext}"), ext
    assert not [f for f in res["qa"] if f[0] == "FAIL"], res["qa"]
    pdf = open(f"{TMP}/a/fig.pdf", "rb").read()
    assert b"/CreationDate" not in pdf, "PDF should not embed a creation date"


@test
def pptx_shapes_named_and_editable():
    from pptx import Presentation
    fig = sample_fig()
    fs.save(fig, f"{TMP}/b/fig", quiet=True)
    prs = Presentation(f"{TMP}/b/fig.pptx")
    assert abs(prs.slide_width / 914400 - fig.get_size_inches()[0]) < 0.01
    names = [s.name for s in walk(prs.slides[0].shapes)]
    texts = [s.text_frame.text for s in walk(prs.slides[0].shapes) if s.has_text_frame and s.text_frame.text]
    assert any(n.startswith("Line: Ours") for n in names), names[:20]
    assert "Score" in texts and "Ours" in texts


@test
def simple_shapes_are_native_presets():
    from pptx import Presentation
    fs.apply("neurips")
    d = fs.Diagram(venue="neurips", span="single")
    d.box("enc", (0, 0), "Encoder", kind="model")
    d.box("op", (2, 0), "+", kind="circle")
    d.draw()
    fs.save(d.fig, f"{TMP}/p/diag", quiet=True, formats=("pptx",))
    xml = open_slide_xml(f"{TMP}/p/diag.pptx")
    assert 'prst="roundRect"' in xml and 'prst="ellipse"' in xml
    fig, ax = fs.figure()
    R.bars(ax, ["a", "b"], [1, 2])
    fs.save(fig, f"{TMP}/p/bars", quiet=True, formats=("pptx",))
    shapes = [s for s in walk(Presentation(f"{TMP}/p/bars.pptx").slides[0].shapes)]
    xml = open_slide_xml(f"{TMP}/p/bars.pptx")
    assert xml.count('prst="rect"') >= 2 and "<p:cxnSp>" in xml and shapes
    # a legend swatch must be swatch-sized: a stray CLOSEPOLY vertex once stretched it to the corner
    fig, ax = fs.figure()
    R.bars(ax, ["a", "b"], {"x": [1, 2], "y": [2, 3]})
    ax.legend()
    fs.save(fig, f"{TMP}/p/leg", quiet=True, formats=("pptx",))
    prs = Presentation(f"{TMP}/p/leg.pptx")
    leg = next(s for s in walk(prs.slides[0].shapes) if s.name == "Legend")
    assert leg.width < prs.slide_width * 0.5 and leg.height < prs.slide_height * 0.5, (leg.width, leg.height)


@test
def sync_keeps_unchanged_files():
    from pptx import Presentation
    fig = sample_fig()
    fs.save(fig, f"{TMP}/c/fig", quiet=True)
    before = {e: sha(f"{TMP}/c/fig.{e}") for e in ("pdf", "png", "svg")}
    Presentation(f"{TMP}/c/fig.pptx").save(f"{TMP}/c/fig.pptx")  # open + save, no edit
    r = fs.sync(f"{TMP}/c/fig.pptx")
    assert r["status"] == "unchanged", r
    assert all(sha(f"{TMP}/c/fig.{e}") == before[e] for e in before)


@test
def sync_redraws_edited_slide_and_protects_edits():
    from pptx import Presentation
    fig = sample_fig()
    fs.save(fig, f"{TMP}/d/fig", quiet=True)
    before = sha(f"{TMP}/d/fig.pdf")
    prs = Presentation(f"{TMP}/d/fig.pptx")
    for s in walk(prs.slides[0].shapes):
        if s.has_text_frame and s.text_frame.text == "Score":
            s.text_frame.paragraphs[0].runs[0].text = "Score (edited)"
    prs.save(f"{TMP}/d/fig.pptx")
    st, changes = fs.status(f"{TMP}/d/fig")
    assert st == "edited" and any("y label" in c for c in changes), changes
    r = fs.sync(f"{TMP}/d/fig.pptx")
    assert r["status"] == "edited" and sha(f"{TMP}/d/fig.pdf") != before
    assert os.path.isdir(r["backup"])
    res = fs.save(sample_fig(), f"{TMP}/d/fig", quiet=True)
    assert res["base"].endswith("fig.new"), res["base"]


@test
def every_command_runs():
    """Drive the real command line, not the Python API behind it."""
    import contextlib
    import io
    from pptx import Presentation
    from figstudio import cli

    def run(*argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(list(argv))
        return code, out.getvalue()
    base = f"{TMP}/cli/fig"
    fs.save(sample_fig(), base, quiet=True)
    before = sha(base + ".pdf")
    for args in (["status", base + ".pptx"], ["sync", base + ".pptx"], ["manifest", base + ".pptx"], ["venues"],
                 ["presets"], ["palettes"], ["palettes", "--check", "#0072B2,#D55E00"], ["doctor"], ["help"],
                 ["render", base + ".pptx", "--out", f"{TMP}/cli/again"]):
        code, out = run(*args)
        assert not code and out.strip(), (args, code, out)
    assert sha(base + ".pdf") == before, "sync touched an unchanged figure"
    prs = Presentation(base + ".pptx")
    lab = next(s for s in walk(prs.slides[0].shapes) if s.has_text_frame and s.text_frame.text == "Score")
    lab.text_frame.paragraphs[0].runs[0].text = "Edited"
    prs.save(base + ".pptx")
    code, out = run("sync", base + ".pptx", "--renderer", "builtin")
    assert not code and sha(base + ".pdf") != before, out
    open(f"{TMP}/cli/t.csv", "w").write("Method,Acc\nA,1.0\nB,2.0\n")
    code, out = run("table", f"{TMP}/cli/t.csv")
    assert not code, out


@test
def feedback_arrow_goes_around_the_boxes():
    fs.apply("acl")
    d = fs.Diagram(venue="acl", span="wide")
    a, _ = d.box("a", (0, 0), "A"), d.box("b", (3, 0), "B")
    d.arrow("b", "a", "revise", style="elbow", sides=("b", "b"))
    route = d._loop_route(d.items[-1])
    low = min(y for _, y in route)
    assert low < a["y"] - a["h"] / 2 - 0.3 and d._bounds()[2] < low, route
    d.draw()


@test
def tiny_and_large_figures_export():
    from pptx import Presentation
    fig, ax = fs.figure(preset="acm", span="single", aspect=0.2)
    ax.barh([0], [1])
    assert fig.get_size_inches()[1] < 1
    fs.save(fig, f"{TMP}/tiny/fig", quiet=True)
    assert Presentation(f"{TMP}/tiny/fig.pptx").slide_height >= 914400


@test
def render_roundtrip_is_close():
    from PIL import Image
    fig = sample_fig()
    fs.save(fig, f"{TMP}/e/fig", quiet=True, formats=("png", "pptx"))
    from figstudio import pptx_render
    pptx_render.render_pptx(f"{TMP}/e/fig.pptx", f"{TMP}/e/back", formats=("png",),
                            size_in=fig.get_size_inches(), dpi=600)
    a = np.asarray(Image.open(f"{TMP}/e/fig.png").convert("L"), float)
    b = np.asarray(Image.open(f"{TMP}/e/back.png").convert("L").resize(a.shape[::-1]), float)
    assert np.abs(a - b).mean() < 8, np.abs(a - b).mean()


def worst_block(a_png, b_png, block=50):
    """Largest colour difference between two renders, averaged over small blocks."""
    from PIL import Image
    a, b = (np.asarray(Image.open(f).convert("RGB").resize((1000, 620), Image.BOX), float) for f in (a_png, b_png))
    # the two crops may differ by a fraction of a point: register them within 2 px first
    shifts = [np.roll(b, (dy, dx), (0, 1)) for dy in range(-2, 3) for dx in range(-2, 3)]
    d = min((np.abs(a - s)[3:-3, 3:-3].mean(axis=2) for s in shifts), key=np.mean)
    h, w = (d.shape[0] // block) * block, (d.shape[1] // block) * block
    return d[:h, :w].reshape(h // block, block, w // block, block).mean(axis=(1, 3)).max()


def lossy_cases():
    rng = np.random.default_rng(0)

    def bands(ax):
        x = np.arange(20)
        R.lines(ax, x, {"a": x ** 0.5, "b": x ** 0.4}, err={"a": 0.8 + 0 * x, "b": 0.8 + 0 * x})

    def km(ax):
        R.survival(ax, rng.exponential(10, 80), np.ones(80, int), groups=np.repeat(["a", "b"], 40))

    def cloud(ax):
        ax.scatter(rng.normal(size=400) * 0.2, rng.normal(size=400) * 0.2, s=60)
        ax.set(xlim=(-1, 1), ylim=(-1, 1))

    def overflow(ax):
        ax.fill_between([0, 1, 2], [-5, -5, -5], [1, 9, 2], color="C1")
        ax.set(xlim=(0.5, 1.5), ylim=(0, 3))
    return dict(bands=bands, km=km, cloud=cloud, overflow=overflow)


def hide_text(fig):
    for t in fig.findobj(lambda a: type(a).__name__ in ("Text", "Annotation")):
        t.set_alpha(0)


@test
def pptx_loses_nothing_that_was_drawn():
    """Bands, clipped fills, overlapping markers: everything matplotlib draws must be on the slide."""
    from figstudio import pptx_render
    for name, draw in lossy_cases().items():
        fig, ax = fs.figure(preset="nature", span="single")
        draw(ax)
        hide_text(fig)  # text placement is checked elsewhere; here we look for missing shapes
        fs.save(fig, f"{TMP}/n/{name}", quiet=True, formats=("png", "pptx"))
        pptx_render.render_pptx(f"{TMP}/n/{name}.pptx", f"{TMP}/n/{name}_back", formats=("png",),
                                size_in=fig.get_size_inches(), dpi=600)
        worst = worst_block(f"{TMP}/n/{name}.png", f"{TMP}/n/{name}_back.png")
        # yardstick: how large the difference is when the fills really are missing
        for c in ax.collections:
            c.set_visible(False)
        fig.savefig(f"{TMP}/n/{name}_lost.png", dpi=600)
        lost = worst_block(f"{TMP}/n/{name}.png", f"{TMP}/n/{name}_lost.png")
        assert lost > 4 * worst, (name, worst, lost)
        print(f"     {name}: difference {worst:.1f}/255; with the fill removed it would be {lost:.1f}")


@test
def qa_catches_seeded_defects():
    import matplotlib.pyplot as plt
    fs.apply("nature")
    fig, ax = plt.subplots(figsize=(4.6, 2.5))  # matches neither Nature width
    ax.plot([0, 1], [0, 1], color="#d62728", label="red")
    ax.plot([0, 1], [1, 0], color="#2ca02c", label="green")
    ax.set_xlabel("tiny", fontsize=3)
    ax.text(0.5, 0.5, "A", fontsize=8)
    ax.text(0.5, 0.5, "B", fontsize=8)
    ax.imshow(np.random.rand(3, 3), cmap="jet", extent=(0, 0.2, 0, 0.2))
    codes = {c for _, c, _ in fs.qa.check(fig, venue="nature")}
    for expect in ("Q1-size", "Q2-font", "Q3-overlap", "Q6-cvd", "Q11-rainbow"):
        assert expect in codes, (expect, codes)


@test
def table_outputs():
    from pptx import Presentation
    t = fs.Table(["M", "Acc", "Lat"], [["a", 1.0, 5], ["b", 2.0, 3], ["c", 1.5, 4]], better=[None, "max", "min"],
                 decimals=[0, 1, 0])
    tex = t.to_latex()
    assert r"\textbf{2.0}" in tex and r"\underline{1.5}" in tex and r"\textbf{3}" in tex
    t.to_pptx(f"{TMP}/t.pptx")
    assert any(s.has_table for s in Presentation(f"{TMP}/t.pptx").slides[0].shapes)


@test
def diagram_groups_nodes():
    from pptx import Presentation
    fs.apply("neurips")
    d = fs.Diagram(venue="neurips", span="single")
    d.box("enc", (0, 0), "Encoder", kind="model")
    d.box("dec", (2.4, 0), "Decoder")
    d.arrow("enc", "dec", "z")
    d.draw()
    fs.save(d.fig, f"{TMP}/g/diag", quiet=True)
    names = [s.name for s in walk(Presentation(f"{TMP}/g/diag.pptx").slides[0].shapes)]
    assert "enc" in names and "dec" in names, names


@test
def tikz_compiles_if_latex():
    if not shutil.which("pdflatex"):
        print("  (pdflatex not found, skipped)")
        return
    import subprocess
    fig, ax = fs.figure(preset="ieee")
    R.bars(ax, ["a", "b"], {"x": [1, 2], "y": [2, 1]}, err={"x": [0.1, 0.1], "y": [0.2, 0.2]})
    fs.save(fig, f"{TMP}/h/fig", quiet=True, tikz=True, formats=("pdf",))
    with open(f"{TMP}/h/doc.tex", "w") as f:
        f.write("\\documentclass{article}\\usepackage{pgfplots}\\pgfplotsset{compat=1.18}\\begin{document}"
                "\\input{fig.tex}\\end{document}")
    r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "doc.tex"], cwd=f"{TMP}/h", capture_output=True)
    assert r.returncode == 0, r.stdout[-800:]


failed = [n for n, e in results if e]
print(f"\n{len(results) - len(failed)}/{len(results)} passed" + (f"; failed: {', '.join(failed)}" if failed else ""))
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if failed else 0)
