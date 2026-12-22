"""Chart recipes with publication defaults baked in.

Each recipe draws into an existing Axes and returns it, so recipes compose with figure(),
panel_labels() and save(). Data can be lists, NumPy arrays or pandas objects. The docstring
of each recipe says when to use it; references/chart-chooser.md has the full decision guide.
"""
import numpy as np
from matplotlib import rcParams
from matplotlib.colors import TwoSlopeNorm, to_hex

from . import colors as C
from . import palettes, styles
from .core import direct_labels


def _cycle(n, colors=None, highlight=None, names=None):
    if colors is not None:
        return list(colors)[:n] if not isinstance(colors, dict) else [colors[k] for k in names]
    if highlight is not None:
        idx = names.index(highlight) if names and highlight in names else int(highlight)
        p = styles.PRESETS[styles.current_preset()]
        focus = p.get("focus")
        if not focus:
            return palettes.highlight(n - 1, idx)
        soft = [c for c in palettes.get(p["palette"]) if c != focus]
        cols = soft[:n - 1] if n - 1 <= len(soft) else [palettes.HIGHLIGHT["context"]] * (n - 1)
        return cols[:idx] + [focus] + cols[idx:]
    cyc = rcParams["axes.prop_cycle"].by_key()["color"]
    if n > len(cyc):
        raise ValueError(f"{n} series but the palette has {len(cyc)} colours; use small multiples or highlight=")
    return cyc[:n]


MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]
LINESTYLES = ["-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1, 1, 1))]


def lines(ax, x, ys, err=None, labels="direct", highlight=None, colors=None, markers="auto", linestyles=False,
          band_alpha=0.18, logx=False, logy=False, xlabel=None, ylabel=None):
    """Trends over an ordered x (epochs, sizes, time, budget). ys: {name: y}.

    err: {name: std} (symmetric band) or {name: (lo, hi)}. labels: 'direct' (text at line end,
    best for <= 6 series), 'legend', or None. highlight: the one series to emphasise; the
    rest turn grey (soft colours in the `anchor` presets). markers='auto' adds markers when there are <= 12 x points.
    """
    names = list(ys)
    cols = _cycle(len(names), colors, highlight, names)
    x = np.asarray(x)
    use_m = (markers is True) or (markers == "auto" and len(x) <= 12)
    for i, n in enumerate(names):
        y = np.asarray(ys[n], float)
        kw = dict(color=cols[i], label=n, zorder=3 if (highlight is None or n == highlight) else 2)
        if use_m:
            kw.update(marker=MARKERS[i % len(MARKERS)], markersize=rcParams["lines.markersize"],
                      markeredgecolor="white", markeredgewidth=0.4)
        if linestyles:
            kw["linestyle"] = LINESTYLES[i % len(LINESTYLES)]
        if highlight is not None and n != highlight:
            kw["linewidth"] = rcParams["lines.linewidth"] * 0.8
        ax.plot(x, y, **kw)
        if err is not None and n in err:
            e = err[n]
            lo, hi = (y - np.asarray(e), y + np.asarray(e)) if np.ndim(e) == 1 or np.isscalar(e) else map(np.asarray, e)
            ax.fill_between(x, lo, hi, color=cols[i], alpha=band_alpha, lw=0, label=f"_{n} band", zorder=1)
    if logx:
        ax.set_xscale("log")
        plain_log(ax.xaxis)
    if logy:
        ax.set_yscale("log")
        plain_log(ax.yaxis)
    _labels(ax, xlabel, ylabel)
    if labels == "direct":
        direct_labels(ax)
    elif labels == "legend":
        ax.legend()
    return ax


def bars(ax, categories, values, err=None, horizontal=False, sort=False, annotate=False, fmt="{:.1f}",
         colors=None, highlight=None, baseline=None, hatches=False, legend=True, width=0.8,
         xlabel=None, ylabel=None):
    """Compare magnitudes across categories. values: list (one series) or {series: list}.

    err: same shape as values (symmetric) . horizontal=True for long category names or
    many categories. sort=True orders by the first series (not for ordinal categories).
    baseline: draw a reference line (e.g. chance level or the previous SOTA).
    """
    if not isinstance(values, dict):
        values = {"_": values}
        err = {"_": err} if err is not None else None
    names = list(values)
    cats = list(categories)
    order = np.arange(len(cats))
    if sort:
        order = np.argsort(np.asarray(values[names[0]], float))[::-1 if not horizontal else 1]
    cats = [cats[i] for i in order]
    k = len(names)
    cols = _cycle(k, colors, highlight if k > 1 else None, names)
    if k == 1 and highlight is not None:
        focus = styles.PRESETS[styles.current_preset()].get("focus", palettes.HIGHLIGHT["focus"])
        cols = [focus if c == highlight else palettes.HIGHLIGHT["context"] for c in cats]
    w = width / k
    pos = np.arange(len(cats))
    for i, n in enumerate(names):
        v = np.asarray(values[n], float)[order]
        e = np.asarray(err[n], float)[order] if err and n in err and err[n] is not None else None
        off = pos - width / 2 + w * (i + 0.5)
        color = cols if (k == 1 and highlight is not None) else cols[i]
        kw = dict(color=color, label=n, edgecolor="white" if not hatches else "#333333", linewidth=0.3)
        if hatches and k > 1:
            kw["hatch"] = ["", "///", "...", "xxx", "\\\\\\", "++"][i % 6]
        ekw = dict(elinewidth=rcParams["axes.linewidth"], capsize=1.5, ecolor="#333333")
        if horizontal:
            bc = ax.barh(off, v, height=w * 0.92, xerr=e, error_kw=ekw, **kw)
        else:
            bc = ax.bar(off, v, width=w * 0.92, yerr=e, error_kw=ekw, **kw)
        if annotate:
            ax.bar_label(bc, labels=[fmt.format(x) for x in v], padding=1.5,
                         fontsize=rcParams["xtick.labelsize"])
    if horizontal:
        ax.set_yticks(pos, cats)
        ax.invert_yaxis()
        ax.grid(axis="x", visible=rcParams["axes.grid"]) if rcParams["axes.grid"] else None
        ax.grid(axis="y", visible=False)
    else:
        ax.set_xticks(pos, cats)
        if max(len(str(c)) for c in cats) * len(cats) > 60:
            ax.tick_params(axis="x", rotation=30)
            for t in ax.get_xticklabels():
                t.set_ha("right")
                t.set_rotation_mode("anchor")
    if baseline is not None:
        val, lab = baseline if isinstance(baseline, tuple) else (baseline, None)
        (ax.axvline if horizontal else ax.axhline)(val, color="#555555", lw=rcParams["axes.linewidth"],
                                                    ls="--", zorder=0.5, label="_baseline")
        if lab:
            if horizontal:
                ax.annotate(lab, xy=(val, 1), xycoords=("data", "axes fraction"), xytext=(2, -2),
                            textcoords="offset points", ha="left", va="top", fontsize=rcParams["xtick.labelsize"],
                            color="#555555")
            else:  # in the right margin, where no bar can sit under it
                ax.annotate(lab, xy=(1, val), xycoords=("axes fraction", "data"), xytext=(2, 0),
                            textcoords="offset points", ha="left", va="center", annotation_clip=False,
                            fontsize=rcParams["xtick.labelsize"], color="#555555")
    if k > 1 and legend:
        ax.legend(ncols=min(k, 4), loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    _labels(ax, xlabel, ylabel)
    return ax


def metric_panels(axes, methods, metrics, err=None, better=None, refs=None, colors=None, highlight=None,
                  fmt="{:.2f}", annotate=True):
    """One small panel per metric, one bar per method: the usual "we compare on 3-5 metrics" figure.

    metrics: {"AUROC": [one value per method], ...}; err: same shape. better: {"RMSE": "min"}; the
    title gets an up or down arrow (default "max"; None for no arrow). refs: {"Zero-shot": {"AUROC": 0.5}} draws a
    labelled reference line. colors: palettes.roles(...) or a list; highlight: name of our method.
    Method names go into one shared legend: call fs.legend_row(fig) afterwards. Bars start at zero;
    if the differences then disappear, use dots() instead of cutting the axis.
    """
    methods, axes = list(methods), list(np.ravel(axes))
    cols = _cycle(len(methods), colors, highlight, methods)
    aw = rcParams["axes.linewidth"]
    for ax, (metric, vals) in zip(axes, metrics.items()):
        v = np.asarray(vals, float)
        e = np.asarray(err[metric], float) if err and err.get(metric) is not None else np.zeros(len(v))
        for i, m in enumerate(methods):
            ax.bar(i, v[i], width=0.82, color=cols[i], label=m, edgecolor="none", zorder=2)
            if e[i]:
                ax.errorbar(i, v[i], yerr=e[i], fmt="none", ecolor="#222222", elinewidth=aw * 0.8, capsize=1.8,
                            capthick=aw * 0.8, zorder=3)
            if annotate:
                on_line = any(at.get(metric) is not None for at in (refs or {}).values())
                ax.annotate(fmt.format(v[i]), (i, max(v[i] + e[i], 0)), xytext=(0, 2), textcoords="offset points",
                            ha="center", va="bottom", fontsize=rcParams["xtick.labelsize"], zorder=4,
                            bbox=dict(fc=ax.get_facecolor(), ec="none", pad=0.4) if on_line else None)
        for k, (name, at) in enumerate((refs or {}).items()):
            if at.get(metric) is not None:
                ax.axhline(at[metric], color=["#444444", "#B22222", "#C65D00"][k % 3], lw=aw, zorder=1,
                           ls=["--", (0, (5, 2)), "-"][k % 3], label=name)
        way = (better or {}).get(metric, "max")
        ax.set_title(metric + {"max": " \u2191", "min": " \u2193"}.get(way, ""))
        ax.set_xticks([])
        ax.grid(False)
        ax.margins(x=0.06, y=0.14 if annotate else 0.05)
        if (v - e).min() >= 0:
            ax.set_ylim(bottom=0)
    return axes


def dots(ax, labels, est, lo=None, hi=None, err=None, ref=None, groups=None, color=None, xlabel=None,
         sort=False, log=False):
    """Estimates with intervals (forest plot, effect sizes, per-task scores with 95% CI).

    Prefer this to bars when the zero point is not meaningful or intervals matter.
    ref: vertical reference (0 for differences, 1 for ratios). groups: list of group names
    per row; rows are separated and coloured by group.
    """
    est = np.asarray(est, float)
    if err is not None:
        lo, hi = est - np.asarray(err), est + np.asarray(err)
    order = np.argsort(est) if sort else np.arange(len(est))
    y = np.arange(len(est))
    ug = list(dict.fromkeys(groups)) if groups is not None else [None]
    gcols = dict(zip(ug, _cycle(len(ug)) if groups is not None else [color or "#222222"]))
    for row, i in enumerate(order):
        c = gcols[groups[i]] if groups is not None else (color or "#222222")
        if lo is not None:
            ax.plot([lo[i], hi[i]], [row, row], color=c, lw=rcParams["lines.linewidth"], solid_capstyle="butt",
                    label="_ci")
        ax.plot(est[i], row, "o", color=c, ms=rcParams["lines.markersize"] * 1.1, zorder=3,
                label=(groups[i] if groups is not None and groups[i] not in [groups[j] for j in order[:row]] else "_"))
    ax.set_yticks(y, [labels[i] for i in order])
    ax.invert_yaxis()
    if ref is not None:
        ax.axvline(ref, color="#777777", lw=rcParams["axes.linewidth"], ls="--", zorder=0)
    if log:
        ax.set_xscale("log")
    ax.grid(axis="y", visible=False)
    if groups is not None:
        ax.legend(loc="best")
    _labels(ax, xlabel, None)
    return ax


def heatmap(ax, M, row_labels=None, col_labels=None, cmap=None, center=None, annotate=None, fmt="{:.2f}",
            cbar=True, cbar_label=None, vmin=None, vmax=None, square=True, gridlines=True):
    """Matrix values (confusion matrix, attention, correlation, metric over two factors).

    center: a midpoint (0 for correlations/differences) switches to a diverging map.
    annotate: write values in cells (default when the matrix has <= 150 cells).
    """
    M = np.asarray(M, float)
    if cmap is None:
        cmap = "RdBu_r" if center is not None else "viridis"
    norm = None
    if center is not None:
        lim = np.nanmax(np.abs(M - center))
        norm = TwoSlopeNorm(vcenter=center, vmin=vmin if vmin is not None else center - lim,
                            vmax=vmax if vmax is not None else center + lim)
        vmin = vmax = None
    im = ax.imshow(M, cmap=cmap, norm=norm, vmin=vmin, vmax=vmax, aspect="equal" if square else "auto",
                   interpolation="nearest")
    ax.grid(False)
    if row_labels is not None:
        ax.set_yticks(range(M.shape[0]), row_labels)
    if col_labels is not None:
        ax.set_xticks(range(M.shape[1]), col_labels)
        if max(len(str(c)) for c in col_labels) > 3:
            ax.tick_params(axis="x", rotation=45)
            for t in ax.get_xticklabels():
                t.set_ha("right")
                t.set_rotation_mode("anchor")
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    if gridlines and M.size <= 400:
        ax.set_xticks(np.arange(M.shape[1] + 1) - 0.5, minor=True)
        ax.set_yticks(np.arange(M.shape[0] + 1) - 0.5, minor=True)
        ax.grid(which="minor", color="white", linewidth=0.6)
        ax.tick_params(which="minor", length=0)
    if annotate is None:
        annotate = M.size <= 150
    if annotate:
        cm = im.get_cmap()
        fs = rcParams["xtick.labelsize"] * (0.9 if M.size > 60 else 1)
        for (i, j), v in np.ndenumerate(M):
            if np.isnan(v):
                continue
            bg = to_hex(cm(im.norm(v)))
            ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=fs, color=C.text_on(bg))
    if cbar:
        cb = ax.figure.colorbar(im, ax=ax, fraction=0.046, pad=0.03, shrink=0.9)
        cb.outline.set_visible(False)
        cb.ax.tick_params(length=2)
        if cbar_label:
            cb.set_label(cbar_label)
    return ax


def confusion(ax, M, labels, normalize=True, **kw):
    """Confusion matrix: rows = true class, columns = predicted; normalised per row."""
    M = np.asarray(M, float)
    if normalize:
        M = M / M.sum(axis=1, keepdims=True)
    heatmap(ax, M, labels, labels, cmap=kw.pop("cmap", "Blues"), fmt=kw.pop("fmt", "{:.2f}" if normalize else "{:.0f}"),
            vmin=0, vmax=1 if normalize else None, **kw)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    return ax


def scatter(ax, x, y, groups=None, labels=None, fit=False, diag=False, size=None, alpha=None, colors=None,
            xlabel=None, ylabel=None, legend=True):
    """Relationship between two quantities. groups: category per point (colour + marker).

    labels: text per point (only for a handful of named points). fit: least-squares line with
    r. diag: y = x reference (predicted vs. observed).
    """
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    alpha = alpha if alpha is not None else (0.9 if n < 200 else 0.5 if n < 2000 else 0.25)
    s = size if size is not None else (rcParams["lines.markersize"] ** 2 * (1 if n < 500 else 0.4))
    if groups is None:
        ax.scatter(x, y, s=s, alpha=alpha, color=(colors or _cycle(1))[0], linewidths=0, label="_pts")
    else:
        g = np.asarray(groups)
        ug = list(dict.fromkeys(g.tolist()))
        cols = _cycle(len(ug), colors)
        for i, k in enumerate(ug):
            m = g == k
            ax.scatter(x[m], y[m], s=s, alpha=alpha, color=cols[i], marker=MARKERS[i % len(MARKERS)], linewidths=0,
                       label=str(k))
        if legend:
            ax.legend(markerscale=1.2, handletextpad=0.2)
    if fit:
        ok = np.isfinite(x) & np.isfinite(y)
        b, a = np.polyfit(x[ok], y[ok], 1)
        xx = np.linspace(np.nanmin(x), np.nanmax(x), 50)
        r = np.corrcoef(x[ok], y[ok])[0, 1]
        ax.plot(xx, a + b * xx, color="#333333", lw=rcParams["lines.linewidth"] * 0.8, label="_fit")
        ax.annotate(f"r = {r:.2f}", xy=(0.03, 0.97), xycoords="axes fraction", ha="left", va="top")
    if diag:
        lo = min(np.nanmin(x), np.nanmin(y))
        hi = max(np.nanmax(x), np.nanmax(y))
        ax.plot([lo, hi], [lo, hi], color="#888888", lw=rcParams["axes.linewidth"], ls="--", label="_diag", zorder=0)
        ax.set_aspect("equal", adjustable="datalim")
    if labels is not None:
        for xi, yi, t in zip(x, y, labels):
            if t:
                point_label(ax, xi, yi, t)
    _labels(ax, xlabel, ylabel)
    return ax


def distribution(ax, data, kind="box+strip", colors=None, horizontal=False, ylabel=None, bins=30, seed=0):
    """Compare distributions across groups. data: {group: values}.

    kind: 'box+strip' (default; shows every point for n < 300), 'violin', 'raincloud'
    (half violin + box + points), 'hist' (overlaid, <= 3 groups), 'ecdf' (many groups or
    heavy tails).
    """
    names = list(data)
    vals = [np.asarray(data[n], float) for n in names]
    vals = [v[np.isfinite(v)] for v in vals]
    cols = _cycle(len(names), colors)
    rng = np.random.default_rng(seed)
    pos = np.arange(1, len(names) + 1)
    lw = rcParams["axes.linewidth"]
    if kind in ("box+strip", "box", "raincloud", "violin"):
        if kind in ("violin", "raincloud"):
            parts = ax.violinplot(vals, positions=pos, vert=not horizontal, showextrema=False, widths=0.7)
            for i, b in enumerate(parts["bodies"]):
                b.set_facecolor(cols[i]); b.set_alpha(0.35); b.set_edgecolor("none")
                if kind == "raincloud":
                    path = b.get_paths()[0]
                    v = path.vertices
                    axis = 0 if not horizontal else 1
                    v[:, axis] = np.clip(v[:, axis], -np.inf, pos[i]) if not horizontal else np.clip(v[:, axis], pos[i], np.inf)
        bp = ax.boxplot(vals, positions=pos, vert=not horizontal, widths=0.18 if kind != "box" else 0.5,
                        patch_artist=True, showfliers=kind == "box", medianprops=dict(color="#111111", lw=lw * 1.5),
                        whiskerprops=dict(lw=lw), capprops=dict(lw=0), boxprops=dict(lw=lw))
        for i, b in enumerate(bp["boxes"]):
            b.set_facecolor("white" if kind != "box" else cols[i])
            b.set_edgecolor("#222222")
        if kind in ("box+strip", "raincloud"):
            for i, v in enumerate(vals):
                if len(v) > 300:
                    continue
                off = 0.22 if kind == "raincloud" else 0
                j = pos[i] + off + rng.uniform(-0.07, 0.07, len(v))
                xy = (v, j) if horizontal else (j, v)
                ax.scatter(*xy, s=rcParams["lines.markersize"] ** 2 * 0.5, color=cols[i], alpha=0.7, linewidths=0,
                           zorder=3, label="_pts")
        (ax.set_yticks if horizontal else ax.set_xticks)(pos, names)
        ax.grid(axis="x" if not horizontal else "y", visible=False)
    elif kind == "hist":
        edges = np.histogram_bin_edges(np.concatenate(vals), bins=bins)
        for i, v in enumerate(vals):
            ax.hist(v, bins=edges, color=cols[i], alpha=0.45 if len(vals) > 1 else 0.85, label=names[i],
                    edgecolor="none")
            ax.hist(v, bins=edges, histtype="step", color=cols[i], lw=lw * 1.2, label="_")
        if len(vals) > 1:
            ax.legend()
    elif kind == "ecdf":
        for i, v in enumerate(vals):
            s = np.sort(v)
            ax.step(s, np.arange(1, len(s) + 1) / len(s), where="post", color=cols[i], label=names[i])
        ax.set_ylim(0, 1.01)
        direct_labels(ax) if len(vals) <= 6 else ax.legend()
    if ylabel:
        (ax.set_xlabel if horizontal and kind not in ("hist", "ecdf") else ax.set_ylabel)(ylabel)
    return ax


def stacked(ax, categories, parts, normalize=True, horizontal=True, colors=None, annotate=True, min_label=0.08,
            xlabel=None):
    """Composition of a whole (error types, time breakdown, label mix). parts: {part: values}.

    normalize=True shows shares (100%); horizontal is easier to read for long names.
    """
    names = list(parts)
    V = np.array([np.asarray(parts[n], float) for n in names])
    if normalize:
        V = V / V.sum(axis=0, keepdims=True)
    cols = _cycle(len(names), colors, names=names)
    left = np.zeros(V.shape[1])
    pos = np.arange(V.shape[1])
    for i, n in enumerate(names):
        if horizontal:
            bc = ax.barh(pos, V[i], left=left, color=cols[i], label=n, height=0.7, edgecolor="white", linewidth=0.4)
        else:
            bc = ax.bar(pos, V[i], bottom=left, color=cols[i], label=n, width=0.7, edgecolor="white", linewidth=0.4)
        if annotate:
            labs = [(f"{v:.0%}" if normalize else f"{v:g}") if v >= (min_label if normalize else 0) else "" for v in V[i]]
            ax.bar_label(bc, labels=labs, label_type="center", fontsize=rcParams["xtick.labelsize"] * 0.95,
                         color=C.text_on(cols[i]))
        left += V[i]
    if horizontal:
        ax.set_yticks(pos, categories)
        ax.invert_yaxis()
        if normalize:
            ax.set_xlim(0, 1)
            ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    else:
        ax.set_xticks(pos, categories)
        if normalize:
            ax.set_ylim(0, 1)
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.grid(False)
    ax.legend(ncols=min(len(names), 4), loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    if xlabel:
        ax.set_xlabel(xlabel)
    return ax


def slope(ax, labels, before, after, names=("Before", "After"), highlight=None, fmt="{:.1f}"):
    """Paired change between two conditions for a few items (e.g. per-language score before/after)."""
    before, after = np.asarray(before, float), np.asarray(after, float)
    for i, lab in enumerate(labels):
        up = after[i] >= before[i]
        c = (palettes.HIGHLIGHT["focus"] if lab == highlight else palettes.HIGHLIGHT["context-dark"]) if highlight \
            else ("#0072B2" if up else "#D55E00")
        ax.plot([0, 1], [before[i], after[i]], color=c, marker="o", label=f"_{lab}")
        ax.annotate(f"{lab} {fmt.format(before[i])}", (0, before[i]), xytext=(-4, 0), textcoords="offset points",
                    ha="right", va="center", color=c, fontsize=rcParams["xtick.labelsize"])
        ax.annotate(fmt.format(after[i]), (1, after[i]), xytext=(4, 0), textcoords="offset points", ha="left",
                    va="center", color=c, fontsize=rcParams["xtick.labelsize"])
    ax.set_xticks([0, 1], names)
    ax.set_xlim(-0.35, 1.25)
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    ax.grid(False)
    return ax


def pareto(ax, cost, score, labels=None, groups=None, lower_cost_better=True, logx=False, xlabel="Cost",
           ylabel="Score", ours=None):
    """Trade-off between cost (params, FLOPs, latency, $) and quality; draws the frontier.

    ours: label of the proposed method, drawn as a star and annotated in bold.
    """
    cost, score = np.asarray(cost, float), np.asarray(score, float)
    order = np.argsort(cost if lower_cost_better else -cost)
    front, best = [], -np.inf
    for i in order:
        if score[i] > best:
            front.append(i)
            best = score[i]
    ax.plot(cost[front], score[front], color="#999999", lw=rcParams["axes.linewidth"] * 1.5, ls="--",
            zorder=1, label="_frontier")
    scatter(ax, cost, score, groups=groups, legend=groups is not None)
    if labels is not None:
        for i, t in enumerate(labels):
            bold = ours is not None and t == ours
            if bold:
                ax.scatter(cost[i], score[i], marker="*", s=rcParams["lines.markersize"] ** 2 * 4,
                           color=palettes.HIGHLIGHT["focus"], zorder=4, label="_ours", linewidths=0)
    if logx:
        ax.set_xscale("log")
        plain_log(ax.xaxis)
    ax.margins(x=0.06, y=0.12)  # room for labels
    if labels is not None:
        for i, t in enumerate(labels):
            # frontier points: put the label on the side the rising frontier line does not cross
            below = i in front and lower_cost_better
            point_label(ax, cost[i], score[i], t, bold=ours is not None and t == ours, below=below)
    _labels(ax, xlabel, ylabel)
    return ax


def ablation(ax, names, deltas, err=None, ref_name="Full model", fmt="{:+.1f}", unit=""):
    """Effect of removing/adding components, as change from the full model (0 line)."""
    d = np.asarray(deltas, float)
    cols = ["#D55E00" if v < 0 else "#0072B2" for v in d]
    pos = np.arange(len(names))
    ax.barh(pos, d, xerr=err, color=cols, height=0.6, error_kw=dict(elinewidth=rcParams["axes.linewidth"], capsize=1.5))
    ax.axvline(0, color="#222222", lw=rcParams["axes.linewidth"])
    ax.set_yticks(pos, names)
    ax.invert_yaxis()
    span = np.nanmax(np.abs(d)) or 1
    for p, v in zip(pos, d):
        ax.annotate(fmt.format(v) + unit, (v, p), xytext=(3 if v >= 0 else -3, 0), textcoords="offset points",
                    ha="left" if v >= 0 else "right", va="center", fontsize=rcParams["xtick.labelsize"])
    ax.set_xlim(min(d.min(), 0) - 0.35 * span, max(d.max(), 0) + 0.35 * span)
    ax.set_xlabel(f"Change vs. {ref_name}")
    ax.grid(axis="y", visible=False)
    return ax


def calibration(ax, confidence, correct, bins=10, label="Model", color=None):
    """Reliability diagram: accuracy per confidence bin against the diagonal; reports ECE."""
    conf, corr = np.asarray(confidence, float), np.asarray(correct, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(conf, edges) - 1, 0, bins - 1)
    acc = np.array([corr[idx == b].mean() if np.any(idx == b) else np.nan for b in range(bins)])
    cnt = np.array([np.sum(idx == b) for b in range(bins)])
    mid = (edges[:-1] + edges[1:]) / 2
    ece = np.nansum(cnt / cnt.sum() * np.abs(acc - np.array([conf[idx == b].mean() if cnt[b] else 0 for b in range(bins)])))
    c = color or _cycle(1)[0]
    ax.bar(mid, acc, width=1 / bins * 0.92, color=c, alpha=0.85, label=f"{label} (ECE {ece:.3f})")
    ax.plot([0, 1], [0, 1], ls="--", color="#777777", lw=rcParams["axes.linewidth"], label="_perfect")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    _labels(ax, "Confidence", "Accuracy")
    ax.legend(loc="upper left")
    return ax


def roc(ax, curves, chance=True):
    """ROC curves. curves: {name: (fpr, tpr)}; AUC is computed and put in the label."""
    for i, (n, (fpr, tpr)) in enumerate(curves.items()):
        fpr, tpr = np.asarray(fpr), np.asarray(tpr)
        auc = np.trapezoid(tpr, fpr) if hasattr(np, "trapezoid") else np.trapz(tpr, fpr)
        ax.plot(fpr, tpr, label=f"{n} ({auc:.3f})", color=_cycle(len(curves))[i])
    if chance:
        ax.plot([0, 1], [0, 1], ls=":", color="#888888", lw=rcParams["axes.linewidth"], label="_chance")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1.01)
    ax.set_aspect("equal")
    _labels(ax, "False positive rate", "True positive rate")
    ax.legend(loc="lower right", title="AUC")
    return ax


def volcano(ax, log2fc, pvalues, fc=1.0, alpha=0.05, labels=None, top=8):
    """Differential expression: log2 fold change vs -log10 p; significant up/down coloured."""
    x = np.asarray(log2fc, float)
    p = np.asarray(pvalues, float)
    y = -np.log10(np.clip(p, 1e-300, 1))
    up = (x >= fc) & (p < alpha)
    dn = (x <= -fc) & (p < alpha)
    ns = ~(up | dn)
    s = rcParams["lines.markersize"] ** 2 * 0.5
    ax.scatter(x[ns], y[ns], s=s, color="#BBBBBB", linewidths=0, label="n.s.")
    ax.scatter(x[up], y[up], s=s, color="#D55E00", linewidths=0, label=f"Up ({up.sum()})")
    ax.scatter(x[dn], y[dn], s=s, color="#0072B2", linewidths=0, label=f"Down ({dn.sum()})")
    for v in (fc, -fc):
        ax.axvline(v, color="#888888", ls="--", lw=rcParams["axes.linewidth"])
    ax.axhline(-np.log10(alpha), color="#888888", ls="--", lw=rcParams["axes.linewidth"])
    if labels is not None:
        sig = np.where(up | dn)[0]
        for i in sig[np.argsort(-y[sig])][:top]:
            point_label(ax, x[i], y[i], labels[i], dx=2)
    _labels(ax, r"log$_2$ fold change", r"$-$log$_{10}$ $p$")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=3, markerscale=1.5, frameon=False,
              handletextpad=0.1, columnspacing=0.8)
    return ax


