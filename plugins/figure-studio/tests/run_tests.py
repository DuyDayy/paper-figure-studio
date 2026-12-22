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
    edited = sha(f"{TMP}/d/fig.pptx")
    res = fs.save(sample_fig(), f"{TMP}/d/fig", quiet=True, on_edit="new")
    assert res["base"].endswith("fig.new") and sha(f"{TMP}/d/fig.pptx") == edited, res["base"]
    # figures saved by 0.1 have no pristine slide to merge from: the edited file is left alone
    shutil.rmtree(f"{TMP}/d/.figstudio")
    res = fs.save(sample_fig(), f"{TMP}/d/fig", quiet=True)
    assert res["base"].endswith("fig.new") and sha(f"{TMP}/d/fig.pptx") == edited, res["base"]


def edited_bars(path, values, cats=("MMLU", "GSM8K", "ARC"), **kw):
    fig, ax = fs.figure(preset="neurips", aspect=0.5)
    R.bars(ax, list(cats), {"Base": values[0], "Ours": values[1]}, ylabel="Accuracy (%)")
    return fs.save(fig, path, quiet=True, **kw)


def shapes_of(path):
    from pptx import Presentation
    out = {}
    prs = Presentation(path)
    for s in walk(prs.slides[0].shapes):
        out.setdefault(s.name, []).append(s)
    return prs, out


def absolute(path, name):
    from pptx import Presentation
    from figstudio import merge
    return next(x.box for x in merge.read(Presentation(path).slides[0])[0] if x.name == name)


@test
def manual_edits_survive_new_data():
    """The three-way merge: restyle, move, delete, add by hand; then the numbers change."""
    from pptx.dml.color import RGBColor
    from pptx.util import Emu
    import io
    base = f"{TMP}/merge/fig"
    edited_bars(base, [[62, 41, 70], [67, 63, 75]])
    prs, s = shapes_of(base + ".pptx")
    for k in range(3):
        s[f"Bar: Ours [{k}]"][0].fill.solid()
        s[f"Bar: Ours [{k}]"][0].fill.fore_color.rgb = RGBColor(0xAA, 0, 0xAA)
    off = s["Legend"][0]._element.grpSpPr.xfrm.off  # what PowerPoint writes when a group is dragged
    off.x, off.y = off.x + 254000, off.y + 127000
    s["y label"][0].text_frame.paragraphs[0].runs[0].text = "Accuracy, %"
    for g in s["grid lines"]:
        g._element.getparent().remove(g._element)
    note = prs.slides[0].shapes.add_textbox(Emu(3000000), Emu(300000), Emu(900000), Emu(200000))
    note.name, note.text_frame.text = "My note", "best"
    prs.slides[0].shapes.add_picture(io.BytesIO(open(base + ".png", "rb").read()), 0, 0, Emu(300000)).name = "Logo"
    tall = s["Bar: Base [0]"][0]  # dragging a bar would falsify the data
    tall.top, tall.height = tall.top - 200000, tall.height + 200000
    prs.save(base + ".pptx")

    r = edited_bars(base, [[62, 44, 71, 50], [69, 66, 78, 58]], ("MMLU", "GSM8K", "ARC", "MATH"))
    edited_bars(f"{TMP}/merge/plain", [[62, 44, 71, 50], [69, 66, 78, 58]], ("MMLU", "GSM8K", "ARC", "MATH"))
    prs, s = shapes_of(base + ".pptx")
    _, plain = shapes_of(f"{TMP}/merge/plain.pptx")
    for k in range(4):  # the fourth bar did not exist when the series was recoloured
        assert str(s[f"Bar: Ours [{k}]"][0].fill.fore_color.rgb) == "AA00AA", k
    for n in ("Bar: Base [0]", "Bar: Ours [1]", "Bar: Ours [3]"):  # bar heights are the new data, nothing else
        assert absolute(base + ".pptx", n) == absolute(f"{TMP}/merge/plain.pptx", n), n
    assert any("Bar: Base [0]" in t for t in r["merge"]["skipped"]) and len(r["merge"]["skipped"]) == 1, r["merge"]
    dx = absolute(base + ".pptx", "Text: Ours")[0] - absolute(f"{TMP}/merge/plain.pptx", "Text: Ours")[0]
    assert abs(dx - 254000) < 10, dx
    assert s["y label"][0].text_frame.text == "Accuracy, %"
    assert not any(n.startswith("grid line") for n in s) and "My note" in s and "Logo" in s
    ids = [i.get("id") for i in prs.slides[0].shapes._spTree.iter() if i.tag.endswith("}cNvPr")]
    assert len(ids) == len(set(ids)), "duplicate shape ids"
    assert fs.status(base)[0] == "unchanged" and pptx_model and plain
    # outputs show the merged slide, and running the same script again changes nothing
    before = {e: sha(f"{base}.{e}") for e in ("pptx", "pdf", "png", "svg")}
    assert "Accuracy, %" in open(base + ".svg", encoding="utf-8").read() and os.listdir(f"{TMP}/merge/.figstudio-history")
    edited_bars(base, [[62, 44, 71, 50], [69, 66, 78, 58]], ("MMLU", "GSM8K", "ARC", "MATH"))
    assert before == {e: sha(f"{base}.{e}") for e in before}
    # a second round of new data keeps the first round's edits
    edited_bars(base, [[60, 40, 70], [80, 81, 82]])
    _, s = shapes_of(base + ".pptx")
    assert str(s["Bar: Ours [2]"][0].fill.fore_color.rgb) == "AA00AA" and "My note" in s
    # and force=True really starts afresh
    edited_bars(base, [[60, 40, 70], [80, 81, 82]], force=True)
    _, s = shapes_of(base + ".pptx")
    assert "My note" not in s and any(n.startswith("grid line") for n in s)


