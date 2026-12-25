#!/usr/bin/env python3
"""Measure how much each word on the scan leans, to find the italics the readings lose.

    python3 scripts/read_slant.py            # every page of the text
    python3 scripts/read_slant.py 120 140    # some pages

The word boxes are the Archive's hOCR of the scan. Each word is un-sheared by italic angles: italic letters lean about
12°, so un-shearing makes their strokes stand straighter and the column profile of the ink sharper. The score is the
best sharpness un-sheared over the sharpness as printed: about 0.9 for upright type, over 1.1 for italic. (The method
of the Mysticism edition's read_slant.py, with the hOCR's boxes in place of a second Vision pass.)

Writes proofreading/readings/slant/NNNN.tsv: one row per word, "score x0 y0 x1 y1 word". find_italics.py uses them.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crops  # noqa: E402
import index_draft  # noqa: E402
import reconcile  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "proofreading" / "readings" / "slant"
SHEARS = (0.15, 0.2, 0.25, 0.3)
PAGES = [p for p in reconcile.PAGES if p not in reconcile.CONTENTS | reconcile.INDEX]


def column_sharpness(img):
    cols = list(img.resize((img.width, 1), Image.BOX).getdata())
    s = sum(cols)
    return sum(v * v for v in cols) / (s * s) * len(cols) if s else 0


def slant_score(page, box):
    x0, y0, x1, y1 = box
    word = page.crop((x0 - 4, y0, x1 + 4, y1)).point(lambda v: 255 if v < 128 else 0)
    w, h = word.size
    if h < 10 or w < 10:
        return None
    base = Image.new("L", (w + 2 * h, h), 0)
    base.paste(word, (h, 0))
    upright = column_sharpness(base)
    if not upright:
        return None
    leaning = max(column_sharpness(base.transform(base.size, Image.AFFINE, (1, -a, a * h / 2, 0, 1, 0),
                                                  resample=Image.NEAREST)) for a in SHEARS)
    return leaning / upright


def vision_words(pdf, page):
    """Word boxes from Apple Vision's line boxes, for a page the hOCR has no words on: each line is cut at its gaps
    in the ink, and kept when it has as many pieces as words."""
    f = ROOT / "proofreading" / "readings" / "vision-boxes" / f"{pdf:04d}.tsv"
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        box, _, text = line.partition("\t")
        fx0, fy0, fx1, fy1 = map(float, box.split())
        x0, y0, x1, y1 = (round(fx0 * page.width), round(fy0 * page.height), round(fx1 * page.width),
                          round(fy1 * page.height))
        words = text.split()
        ink = page.crop((x0, y0, x1, y1)).point(lambda v: 1 if v < 128 else 0)
        cols = [sum(ink.crop((i, 0, i + 1, ink.height)).getdata()) for i in range(ink.width)]
        gap = max(8, (y1 - y0) // 4)
        pieces, start, blank = [], None, 0
        for i, c in enumerate(cols + [0] * gap):
            if c:
                if start is None:
                    start = i
                blank, end = 0, i
            elif start is not None:
                blank += 1
                if blank >= gap:
                    pieces.append((start, end + 1))
                    start = None
        if len(pieces) == len(words):
            out += [((x0 + a, y0, x0 + b, y1), w) for (a, b), w in zip(pieces, words)]
    return out


def one(pdf):
    page = crops.page_image(pdf)
    rows = []
    for (x0, y0, x1, y1), w in index_draft.hocr_words(pdf) or vision_words(pdf, page):
        sc = slant_score(page, (x0, y0, x1, y1))
        rows.append(f"{sc:.3f}" if sc else "-")
        rows[-1] += f"\t{x0}\t{y0}\t{x1}\t{y1}\t{w}"
    (OUT / f"{pdf:04d}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return pdf, len(rows)


def main():
    args = [int(a) for a in sys.argv[1:]]
    pages = [p for p in PAGES if args[0] <= p <= args[-1]] if args else PAGES
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor() as ex:
        for pdf, n in ex.map(one, pages):
            print(f"PDF {pdf}: {n} words", flush=True)


if __name__ == "__main__":
    main()
