"""Results tables: booktabs LaTeX, a native PowerPoint table, and Markdown.

Conventions that reviewers expect: three rules only (top, mid, bottom), no vertical lines,
numbers right-aligned with the same decimals per column, the best value per column in
bold and the second best underlined, the direction of "better" stated in the header
(↑/↓), and uncertainty as ± or a smaller subscript.
"""
import math


class Table:
    def __init__(self, header, rows, groups=None, better=None, decimals=1, pm=None, caption=None, label=None,
                 highlight_rows=None, first_col_align="l", midrules=None, notes=None):
        """header: column names. rows: list of lists (first column is the row label).
        groups: [(title, span), ...] spanning header above `header` (first span covers the label column).
        better: per column 'max' | 'min' | None ('max' default for numeric columns if None given as 'auto').
        pm: optional matrix of ± values, same shape as rows (None cells allowed).
        highlight_rows: row indices to shade (e.g. 'ours'). midrules: row indices after which to draw a rule.
        """
        self.header, self.rows = list(header), [list(r) for r in rows]
        self.groups = groups
        n = len(self.header)
        self.better = better if isinstance(better, (list, tuple)) else [better] * n
        self.decimals = decimals if isinstance(decimals, (list, tuple)) else [decimals] * n
        self.pm = pm
        self.caption, self.label = caption, label
        self.highlight_rows = set(highlight_rows or [])
        self.first_col_align = first_col_align
        self.midrules = set(midrules or [])
        self.notes = notes

    # -- ranking ---------------------------------------------------------------
    def _ranks(self):
        ranks = {}
        for j in range(1, len(self.header)):
            b = self.better[j]
            if b not in ("max", "min"):
                continue
            vals = [(r[j], i) for i, r in enumerate(self.rows) if isinstance(r[j], (int, float)) and not
                    (isinstance(r[j], float) and math.isnan(r[j]))]
            if len(vals) < 2:
                continue
            uniq = sorted({round(v, self.decimals[j]) for v, _ in vals}, reverse=(b == "max"))
            for v, i in vals:
                rv = round(v, self.decimals[j])
                if rv == uniq[0]:
                    ranks[(i, j)] = 1
                elif len(uniq) > 2 and rv == uniq[1]:
                    ranks[(i, j)] = 2
        return ranks

    def _fmt(self, v, j):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if isinstance(v, float) and math.isnan(v):
                return "--"
            return f"{v:.{self.decimals[j]}f}" if isinstance(v, float) or self.decimals[j] else str(v)
        return str(v)

    def _arrow(self, j, latex=True):
        b = self.better[j]
        if b == "max":
            return r" $\uparrow$" if latex else " ↑"
        if b == "min":
            return r" $\downarrow$" if latex else " ↓"
        return ""

    # -- LaTeX -----------------------------------------------------------------
    def to_latex(self, float_env=True, small=True, star=False):
        ranks = self._ranks()
        n = len(self.header)
        cols = self.first_col_align + "r" * (n - 1)
        esc = lambda s: str(s).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")
        L = []
        env = "table*" if star else "table"
        if float_env:
            L += [rf"\begin{{{env}}}[t]", r"\centering"]
            if small:
                L.append(r"\small")
            if self.caption:
                L.append(rf"\caption{{{self.caption}}}")
            if self.label:
                L.append(rf"\label{{{self.label}}}")
        L += [rf"\begin{{tabular}}{{@{{}}{cols}@{{}}}}", r"\toprule"]
        if self.groups:
            cells, rules, c = [], [], 1
            for title, span in self.groups:
                cells.append(rf"\multicolumn{{{span}}}{{c}}{{{esc(title)}}}" if span > 1 else esc(title))
                if title and span >= 1 and c > 1:
                    rules.append(rf"\cmidrule(lr){{{c}-{c + span - 1}}}")
                c += span
            L.append(" & ".join(cells) + r" \\")
            if rules:
                L.append(" ".join(rules))
        L.append(" & ".join(esc(h) + (self._arrow(j) if j else "") for j, h in enumerate(self.header)) + r" \\")
        L.append(r"\midrule")
        for i, r in enumerate(self.rows):
            cells = []
            for j, v in enumerate(r):
                s = esc(self._fmt(v, j)) if j == 0 else self._fmt(v, j)
                if self.pm is not None and j and self.pm[i][j] is not None:
                    s += rf"\,{{\scriptsize$\pm${self.pm[i][j]:.{self.decimals[j]}f}}}"
                rk = ranks.get((i, j))
                if rk == 1:
                    s = rf"\textbf{{{s}}}"
                elif rk == 2:
                    s = rf"\underline{{{s}}}"
                cells.append(s)
            line = " & ".join(cells) + r" \\"
            if i in self.highlight_rows:
                line = r"\rowcolor{gray!12} " + line
            L.append(line)
            if i in self.midrules:
                L.append(r"\midrule")
        L.append(r"\bottomrule")
        L.append(r"\end{tabular}")
        if self.notes:
            L.append(rf"\par\smallskip{{\footnotesize {self.notes}}}")
        if float_env:
            L.append(rf"\end{{{env}}}")
        pre = "% requires \\usepackage{booktabs}" + (" and \\usepackage[table]{xcolor}" if self.highlight_rows else "")
        return pre + "\n" + "\n".join(L) + "\n"

    # -- Markdown --------------------------------------------------------------
    def to_markdown(self):
        ranks = self._ranks()
        out = ["| " + " | ".join(h + (self._arrow(j, False) if j else "") for j, h in enumerate(self.header)) + " |",
               "|" + "|".join([":--"] + ["--:"] * (len(self.header) - 1)) + "|"]
        for i, r in enumerate(self.rows):
            cells = []
            for j, v in enumerate(r):
                s = self._fmt(v, j)
                if self.pm is not None and j and self.pm[i][j] is not None:
                    s += f" ± {self.pm[i][j]:.{self.decimals[j]}f}"
                s = f"**{s}**" if ranks.get((i, j)) == 1 else (f"<u>{s}</u>" if ranks.get((i, j)) == 2 else s)
                cells.append(s)
            out.append("| " + " | ".join(cells) + " |")
        return "\n".join(out) + "\n"

    # -- PowerPoint ------------------------------------------------------------
    def to_pptx(self, path=None, prs=None, font="Arial", size=9, width_in=None, row_h_in=None):
        """Native, editable PowerPoint table with booktabs-style rules."""
        from pptx import Presentation
        from pptx.util import Emu, Inches, Pt
        ranks = self._ranks()
        n_rows = len(self.rows) + 1 + (1 if self.groups else 0)
        n_cols = len(self.header)
        row_h = row_h_in or size * 1.9 / 72
        width = width_in or max(3.0, 0.9 * n_cols + 0.6)
        own = prs is None
        if own:
            prs = Presentation()
            prs.slide_width = Emu(max(914400, int((width + 0.2) * 914400)))
            prs.slide_height = Emu(max(914400, int((n_rows * row_h + 0.2) * 914400)))  # PowerPoint minimum: 1 in
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        gf = slide.shapes.add_table(n_rows, n_cols, Inches(0.1), Inches(0.1), Inches(width), Inches(n_rows * row_h))
        gf.name = self.label or "Table"
        tbl = gf.table
        tblPr = tbl._tbl.tblPr
        for attr in ("firstRow", "bandRow"):
            tblPr.set(attr, "0")
        style = tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")
        if style is not None:
            style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # "No Style, Table Grid" -> we draw rules ourselves
        first_w = 0.32 if n_cols > 2 else 0.5
        tbl.columns[0].width = Emu(int(width * first_w * 914400))
        for j in range(1, n_cols):
            tbl.columns[j].width = Emu(int(width * (1 - first_w) / (n_cols - 1) * 914400))
        for r in tbl.rows:
            r.height = Emu(int(row_h * 914400))
        r0 = 0
        if self.groups:
            c = 0
            for title, span in self.groups:
                cell = tbl.cell(0, c)
                if span > 1:
                    cell.merge(tbl.cell(0, c + span - 1))
                self._set(cell, title, font, size, bold=False, align="ctr")
                c += span
            r0 = 1
        for j, h in enumerate(self.header):
            self._set(tbl.cell(r0, j), h + (self._arrow(j, False) if j else ""), font, size, bold=True,
                      align="l" if j == 0 else "r")
        for i, row in enumerate(self.rows):
            for j, v in enumerate(row):
                s = self._fmt(v, j)
                if self.pm is not None and j and self.pm[i][j] is not None:
                    s += f" ± {self.pm[i][j]:.{self.decimals[j]}f}"
                rk = ranks.get((i, j))
                self._set(tbl.cell(r0 + 1 + i, j), s, font, size, bold=rk == 1, underline=rk == 2,
                          align="l" if j == 0 else "r", shade=i in self.highlight_rows)
        # booktabs rules: heavy top and bottom, light mid
        for j in range(n_cols):
            for i in range(n_rows):
                self._borders(tbl.cell(i, j), top=(1.0 if i == 0 else (0.5 if (i == r0 + 1) or
                                                                       (i - r0 - 2) in self.midrules and i > r0 + 1 else 0)),
                              bottom=1.0 if i == n_rows - 1 else 0)
        if own and path:
            prs.save(path)
        return prs

    @staticmethod
    def _set(cell, text, font, size, bold=False, underline=False, align="l", shade=False):
        from pptx.dml.color import RGBColor
        from pptx.util import Pt
        cell.margin_left = cell.margin_right = Pt(3)
        cell.margin_top = cell.margin_bottom = Pt(1)
        tf = cell.text_frame
        tf.text = str(text)
        p = tf.paragraphs[0]
        p.alignment = {"l": 1, "ctr": 2, "r": 3}[align]
        for run in p.runs:
            run.font.size = Pt(size)
            run.font.name = font
            run.font.bold = bold
            run.font.underline = underline
            run.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
        cell.vertical_anchor = 3  # middle
        if shade:
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0xEE, 0xEE, 0xEE)
        else:
            cell.fill.background()

    @staticmethod
    def _borders(cell, top=0, bottom=0):
        from lxml import etree
        A = "http://schemas.openxmlformats.org/drawingml/2006/main"
        tcPr = cell._tc.get_or_add_tcPr()
        for tag in ("lnL", "lnR", "lnT", "lnB"):
            for old in tcPr.findall(f"{{{A}}}{tag}"):
                tcPr.remove(old)
        spec = {"lnL": 0, "lnR": 0, "lnT": top, "lnB": bottom}
        els = []
        for tag in ("lnL", "lnR", "lnT", "lnB"):
            w = spec[tag]
            if w:
                el = etree.fromstring(f'<a:{tag} xmlns:a="{A}" w="{int(w * 12700)}" cap="flat" cmpd="sng" algn="ctr">'
                                      f'<a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:prstDash val="solid"/>'
                                      f'</a:{tag}>')
            else:
                el = etree.fromstring(f'<a:{tag} xmlns:a="{A}" w="0"><a:noFill/></a:{tag}>')
            els.append(el)
        for k, el in enumerate(els):
            tcPr.insert(k, el)


def from_csv(path, **kw):
    import csv
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]

    def num(s):
        try:
            return int(s) if s.strip().lstrip("-").isdigit() else float(s)
        except ValueError:
            return s
    return Table(header, [[r[0]] + [num(c) for c in r[1:]] for r in body], **kw)