@test
def edited_numbers_are_never_resurrected():
    """A value label retyped by hand must not hide a number that has changed since."""
    def chart(v, **kw):
        fig, ax = fs.figure(preset="acm")
        ax.bar([0, 1], v)
        for k, x in enumerate(v):
            ax.text(k, x, f"{x:.1f}", ha="center")
        return fs.save(fig, f"{TMP}/nums/fig", quiet=True, **kw)
    chart([61.2, 70.4])
    prs, s = shapes_of(f"{TMP}/nums/fig.pptx")
    s["Text: 61.2"][0].text_frame.paragraphs[0].runs[0].text = "61.2*"
    s["Text: 70.4"][0].text_frame.paragraphs[0].runs[0].text = "70.4*"
    prs.save(f"{TMP}/nums/fig.pptx")
    r = chart([61.2, 74.9])
    svg = open(f"{TMP}/nums/fig.svg", encoding="utf-8").read()
    assert "61.2*" in svg and "74.9" in svg and "70.4" not in svg
    assert any("74.9" in t for t in r["merge"]["skipped"]), r["merge"]


def small_diagram(path, label="Encoder", **kw):
    fs.apply("acl")
    d = fs.Diagram(venue="acl", span="wide")
    d.box("in", (0, 0), "Input", kind="io")
    d.box("enc", (2.5, 0), label, kind="model")
    d.box("db", (2.5, -1.5), "Index", kind="data")
    d.box("out", (5, 0), "Output", kind="decision")
    d.arrow("in", "enc", "x")
    d.arrow("db", "enc")
    d.arrow("enc", "out")
    d.arrow("out", "enc", "retry", style="elbow", sides=("t", "t"))
    return d.save(path, quiet=True, **kw)