def survival(ax, times, events, groups=None, ci=True, at_risk=False):
    """Kaplan-Meier curves with Greenwood 95% bands. events: 1 = event, 0 = censored."""
    t = np.asarray(times, float)
    e = np.asarray(events, int)
    g = np.asarray(groups) if groups is not None else np.zeros(len(t))
    ug = list(dict.fromkeys(g.tolist()))
    cols = _cycle(len(ug))
    for k, grp in enumerate(ug):
        m = g == grp
        tt, ee = t[m], e[m]
        uniq = np.unique(tt[ee == 1])
        S, var, xs, ys, lo, hi = 1.0, 0.0, [0], [1.0], [1.0], [1.0]
        for u in uniq:
            n = np.sum(tt >= u)
            d = np.sum((tt == u) & (ee == 1))
            S *= 1 - d / n
            var += d / (n * (n - d)) if n > d else 0
            se = S * np.sqrt(var)
            xs.append(u); ys.append(S); lo.append(max(0, S - 1.96 * se)); hi.append(min(1, S + 1.96 * se))
        xs.append(tt.max()); ys.append(ys[-1]); lo.append(lo[-1]); hi.append(hi[-1])
        ax.step(xs, ys, where="post", color=cols[k], label=str(grp) if groups is not None else "_km")
        if ci:
            ax.fill_between(xs, lo, hi, step="post", color=cols[k], alpha=0.15, lw=0, label="_ci")
        cens = tt[ee == 0]
        if len(cens):
            sv = [ys[max(0, np.searchsorted(xs, c, side="right") - 1)] for c in cens]
            ax.plot(cens, sv, "|", color=cols[k], ms=rcParams["lines.markersize"] * 1.2, label="_cens")
    ax.set_ylim(0, 1.02)
    _labels(ax, "Time", "Survival probability")
    if groups is not None:
        ax.legend()
    return ax


