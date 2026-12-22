"""Compare the PNG that matplotlib drew with what LibreOffice shows for the PPTX copy.

    figstudio run examples/gallery.py out/gallery
    figstudio run tests/compare_libreoffice.py out/gallery [out/compare]

A real office program is the only honest judge of the PowerPoint export: this comparison
once caught error bands that were missing from the slide while every unit test passed.
Needs LibreOffice (`soffice` on the PATH, or its path in $SOFFICE) and poppler's `pdftoppm`.
Exit code 1 if a figure differs by more than LIMIT; side-by-side images go to the output folder.
"""
import glob
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from figstudio.core import _sync

LIMIT = 12      # largest change of a block's mean colour (0-255); matching renders reach about 10
BLOCKS = 40     # blocks along the longer side
WIDTH = 1000


def load(path, size=None):
    im = Image.open(path).convert("RGBA")
    im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
    return im.resize(size or (WIDTH, max(1, round(im.height * WIDTH / im.width))), Image.BOX)


def worst_block(a, b, shift=4):
    """Largest change of the average colour in any block.

    Averages ignore anti-aliasing and font weight, and each block may slide by a few pixels
    (about half a point) to allow for slightly different text metrics. A missing shape,
    even a pale error band, changes the average.
    """
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    n = max(a.shape[:2]) // BLOCKS
    h, w = max(1, a.shape[0] // n), max(1, a.shape[1] // n)
    best = np.full((h, w), np.inf)
    for dy in range(-shift, shift + 1, 2):
        for dx in range(-shift, shift + 1, 2):
            d = (a - np.roll(b, (dy, dx), (0, 1)))[:h * n, :w * n]
            d = np.abs(d.reshape(h, n, w, n, 3).mean(axis=(1, 3))).max(axis=2)
            best = np.minimum(best, d)
    return float(best.max())


def main(gallery, out):
    exe = os.environ.get("SOFFICE") or _sync._soffice()
    if not exe:
        sys.exit("LibreOffice not found")
    files = sorted(f for f in glob.glob(os.path.join(gallery, "*.pptx"))
                   if os.path.exists(f[:-5] + ".png"))
    if not files:
        sys.exit(f"no figures with both .pptx and .png in {gallery}")
    os.makedirs(out, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="figstudio-lo-")
    subprocess.run([exe, f"-env:UserInstallation=file://{profile}", "--headless", "--convert-to", "pdf",
                    "--outdir", out, *files], check=True, capture_output=True, timeout=600)

    def check(f):
        name = os.path.basename(f)[:-5]
        subprocess.run(["pdftoppm", "-png", "-r", "300", "-singlefile", f"{out}/{name}.pdf", f"{out}/{name}"],
                       check=True)
        a = load(f[:-5] + ".png")
        b = load(f"{out}/{name}.png", a.size)
        worst = worst_block(a, b)
        side = Image.new("RGB", (a.width, a.height * 2 + 10), "red")
        side.paste(a, (0, 0))
        side.paste(b, (0, a.height + 10))
        side.save(f"{out}/{name}_compare.png")
        return name, worst

    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        scores = list(pool.map(check, files))
    for name, worst in scores:
        print(f"{'ok  ' if worst <= LIMIT else 'FAIL'} {name:22s} worst block {worst:5.1f}/255")
    bad = [name for name, worst in scores if worst > LIMIT]
    print(f"{len(files) - len(bad)}/{len(files)} figures match")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "out/compare"))
