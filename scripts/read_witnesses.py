#!/usr/bin/env python3
"""Apple Vision's reading of the two other scanned copies, as two more votes for scripts/reconcile.py.

    python3 scripts/read_witnesses.py phantasmsoflivin001gurn    # every leaf without a reading yet
    python3 scripts/read_witnesses.py dli99141 30-40          # these leaves, if not read yet (--redo: again)

Writes proofreading/readings/vision-NAME/LLLL.tsv: each line Vision reads on leaf LLLL of that copy (each copy is of one volume), with its box
(x0 y0 x1 y1, fractions of the page). reconcile.py maps leaves to printed pages with the copy's page-numbers file.

Needs the copy's page images in original/witnesses/NAME_jp2.zip (not committed: download it from
https://archive.org/details/NAME) and macOS with Xcode's command-line tools; the helper
scripts/tools/vision_ocr.swift is compiled on first use. A JPEG 2000 variant macOS can't decode goes through
OpenJPEG first (`brew install openjpeg`).
"""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIT = ROOT / "original" / "witnesses"
OUT = ROOT / "proofreading" / "readings"
HELPER_SRC = ROOT / "scripts" / "tools" / "vision_ocr.swift"


def leaves(args, last):
    if not args:
        return list(range(0, last + 1))
    out = []
    for a in args:
        lo, _, hi = a.partition("-")
        out += range(int(lo), int(hi or lo) + 1)
    return out


def main():
    name, args = sys.argv[1], [a for a in sys.argv[2:] if a != "--redo"]
    redo = "--redo" in sys.argv
    images = zipfile.ZipFile(WIT / f"{name}_jp2.zip")
    jp2 = sorted(n for n in images.namelist() if n.endswith(".jp2"))    # leaf 0 first
    out = OUT / f"vision-{name}"
    out.mkdir(parents=True, exist_ok=True)
    todo = leaves(args, len(jp2) - 1)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "vision_ocr"
        subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(exe)], check=True)
        for n, leaf in enumerate(todo, 1):
            f = out / f"{leaf:04d}.tsv"
            if f.exists() and not redo:
                continue
            img = Path(tmp) / f"{leaf}.jp2"
            img.write_bytes(images.read(jp2[leaf]))
            png = Path(tmp) / f"{leaf}.png"         # sips decodes JPEG 2000 several times faster than Vision does
            if subprocess.run(["sips", "-s", "format", "png", str(img), "--out", str(png)], capture_output=True).returncode == 0:
                img = png
            got = subprocess.run([str(exe), str(img)], capture_output=True, text=True, check=True).stdout
            if "FAILED" in got.splitlines()[0]:
                png = Path(tmp) / f"{leaf}-opj.png"
                subprocess.run(["opj_decompress", "-i", str(img), "-o", str(png)], capture_output=True, check=True)
                got = subprocess.run([str(exe), str(png)], capture_output=True, text=True, check=True).stdout
                if "FAILED" in got.splitlines()[0]:
                    print(f"Vision could not read leaf {leaf}", flush=True)
                    continue
            for x in Path(tmp).glob(f"{leaf}*"):
                x.unlink()
            f.write_text("\n".join(got.splitlines()[1:]) + "\n", encoding="utf-8")
            if n % 50 == 0 or n == len(todo):
                print(f"{name}: {n}/{len(todo)} leaves", flush=True)


if __name__ == "__main__":
    main()