@test
def diagram_arrows_are_glued_connectors():
    small_diagram(f"{TMP}/glue/d")
    prs, s = shapes_of(f"{TMP}/glue/d.pptx")
    ids = {x.shape_id: x for v in s.values() for x in v}
    ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    cx = [x for v in s.values() for x in v if x._element.tag.endswith("cxnSp")]
    assert len(cx) == 4
    for c in cx:
        a, b = (next(c._element.iter(ns + t)) for t in ("stCxn", "endCxn"))
        src, dst = c.name.replace("arrow ", "").split("->")
        assert ids[int(a.get("id"))].name == src and ids[int(b.get("id"))].name == dst, c.name
    assert s["enc"][0].text_frame.text == "Encoder", "a node and its label must be one shape"


@test
def diagram_layout_edits_survive_relabelling():
    p = f"{TMP}/dm/d"
    small_diagram(p)
    prs, s = shapes_of(p + ".pptx")
    s["db"][0].left += 300000
    s["enc"][0].text_frame.paragraphs[0].runs[0].font.italic = True
    prs.save(p + ".pptx")
    moved = absolute(p + ".pptx", "db")
    small_diagram(p, "New encoder")
    _, s = shapes_of(p + ".pptx")
    assert max(abs(a - b) for a, b in zip(absolute(p + ".pptx", "db"), moved)) < 5
    run = s["enc"][0].text_frame.paragraphs[0].runs[0]
    assert run.text == "New encoder" and run.font.italic


def staged_diagram(path, text="Block"):
    fs.apply("icml")
    d = fs.Diagram(venue="icml", span="wide")
    d.tokens("tok", (0, 0), ["a", "...", "b"], color=["blue", "gray", "green"])
    d.box("enc", (2.4, 0), "Enc", kind="encoder", mark="frozen", w=1.2)
    d.box("bb", (5, 0.6), text, kind="model", stack=2, mark="trained")
    d.box("dec", (7.6, 0), "Dec", kind="decoder")
    d.arrow("tok", "enc")
    d.arrow("enc", "bb", style="elbow", sides=("r", "l"))
    d.arrow("bb", "dec", style="elbow", sides=("t", "t"))
    d.stages([(["tok", "enc"], "1. In"), (["bb"], "2. Mid"), (["dec"], "3. Out")])
    d.key([("frozen", "frozen"), ("dashed", "optional"), ("blue", "text")] + [("green", f"entry {i}") for i in range(9)])
    return d, d.save(path, quiet=True)


@test
def staged_diagram_is_aligned_and_glued():
    p = f"{TMP}/st/d"
    d, r = staged_diagram(p)
    assert not [f for f in r["qa"] if f[0] != "INFO"], r["qa"]
    boxes = [d._group_box(g) for g in d.items if g["kind"] == "group"]
    assert len({(round(b[2], 6), round(b[3], 6)) for b in boxes}) == 1, "stages differ in height"
    assert all(a[1] < b[0] for a, b in zip(boxes, boxes[1:])), "stages overlap"
    assert len(d._layout_key(d.unit_in)["rows"]) > 1, "a long key must wrap"
    prs, s = shapes_of(p + ".pptx")
    ids = {x.shape_id for v in s.values() for x in v}
    ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    ends = [e for v in s.values() for x in v for t in ("stCxn", "endCxn") for e in x._element.iter(ns + t)]
    assert len({(e.getparent(), e.tag) for e in ends}) == 6 and all(int(e.get("id")) in ids for e in ends)
    for name in ("tok", "enc", "bb", "key frozen"):
        assert s[name][0].shape_type == 6, f"{name} must be one group"  # 6: MSO group
    for bad in (dict(mark="cold"), dict(kind="io", stack=2)):
        try:
            d.box("bad", (0, 0), "x", **bad)
            raise SystemError(bad)
        except ValueError:
            pass