def bar_points(ax, groups, error="sd", colors=None, comparisons=None, ylabel=None, seed=0, width=0.6):
    """Mean bars with every replicate shown as a point (biology, medicine, psychology).

    groups: {condition: values}. error: 'sd' | 'sem' | 'ci95' | None.
    comparisons: [(i, j, "P = 0.003"), ...] drawn as brackets above the bars; write exact
    P values (or effect sizes) rather than stars, and state n and the test in the caption.
    """
    names = list(groups)
    vals = [np.asarray(groups[n], float) for n in names]
    cols = _cycle(len(names), colors)
    rng = np.random.default_rng(seed)
    means = np.array([v.mean() for v in vals])
    if error == "sd":
        err = [v.std(ddof=1) for v in vals]
    elif error == "sem":
        err = [v.std(ddof=1) / np.sqrt(len(v)) for v in vals]
    elif error == "ci95":
        err = [1.96 * v.std(ddof=1) / np.sqrt(len(v)) for v in vals]
    else:
        err = None
    pos = np.arange(len(names))
    ax.bar(pos, means, width=width, color=[C.tint(c, 0.55) for c in cols], edgecolor=cols, linewidth=0.8,
           yerr=err, error_kw=dict(elinewidth=rcParams["axes.linewidth"] * 1.2, capsize=2, ecolor="#222222"),
           label="_means")
    for i, v in enumerate(vals):
        ax.scatter(pos[i] + rng.uniform(-width / 4, width / 4, len(v)), v, s=rcParams["lines.markersize"] ** 2 * 0.6,
                   color=cols[i], edgecolor="white", linewidths=0.3, zorder=3, label="_points")
    ax.set_xticks(pos, names)
    ax.grid(axis="x", visible=False)
    if comparisons:
        top = max((v.max() for v in vals))
        span = top - min(0, min(v.min() for v in vals))
        step = 0.09 * span
        for k, (i, j, text) in enumerate(comparisons):
            y = top + step * (k + 0.6)
            h = step * 0.25
            ax.plot([pos[i], pos[i], pos[j], pos[j]], [y - h, y, y, y - h], color="#222222",
                    lw=rcParams["axes.linewidth"], label="_bracket")
            ax.text((pos[i] + pos[j]) / 2, y + h * 0.4, text, ha="center", va="bottom",
                    fontsize=rcParams["xtick.labelsize"])
        ax.set_ylim(top=top + step * (len(comparisons) + 0.9))
    _labels(ax, None, ylabel)
    return ax


