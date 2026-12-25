#!/usr/bin/env python3
"""Cut the figures from the scan: artwork/figure-ID.jpg, as baseline RGB JPEG (Kindle readers want baseline). The
book's figures are the drawings of the thought-transference experiments: Chapter II (Vol. I, pp. 39–48) and the
Additional Chapter (Vol. II, pp. 644–653). The edition numbers them for its own use only. A drawing has its paper whitened and its lines
darkened.

    python3 scripts/figures.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crops  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LONGEST = 1800          # pixels on the longer side, at most

# figure -> (kind, [(PDF page, box in the scan's pixels), ...], quarter turns clockwise, boxes to whiten), each box
# checked on the page; a box is trimmed to its ink
FIGURES = {
    # the thought-transference drawings of Chapter II (Vol. I, pp. 39–48): each original and its reproduction
    "1": ("line", [(127, (202, 307, 1740, 1366))], 0, []),
    "2": ("line", [(127, (152, 1795, 1710, 2993))], 0, []),
    "3": ("line", [(128, (264, 289, 1850, 1403))], 0, []),
    "4": ("line", [(128, (274, 1965, 1868, 2976))], 0, []),
    "5": ("line", [(129, (139, 318, 1609, 1234))], 0, []),
    "6": ("line", [(129, (279, 1663, 1544, 2287))], 0, []),
    "7": ("line", [(129, (416, 2449, 1453, 2869))], 0, []),
    "8": ("line", [(130, (607, 381, 1557, 1311))], 0, []),
    "9": ("line", [(130, (711, 1933, 1574, 2939))], 0, []),
    "10": ("line", [(131, (191, 325, 1633, 1406))], 0, []),
    "11": ("line", [(131, (423, 1835, 1428, 2351))], 0, []),
    "12": ("line", [(131, (204, 2536, 1665, 2894))], 0, []),
    "13": ("line", [(132, (293, 308, 1830, 1353))], 0, []),
    "14": ("line", [(132, (265, 1781, 1925, 2984))], 0, []),
    "15": ("line", [(133, (416, 317, 1419, 1506))], 0, []),
    "16": ("line", [(133, (551, 1879, 1344, 2917))], 0, []),
    "17": ("line", [(134, (236, 290, 1820, 1460))], 0, []),
    "18": ("line", [(134, (166, 1742, 1821, 3002))], 0, []),
    "19": ("line", [(135, (514, 514, 1271, 1545))], 0, []),
    "20": ("line", [(135, (532, 1983, 1507, 2859))], 0, []),
    "21": ("line", [(136, (462, 400, 1796, 1542))], 0, []),
    "22": ("line", [(136, (563, 1866, 1703, 2932))], 0, []),
    # Herr Dessoir's drawings, and those of the Sphinx (Vol. II, pp. 644–653)
    "23": ("line", [(1676, (472, 364, 1917, 1173))], 0, []),
    "24": ("line", [(1676, (206, 1374, 1853, 2170))], 0, []),
    "25": ("line", [(1676, (350, 2380, 1733, 3053))], 0, []),
    "26": ("line", [(1677, (198, 336, 1665, 1520))], 0, []),
    "27": ("line", [(1677, (139, 2092, 1841, 3032))], 0, []),
    "28": ("line", [(1678, (231, 369, 1847, 1646))], 0, []),
    "29": ("line", [(1678, (350, 2079, 1739, 3043))], 0, []),
    "30": ("line", [(1679, (161, 320, 1817, 1394))], 0, []),
    "31": ("line", [(1679, (170, 1583, 1820, 2239))], 0, []),
    "32": ("line", [(1679, (172, 2443, 1821, 3030))], 0, []),
    "33": ("line", [(1680, (209, 355, 1846, 3007))], 0, []),
    "34": ("line", [(1681, (276, 324, 1670, 1877))], 0, []),
    "35": ("line", [(1681, (199, 2400, 1822, 3015))], 0, []),
    "36": ("line", [(1682, (216, 354, 1860, 872))], 0, []),
    "37": ("line", [(1682, (291, 1297, 1809, 1970))], 0, []),
    "38": ("line", [(1682, (232, 2394, 1873, 3052))], 0, []),
    "39": ("line", [(1683, (236, 342, 1746, 851))], 0, []),
    "40": ("line", [(1683, (232, 1037, 1763, 1532))], 0, []),
    "41": ("line", [(1683, (168, 1719, 1826, 2104))], 0, []),
    "42": ("line", [(1684, (327, 347, 1712, 1407))], 0, []),
    "43": ("line", [(1684, (210, 1539, 1837, 2213))], 0, []),
    "44": ("line", [(1684, (331, 2360, 1853, 3029))], 0, []),
    "45": ("line", [(1685, (225, 283, 1735, 815))], 0, []),
    "46": ("line", [(1685, (225, 900, 1774, 1550))], 0, []),
}


def trim(im, kind):
    """The box cut to its ink, with a margin."""
    ink = im.point(lambda v: 255 if v < (150 if kind in ("line", "table") else 200) else 0)
    bb = ink.getbbox()
    if not bb:
        return im
    m = 12
    return im.crop((max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m)))


def flat(im, paper):
    """The image divided by its paper, so that a shadow reads as white."""
    a, b = im.tobytes(), paper.tobytes()
    return Image.frombytes("L", im.size, bytes(min(255, x * 255 // max(y, 1)) for x, y in zip(a, b)))


def cut(kind, pdf, box, erase):
    page = crops.page_image(pdf).convert("L")
    for q, (x0, y0, x1, y1) in erase:
        if q == pdf:
            page.paste(255, (x0, y0, x1, y1))
    pad = 30        # the boxes are read at the ink's edge: room for the trim's margin
    box = (max(0, box[0] - pad), max(0, box[1] - pad), min(page.width, box[2] + pad), min(page.height, box[3] + pad))
    return trim(page.crop(box), kind)


def main():
    out_dir = ROOT / "artwork"
    out_dir.mkdir(exist_ok=True)
    for fid, (kind, boxes, turns, erase) in FIGURES.items():
        parts = [cut(kind, pdf, box, erase) for pdf, box in boxes]
        if len(parts) == 1:
            im = parts[0]
        else:       # side by side, their feet on one line, as printed
            gap = 80
            w = sum(p.width for p in parts) + gap * (len(parts) - 1)
            h = max(p.height for p in parts)
            im = Image.new("L", (w, h), 255)
            x = 0
            for p in parts:
                im.paste(p, (x, h - p.height))
                x += p.width + gap
        if turns:
            im = im.rotate(-90 * turns, expand=True)
        if kind == "table":      # the gutter's shadow lifted: each pixel against the paper around it
            paper = im.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(25))
            im = flat(im, paper)
            im = im.point(lambda v: 255 if v > 185 else int(v * 0.6))
        elif kind == "line":
            im = ImageOps.autocontrast(im, cutoff=(2, 8))
            im = im.point(lambda v: 255 if v > 160 else int(v * 0.7))     # the paper and its stains white
        else:       # the halftone's screen softened, so that it neither beats when shrunk nor swells the file
            im = ImageOps.autocontrast(im.filter(ImageFilter.GaussianBlur(1.2)), cutoff=(0.5, 0.5))
        if max(im.size) > LONGEST:
            f = LONGEST / max(im.size)
            im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
        out = out_dir / f"figure-{fid}.jpg"
        im.convert("RGB").save(out, "JPEG", quality=88, progressive=False, optimize=True, subsampling=0)
        print(out.relative_to(ROOT), im.size, f"{out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