@test
def moved_marked_box_survives_new_text():
    p = f"{TMP}/st2/d"
    staged_diagram(p)
    prs, s = shapes_of(p + ".pptx")
    s["bb"][0].top += 200000
    prs.save(p + ".pptx")
    moved = absolute(p + ".pptx", "sheet1")  # a part of the group, at its place on the slide
    staged_diagram(p, "Layer")
    assert max(abs(a - b) for a, b in zip(absolute(p + ".pptx", "sheet1"), moved)) < 5
    _, s = shapes_of(p + ".pptx")
    assert "Layer" in [c.text_frame.text for c in s["bb"][0].shapes if c.has_text_frame]


@test
def refs_search_is_local_and_checked():
    from figstudio import refs
    x = dict(venue="icml", year=2025, authors=[], pattern="pipeline", paper="https://example.org/1", w=2, h=1)
    idx = [dict(x, id="a", title="Agents with Tool Use", image="images/icml/a.jpg"),
           dict(x, id="b", title="Tool Learning", image="images/icml/b.jpg", year=2027),
           dict(x, id="c", title="Diffusion for Agent Tools", image="images/icml/c.jpg", pattern="teaser", award="Best")]
    ids = lambda *a, **k: [h["id"] for h in refs.search(*a, index=idx, **k)]
    assert ids("tool agents")[-1] == "b" and ids("tools", kind="teaser") == ["c"] and ids("tool", year=2027) == ["b"]
    assert ids("", tier="best") == ["c"] and ids("protein") == []
    for path in ("images/../../x.jpg", "https://evil.example/x.jpg", "images/x.sh"):
        try:
            refs.image_url(dict(x, image=path))
            raise SystemError(path)
        except ValueError:
            pass
    old = refs._get, os.environ.get("FIGSTUDIO_GALLERY")
    try:
        import json
        import contextlib
        import io
        from figstudio import cli
        refs._get = lambda url, limit: b"\xff\xd8 test"
        os.environ["FIGSTUDIO_GALLERY"] = f"{TMP}/idx.json"
        json.dump(idx, open(f"{TMP}/idx.json", "w", encoding="utf-8"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["refs", "agent", "--fetch", f"{TMP}/refs"])
        assert not code and "Agents with Tool Use" in out.getvalue()
        assert {"a.jpg", "c.jpg", "SOURCES.md", ".gitignore"} == set(os.listdir(f"{TMP}/refs"))
    finally:
        refs._get = old[0]
        os.environ.pop("FIGSTUDIO_GALLERY") if old[1] is None else os.environ.update(FIGSTUDIO_GALLERY=old[1])


@test
def preset_colours_are_distinguishable():
    from figstudio import styles
    for name, p in styles.PRESETS.items():
        pal = palettes.get("okabe-ito" if p["palette"] == "highlight" else p["palette"])[:6]
        for kind in (None, "deutan", "protan", "tritan"):
            d, pair = C.min_pairwise(pal, kind)
            assert d >= 8, (name, kind, d, [pal[i] for i in pair])


@test
def anchor_look_is_opt_in():
    import subprocess
    # a fresh process, because earlier tests applied presets by name
    code = ("import figstudio as fs\n"
            "get = lambda **k: fs.figure(**k)[0]._figstudio['preset']\n"
            "print(get(), get(venue='icml'), fs.Diagram(venue='icml').preset)\n"
            "with fs.use('anchor'): print(get(venue='icml'))\n"
            "print(get(), get(preset='anchor', venue='icml'))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.stdout.split() == ["nature"] * 3 + ["anchor", "nature", "anchor"], (r.stdout, r.stderr)


@test
def colours_by_role():
    c = palettes.roles("Ours", ["v1", "v2"], ["a", "b", "c", "d", "e"])
    assert list(c)[-1] == "Ours" and c["Ours"] == "#0F4D92"
    assert C.luminance(c["v1"]) > C.luminance(c["v2"]) > C.luminance(c["Ours"])
    four = list(palettes.roles("Ours", ["v1", "v2"], ["a", "b", "c", "d"]).values())
    for kind in (None, "deutan", "protan", "tritan"):
        assert C.min_pairwise(four, kind)[0] >= 10, kind
    fam = palettes.roles("Ours", baselines={"x": ["s", "l"], "y": ["t"]})
    assert C.luminance(fam["s"]) > C.luminance(fam["l"])
    try:
        palettes.roles("Ours", baselines=list("abcdefgh"))
        raise SystemError
    except ValueError:
        pass
    fig, ax = fs.figure(preset="anchor")
    R.lines(ax, [0, 1], {"a": [0, 1], "Ours": [0, 2]}, highlight="Ours")
    assert ax.get_lines()[1].get_color() == "#0F4D92" and ax.get_lines()[0].get_color() != "#B0B0B0"


@test
def metric_panels_share_one_legend():
    from pptx import Presentation
    fig, axs = fs.figure(preset="anchor", venue="icml", span="wide", ncols=2, aspect=0.4)
    R.metric_panels(axs, ["a", "Ours"], {"Acc": [80, 82], "RMSE": [.4, .3]}, better={"RMSE": "min"}, highlight="Ours",
                    refs={"Chance": {"Acc": 50}})
    leg = fs.legend_row(fig)
    assert [t.get_text() for t in leg.get_texts()] == ["a", "Ours", "Chance"]
    assert axs[0].get_ylim()[0] == 0 and axs[1].get_title() == "RMSE \u2193"
    r = fs.save(fig, f"{TMP}/mp/fig", quiet=True)
    assert not [f for f in r["qa"] if f[0] != "INFO"], r["qa"]
    names = [s.name for s in walk(Presentation(f"{TMP}/mp/fig.pptx").slides[0].shapes)]
    assert "Legend" in names, names[:40]


@test
def qa_flags_cut_bar_axes():
    def codes(lim, **kw):
        fig, ax = fs.figure(preset="anchor")
        (ax.barh if kw else ax.bar)([0, 1], [.80, .82])
        (ax.set_xlim if kw else ax.set_ylim)(lim)
        return {c for _, c, _ in fs.qa.check(fig)}
    assert "Q14-baseline" in codes((.75, .85)) and "Q14-baseline" in codes((.75, .85), h=1)
    assert "Q14-baseline" not in codes((0, 1)) and "Q14-baseline" not in codes((0, 1), h=1)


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
    open(f"{TMP}/cli/t.csv", "w", encoding="utf-8").write("Method,Acc\nA,1.0\nB,2.0\n")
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
    with open(f"{TMP}/h/doc.tex", "w", encoding="utf-8") as f:
        f.write("\\documentclass{article}\\usepackage{pgfplots}\\pgfplotsset{compat=1.18}\\begin{document}"
                "\\input{fig.tex}\\end{document}")
    r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "doc.tex"], cwd=f"{TMP}/h", capture_output=True)
    assert r.returncode == 0, r.stdout[-800:]