def image_grid(fig, images, row_labels=None, col_labels=None, gap=0.02, highlight_col=None, zoom=None):
    """Qualitative comparison grid: methods as columns (bold headers), examples as rows.

    images: 2-D list [row][col] of arrays (H x W [x 3/4]). highlight_col: index of "ours",
    framed in the highlight colour. zoom: (x0, y0, x1, y1) in pixels of a detail to box in
    every panel, so fine differences are visible.
    Uses the whole figure; create it with fs.figure(..., aspect=rows/cols * img_aspect).
    """
    from matplotlib.patches import Rectangle
    nr, nc = len(images), len(images[0])
    fig.set_layout_engine("none")
    left = 0.06 if row_labels else 0.005
    top = 0.92 if col_labels else 0.995
    w = (0.995 - left - gap * (nc - 1)) / nc
    h = (top - 0.005 - gap * (nr - 1)) / nr
    axes = []
    for r in range(nr):
        row = []
        for c in range(nc):
            ax = fig.add_axes([left + c * (w + gap), top - (r + 1) * h - r * gap, w, h])
            ax.imshow(images[r][c], interpolation="nearest")
            ax.set_xticks([]); ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(highlight_col == c)
                s.set_color(palettes.HIGHLIGHT["focus"]); s.set_linewidth(1.5)
            if zoom is not None:
                x0, y0, x1, y1 = zoom
                ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=palettes.HIGHLIGHT["focus"],
                                       lw=0.8))
            if r == 0 and col_labels:
                ax.set_title(col_labels[c], fontsize=rcParams["axes.labelsize"],
                             fontweight="bold" if highlight_col == c else "normal", loc="center", pad=2)
            if c == 0 and row_labels:
                ax.set_ylabel(row_labels[r], fontsize=rcParams["axes.labelsize"])
            row.append(ax)
        axes.append(row)
    return axes


