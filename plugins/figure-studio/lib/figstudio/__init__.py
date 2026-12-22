"""figstudio: publication figures that print at the right size, read well in any field, pass
colour-vision checks, and open in PowerPoint as editable shapes.

    import figstudio as fs
    fig, ax = fs.figure("icml", span="single")      # venue width, default look
    fs.recipes.lines(ax, x, {"Ours": y1, "Baseline": y2})
    fs.save(fig, "figures/fig2")      # pdf, png, svg, pptx + manifest + QA report
    # after editing figures/fig2.pptx by hand:  figstudio sync figures/fig2.pptx
"""
from . import colors, palettes, qa, recipes, styles
from .core import direct_labels, figure, legend_row, panel_labels, save, slides
from .diagram import Diagram
from .styles import PRESETS, VENUES, apply, use, width
from .sync import status, sync
from .table import Table

__version__ = "0.3.0"
__all__ = ["figure", "save", "slides", "panel_labels", "direct_labels", "legend_row", "recipes", "Diagram", "Table", "use",
           "apply", "width", "palettes", "colors", "qa", "sync", "status", "PRESETS", "VENUES"]
