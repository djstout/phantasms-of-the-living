#!/usr/bin/env python3
"""Crop printed lines from the scan's page images, to settle a reading by eye.

    python3 scripts/crops.py OUT.png PDF:LINE [PDF:LINE ...]     # LINE: index of the line in reconcile.page(PDF)
    python3 scripts/crops.py OUT.png PDF:/regex/                  # every line on the page matching the regex
    python3 scripts/crops.py OUT.png 24n:2                        # a line of the page's marginal notes

PDF is the page's number in its volume, plus 1000 in Volume II.

Stacks the crops into one labelled image. Needs original/…page images.zip (see .gitignore).
"""
import difflib
import io
import re
import sys
import zipfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconcile  # noqa: E402

ZIP = {0: reconcile.ORIG / "Phantasms of the Living, Vol. I (1886) - page images.zip",
       1000: reconcile.ORIG / "Phantasms of the Living, Vol. II (1886) - page images.zip"}


@lru_cache(None)
def images(base):
    z = zipfile.ZipFile(ZIP[base])
    return z, sorted(n for n in z.namelist() if n.endswith(".jp2"))


def page_image(pdf):
    base = reconcile.volume(pdf)
    z, names = images(base)
    return Image.open(io.BytesIO(z.read(names[pdf - base - reconcile.LEAF_SHIFT[base]]))).convert("L")


def crop(pdf, line, part="body"):
    """The printed line: by the hOCR line it came from, or by Vision's box for it when that matches its text better."""
    lines = reconcile.page(pdf, part=part)
    toks, box = lines[line]
    text = reconcile.join(toks)
    im = page_image(pdf)
    W, H = im.size
    sim = lambda a: difflib.SequenceMatcher(None, text, a).ratio()
    best = (sim(box[0]), box[1]) if box else (0, None)
    for row in (reconcile.VISION / f"{pdf:04d}.tsv").read_text(encoding="utf-8").splitlines():
        b, t = row.split("\t", 1)
        r = sim(t)
        if r > best[0] + 0.1:
            x0, y0, x1, y1 = map(float, b.split())
            best = (r, (int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
    if best[1] is None:
        raise SystemExit(f"PDF {pdf}: no box for line {line}")
    x0, y0, x1, y1 = best[1]
    pad = max(6, (y1 - y0) // 4)
    return im.crop((max(0, x0 - 30), max(0, y0 - pad), min(W, x1 + 30), min(H, y1 + pad))), text


def main():
    out, specs = sys.argv[1], sys.argv[2:]
    crops = []
    for s in specs:
        pdf, what = s.split(":", 1)
        part = "margin" if pdf.endswith("n") else "body"
        pdf = int(pdf.rstrip("n"))
        if what.startswith("/"):
            rx = re.compile(what.strip("/"))
            idx = [i for i, (t, _) in enumerate(reconcile.page(pdf, part=part)) if rx.search(reconcile.join(t))]
        else:
            idx = [int(what)]
        for i in idx:
            im, text = crop(pdf, i, part)
            crops.append((f"{pdf}:{i}  {text}", im))
    w = max(im.width for _, im in crops)
    h = sum(im.height + 34 for _, im in crops)
    sheet = Image.new("L", (w, h), 255)
    d, y = ImageDraw.Draw(sheet), 0
    for label, im in crops:
        d.text((4, y + 2), label[:120], fill=0, font=ImageFont.load_default(size=26))
        sheet.paste(im, (0, y + 30))
        y += im.height + 34
    sheet.save(out)
    print(out, len(crops), "lines")


if __name__ == "__main__":
    main()