def scale_bar(ax, length, label, units_per_pixel=1.0, loc="lower right", color="white", pad=0.05, thickness=None):
    """Scale bar for microscopy, maps and renders. length in physical units; units_per_pixel
    converts to the image's data coordinates (pixels for imshow)."""
    from matplotlib.transforms import blended_transform_factory
    L = length / units_per_pixel
    x0, x1 = sorted(ax.get_xlim())
    xs = x1 - pad * (x1 - x0) - L if "right" in loc else x0 + pad * (x1 - x0)
    yf = pad if "lower" in loc else 1 - pad - 0.06
    tr = blended_transform_factory(ax.transData, ax.transAxes)
    ax.plot([xs, xs + L], [yf, yf], transform=tr, color=color, lw=thickness or rcParams["lines.linewidth"] * 2.5,
            solid_capstyle="butt", label="_scalebar")
    ax.text(xs + L / 2, yf + 0.015, label, transform=tr, color=color, ha="center", va="bottom",
            fontsize=rcParams["xtick.labelsize"], fontweight="bold")
    return ax


def point_label(ax, x, y, text, bold=False, color=None, dx=3, dy=2, below=False):
    """Label a data point; flips to the left near the right edge and never gets clipped.

    below: place the label under the point (it still goes above-left near the right edge).
    """
    fx, _ = ax.transAxes.inverted().transform(ax.transData.transform((x, y)))
    right = fx > 0.82
    under = below and not right
    return ax.annotate(text, (x, y), xytext=(-dx if right else dx, -dy if under else dy), textcoords="offset points",
                       va="top" if under else "baseline", ha="right" if right else "left", fontsize=rcParams["xtick.labelsize"],
                       fontweight="bold" if bold else "normal", color=color, annotation_clip=False,
                       clip_on=False)


def plain_log(axis):
    """Label a log axis 1, 10, 100 (or 0.1, 0.01) instead of 10^0, 10^1."""
    from matplotlib.ticker import FuncFormatter
    axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))


def _labels(ax, xlabel, ylabel):
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
