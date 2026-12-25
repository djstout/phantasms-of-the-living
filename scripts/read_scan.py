#!/usr/bin/env python3
"""Make two independent readings of the scan, to check the main OCR against.

    python3 scripts/read_scan.py              # every page that has no reading yet
    python3 scripts/read_scan.py 12 120-130   # these PDF pages (again)

The book is in two volumes, each its own scan. A page is numbered by its place in its volume's PDF, plus
1000 in Volume II: page 24 is Volume I's PDF page 24, page 1024 Volume II's. For each page it writes
    proofreading/readings/ia/NNNN.txt       the Internet Archive's OCR of the page, from its hOCR
    proofreading/readings/vision/NNNN.txt   Apple Vision's reading of the full-resolution page image
    proofreading/readings/vision-boxes/NNNN.tsv   the same, each line with its box on the page (x0 y0 x1 y1, fractions)

A word all three readings agree on is almost certainly what the page prints; where they differ, look at the scan.

The Vision reading needs the page images (original/…page images.zip, not committed: download the _jp2.zip of
https://archive.org/details/phantasmsoflivin01gurn and https://archive.org/details/phantasmsoflivin02gurniala) and macOS with Xcode's
command-line tools: the helper scripts/tools/vision_ocr.swift is compiled on first use. A few of the images are a
JPEG 2000 variant macOS can't decode; those go through OpenJPEG first (`brew install openjpeg`).
"""
import html
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORIG = ROOT / "original"
VOLUMES = {0: "Phantasms of the Living, Vol. I (1886)", 1000: "Phantasms of the Living, Vol. II (1886)"}
PDF_PAGES = {0: 666, 1000: 772}                # pages in each volume's PDF
FIRST_LEAF = {0: 1, 1000: 0}                  # the leaf that is PDF page 1
HOCR = {base: ORIG / f"{name} - Internet Archive hOCR.html" for base, name in VOLUMES.items()}
IMAGES = {base: ORIG / f"{name} - page images.zip" for base, name in VOLUMES.items()}
OUT = ROOT / "proofreading" / "readings"
HELPER_SRC = ROOT / "scripts" / "tools" / "vision_ocr.swift"


def hocr_pages(base):
    """The hOCR's text of one volume, one string per leaf, lines in reading order."""
    doc = HOCR[base].read_text(encoding="utf-8")
    pages = []
    for page in re.split(r'<div class="ocr_page"', doc)[1:]:
        lines = []
        for line in re.findall(r'<span class="ocr_line".*?</span>\s*</span>', page, re.S):
            words = re.findall(r'<span class="ocrx_word"[^>]*>(.*?)</span>', line, re.S)
            lines.append(" ".join(html.unescape(re.sub(r"<[^>]+>", "", w)).strip() for w in words))
        pages.append("\n".join(l for l in lines if l.strip()) + "\n")
    return pages


def parse_pages(args, lasts):
    """Every page of both volumes, or those named (1024 is Volume II's PDF page 24)."""
    if not args:
        return [base + p for base, last in lasts.items() for p in range(1, last + 1)]
    pages = []
    for a in args:
        lo, _, hi = a.partition("-")
        pages += range(int(lo), int(hi or lo) + 1)
    return pages


def main():
    # The PDFs leave out the scans' cards: Volume I's leaf 0 and its last five leaves, so its PDF page p is leaf p;
    # Volume II's last four leaves, so its PDF page p is leaf p - 1. The same leaf numbers serve the hOCR and the images.
    ia = {base: hocr_pages(base) for base in VOLUMES}
    pages = parse_pages(sys.argv[1:], PDF_PAGES)
    redo = bool(sys.argv[1:])
    for kind in ("ia", "vision", "vision-boxes"):
        (OUT / kind).mkdir(parents=True, exist_ok=True)
    jp2 = {}
    for base in VOLUMES:
        z = zipfile.ZipFile(IMAGES[base])
        jp2[base] = (z, sorted(n for n in z.namelist() if n.endswith(".jp2")))      # leaf 0 first
        assert len(jp2[base][1]) == len(ia[base]), (base, len(jp2[base][1]), len(ia[base]))
    with tempfile.TemporaryDirectory() as tmp:
        exe = None
        for n, p in enumerate(pages, 1):
            base, pdf = (1000, p - 1000) if p >= 1000 else (0, p)
            leaf = pdf - 1 + FIRST_LEAF[base]
            out_ia, out_vi = OUT / "ia" / f"{p:04d}.txt", OUT / "vision" / f"{p:04d}.txt"
            box = OUT / "vision-boxes" / f"{p:04d}.tsv"
            if redo or not out_ia.exists():
                out_ia.write_text(ia[base][leaf], encoding="utf-8")
            if redo or not out_vi.exists() or not box.exists():
                if exe is None:
                    exe = Path(tmp) / "vision_ocr"
                    subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(exe)], check=True)
                z, names = jp2[base]
                img = Path(tmp) / "page.jp2"
                img.write_bytes(z.read(names[leaf]))
                png = Path(tmp) / "page.png"       # sips decodes JPEG 2000 several times faster than Vision does
                if subprocess.run(["sips", "-s", "format", "png", str(img), "--out", str(png)],
                                  capture_output=True).returncode == 0:
                    img = png
                out = subprocess.run([str(exe), str(img)], capture_output=True, text=True, check=True).stdout
                if "FAILED" in out.splitlines()[0]:     # a JPEG 2000 variant macOS can't decode: convert it first
                    png = Path(tmp) / "page-opj.png"
                    subprocess.run(["opj_decompress", "-i", str(Path(tmp) / "page.jp2"), "-o", str(png)],
                                   capture_output=True, check=True)
                    out = subprocess.run([str(exe), str(png)], capture_output=True, text=True, check=True).stdout
                    if "FAILED" in out.splitlines()[0]:
                        sys.exit(f"Vision could not read page {p}")
                boxed = out.splitlines()[1:]                     # drop the "== file" line
                box.write_text("\n".join(boxed) + "\n", encoding="utf-8")
                out_vi.write_text("\n".join(l.split("\t", 1)[-1] for l in boxed) + "\n", encoding="utf-8")
            if n % 25 == 0 or n == len(pages):
                print(f"{n}/{len(pages)} pages", flush=True)


if __name__ == "__main__":
    main()