@test
def illustration_follows_the_venue():
    from figstudio import styles
    from figstudio.icons import ICONS

    def draw(venue, illustrate="auto", icons=("agent", "search")):
        fs.apply("neurips")
        d = fs.Diagram(venue=venue, span="wide", illustrate=illustrate)
        for i, name in enumerate(icons):
            d.icon(f"n{i}", (2.4 * (i % 6), -2 * (i // 6)), name, "Two\nlines" if i % 2 else "One")
        d.arrow("n0", "n1")
        d.stages([(["n0"], "1. In"), (["n1"], "2. Out")])
        p = f"{TMP}/il/{venue}-{illustrate}-{len(icons)}"
        return d, d.save(p, quiet=True), shapes_of(p + ".pptx")[1]
    assert set(styles.ILLUSTRATION) <= set(styles.VENUES)
    d, r, s = draw("neurips")
    assert d.level == "full" and not [f for f in r["qa"] if f[0] != "INFO"], r["qa"]
    assert s["n0"][0].shape_type == 6 and "icon1" in s, "card, icon and label form one group"
    assert d.nodes["n0"]["acc"] != d.nodes["n1"]["acc"], "an icon takes the colour of its stage"
    assert {x.text_frame.text for x in s["layer0"]} == {"One", "Two\nlines"}, "one label is one text"
    said = [x.text_frame.text for n in ("n0", "n1") for x in walk([s[n][0]]) if x.has_text_frame and x.text_frame.text]
    assert sorted(said) == ["One", "Two\nlines"], f"each label once: {said}"
    ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    cards = {x.shape_id for x in s["layer0"]}
    ends = {int(e.get("id")) for t in ("stCxn", "endCxn") for e in s["arrow n0->n1"][0]._element.iter(ns + t)}
    assert len(ends) == 2 and ends <= cards, "arrows are glued to the cards"
    d, _, s = draw("ieee")
    fills = {C.to_hex(p.get_facecolor()) for p in d.ax.patches if p.get_gid() and "arrow" not in p.get_gid()}
    assert d.level == "light" and "icon1" in s
    assert all(max(v) - min(v) < 8 for v in (bytes.fromhex(f[1:]) for f in fills)), f"greys only: {fills}"
    for venue, level in (("nature", "auto"), ("neurips", None)):
        d, _, s = draw(venue, level)
        assert d.level is None and "icon1" not in s and s["n0"][0].text_frame.text == "One", "a plain box"
    assert draw("nature", "light")[0].level == "light", "an explicit level wins"
    _, r, _ = draw("neurips", icons=list(ICONS))
    assert [f for f in r["qa"] if f[1] == "Q15-icons"], "too many icons"
    for bad in (lambda: fs.Diagram(illustrate="max"), lambda: fs.Diagram().icon("x", (0, 0), "unicorn")):
        try:
            bad()
            raise SystemError
        except ValueError:
            pass


class Live:
    """A running live view, called the way its page calls it."""

    def __init__(self, *targets, **kw):
        from figstudio import live
        self.session, self.server, self.url = live.start(list(targets), port=0, **kw)
        self.root, self.token = self.url.split("/?t=")

    def __enter__(self):
        self.doc = self("/doc")
        return self

    def __exit__(self, *a):
        self.session.stop.set()
        self.server.shutdown()
        self.server.server_close()

    def __call__(self, path, body=None, **headers):
        import json
        import urllib.request
        h = {"X-Figstudio-Token": self.token, "Content-Type": "application/json", **headers}
        req = urllib.request.Request(self.root + path + "?f=0", None if body is None else json.dumps(body).encode(), h)
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60) as r:
            return json.load(r)

    def edit(self, op, *names, **kw):
        ids = [int(i) for i, n in self.doc["nodes"].items() if n["name"] in names]
        assert ids or not names, names
        self.doc = self("/edit", dict(op=op, ids=ids, rev=self.doc["rev"], **kw))
        return self.doc

    def node(self, name):
        return next(n for n in self.doc["nodes"].values() if n["name"] == name)

    def refuses(self, code, call, *a, **kw):
        import json
        import urllib.error
        try:
            call(*a, **kw)
        except urllib.error.HTTPError as e:
            assert e.code == code, (e.code, e.read())
            return json.loads(e.read()).get("error", "")
        raise AssertionError("not refused")

    def until(self, check, seconds=30):
        import time
        end = time.time() + seconds
        while time.time() < end:
            if check(self("/state")):
                self.doc = self("/doc")
                return
            time.sleep(0.1)
        raise AssertionError("timed out")


def live_shapes(path):
    from pptx import Presentation
    return {s.name: s for s in walk(Presentation(path).slides[0].shapes)}


@test
def live_edits_a_diagram():
    fs.apply("neurips")
    d = fs.Diagram(venue="neurips", span="single")
    d.box("enc", (0, 0), "Encoder", kind="model")
    d.box("dec", (2.4, 0), "Decoder")
    d.box("out", (2.4, -1.5), "Output")
    d.arrow("enc", "dec", "z")
    d.arrow("dec", "out")
    d.draw()
    fs.save(d.fig, f"{TMP}/lv1/diag", quiet=True)
    p = f"{TMP}/lv1/diag.pptx"
    a, before = live_shapes(p), sha(p)
    with Live(p) as v:
        assert v.doc["diagram"] and not v.doc["stale"] and v.doc["svg"].count('id="fs') > 3
        assert sha(p) == before, "looking at a slide must not change it"
        v.edit("move", "enc", dx=-6, dy=20)
        b = live_shapes(p)
        assert abs(b["enc"].top - a["enc"].top - 20 * 12700) < 20 and b["dec"].top == a["dec"].top
        w, w0 = b["arrow enc->dec"], a["arrow enc->dec"]
        assert abs(w.height - w0.height - 20 * 12700) < 200 and abs(w.width - w0.width - 6 * 12700) < 200
        assert b["arrow dec->out"].top == a["arrow dec->out"].top
        assert "stCxn" in open_slide_xml(p) and v.doc["stale"]
        assert "follow" in v.refuses(409, v.edit, "move", "arrow enc->dec", dx=5, dy=5)
        v.edit("text", "enc", text="A <b> & c")
        assert live_shapes(p)["enc"].text_frame.text == "A <b> & c"
        v.edit("undo")
        v.edit("undo")
        assert live_shapes(p)["enc"].top == a["enc"].top and sha(p) == before and not v.doc["stale"]
        v.edit("redo")
        assert live_shapes(p)["enc"].top == b["enc"].top and v.doc["redo"] == 1
        v.edit("delete", "out")
        assert "out" not in live_shapes(p)
    assert os.path.isdir(f"{TMP}/lv1/.figstudio-history"), "the first edit keeps a copy"


@test
def live_restyles_a_chart_and_keeps_data_in_place():
    def draw(v):
        fig, ax = fs.figure(preset="ieee")
        R.bars(ax, ["a", "b"], {"Base": [1, v], "Ours": [2, 1]})
        ax.legend()
        fs.save(fig, f"{TMP}/lv2/fig", quiet=True)
    draw(2)
    p, pdf = f"{TMP}/lv2/fig.pptx", f"{TMP}/lv2/fig.pdf"
    old_pdf = sha(pdf)
    with Live(p) as v:
        assert not v.doc["diagram"]
        bar = next(n["name"] for n in v.doc["nodes"].values() if n["name"].startswith("Bar: Base"))
        assert "data" in v.refuses(409, v.edit, "move", bar, dx=0, dy=-10)
        fill = v.node(bar)["fill"]
        count = sum(n.get("fill") == fill for n in v.doc["nodes"].values())
        for c in ("#112233", "#CC5500"):  # dragging in the colour picker is one step for undo
            v.edit("color", bar, target="fill", value=c, everywhere=True, key="c")
        assert v.doc["undo"] == 1 and count >= 3
        assert sum(n.get("fill") == "#CC5500" for n in v.doc["nodes"].values()) == count
        v.edit("color", bar, target="line", value="#0000AA", everywhere=True)  # white edges are not a series colour
        blue = [n["name"] for n in v.doc["nodes"].values() if "#0000AA" in (n.get("fill"), n.get("line"), n.get("color"))]
        assert len(blue) == 2 and all(n.startswith("Bar: Base") for n in blue), blue
        v.edit("move", "Legend", dx=-8, dy=6)
        label = next(n["name"] for n in v.doc["nodes"].values() if n.get("text") == "a")
        v.edit("font", label, size=9, bold=True)
        assert v.node(label)["size"] == 9 and v.node(label)["bold"]
        assert sha(pdf) == old_pdf
        v.doc = v("/sync", {})
        assert sha(pdf) != old_pdf and not v.doc["stale"]
        legend = live_shapes(p)["Legend"].left
    draw(3)
    with Live(p) as v:  # the edits survive new data
        assert sum(n.get("fill") == "#CC5500" for n in v.doc["nodes"].values()) == count
        assert v.node(label)["bold"] and abs(live_shapes(p)["Legend"].left - legend) < 12700


@test
def live_follows_the_file_and_the_script():
    code = (f"import figstudio as fs\nfig, ax = fs.figure(preset='ieee')\nax.plot([0, 1], [0, 1])\n"
            f"ax.set_xlabel('%s')\nfs.save(fig, r'{TMP}/lv3/fig')\n")
    os.makedirs(f"{TMP}/lv3")
    script, p = f"{TMP}/lv3/make.py", f"{TMP}/lv3/fig.pptx"

    def write(text):
        with open(script, "w", encoding="utf-8") as f:
            f.write(text)
    write(code % "first")
    exec(compile(code % "first", script, "exec"), {})
    from pptx import Presentation

    def retype(old, new):
        pr = Presentation(p)
        next(r for s in walk(pr.slides[0].shapes) if s.has_text_frame for q in s.text_frame.paragraphs
             for r in q.runs if r.text == old).text = new
        pr.save(p)
    texts = lambda v: [n.get("text") for n in v.doc["nodes"].values()]
    with Live(p, script=script) as v:
        rev = v.doc["rev"]
        retype("first", "by hand")
        v.until(lambda s: s["rev"] != rev)
        assert "by hand" in texts(v)
        assert "just changed" in v.refuses(409, v, "/edit", dict(op="undo", rev=rev))
        lock = f"{TMP}/lv3/~$fig.pptx"
        open(lock, "w").close()
        label = next(n["name"] for n in v.doc["nodes"].values() if n.get("text") == "by hand")
        assert "PowerPoint" in v.refuses(409, v.edit, "font", label, bold=True)
        os.remove(lock)
        write("raise SystemExit('boom')\n")
        v.until(lambda s: s["failed"])
        assert "boom" in v.doc["log"] and "by hand" in texts(v)
        rev = v.doc["rev"]
        write(code % "second")
        v.until(lambda s: s["rev"] != rev and not s["running"])
        assert not v.doc["failed"] and "second" in texts(v)


@test
def live_view_is_private():
    import urllib.request
    fig, ax = fs.figure(preset="ieee")
    ax.plot([0, 1], [0, 1])
    fs.save(fig, f"{TMP}/lv4/fig", quiet=True)
    p = f"{TMP}/lv4/fig.pptx"
    before = sha(p)
    with Live(p) as v:
        assert v.server.server_address[0] == "127.0.0.1"
        assert "token" in v.refuses(403, v, "/doc", **{"X-Figstudio-Token": "guess"})
        v.refuses(403, v, "/state", Host="evil.example:80")
        v.refuses(400, v, "/edit", dict(op="undo"), **{"Content-Type": "text/plain"})
        rev = v.doc["rev"]
        for bad in (dict(op="move", ids=[0], dx=float("nan"), dy=0), dict(op="move", ids=["0"], dx=1, dy=1), dict(op="exec", ids=[0]),
                    dict(op="move", ids=[10 ** 6], dx=1, dy=1), dict(op="color", ids=[0], target="fill", value="red;")):
            try:
                v("/edit", dict(bad, rev=rev))
                raise AssertionError(bad)
            except urllib.error.HTTPError as e:
                assert e.code in (400, 409), (bad, e.code)
        assert sha(p) == before
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(v.url) as r:
            page, policy = r.read().decode(), r.headers["Content-Security-Policy"]
        assert "__NONCE__" not in page and "default-src 'none'" in policy


failed = [n for n, e in results if e]
print(f"\n{len(results) - len(failed)}/{len(results)} passed" + (f"; failed: {', '.join(failed)}" if failed else ""))
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if failed else 0)
