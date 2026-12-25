#!/usr/bin/env python3
"""Split Vision's lines that run a marginal note into the text beside it.

    python3 scripts/split_rows.py vision-boxes                  # the scan's reading, every page that needs it
    python3 scripts/split_rows.py vision-spacetimedeitygi01alexuoft

Apple Vision now and then reads a line of the text and the marginal note level with it as one line ("differs
Philosophy"), with one box over both. Such a line lies partly outside the column, so reconcile.py would keep the
note's words in the text. Here every page of a reading that has such a line is read again with word boxes
(scripts/tools/vision_words.swift), and each such line is replaced by two: the words inside the column and the words
in the margin, each with its own box. Lines that need no splitting are left as they were; a page once split has no
such line left, so running this again changes nothing.

Reads the page images: the scan's (original/…page images.zip) or the copy's (original/witnesses/NAME_jp2.zip).
"""
import io
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconcile  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
READINGS = ROOT / "proofreading" / "readings"
HELPER_SRC = ROOT / "scripts" / "tools" / "vision_words.swift"
REACH = 0.02          # a line reaching this far (share of the page's width) beyond the column's edge straddles it


def straddlers(rows):
    """The lines of a page (rows: [(box, text)]) that lie partly in the column and partly beyond it."""
    col = reconcile.column([(b[0], b[2]) for b, _ in rows], 1.0)
    if col is None:
        return col, []
    return col, [i for i, (b, _) in enumerate(rows) if reconcile.in_column(b[0], b[2], col, 1.0)
                 and (b[0] < col[0] - REACH or b[2] > col[1] + REACH)]


def write(path, rows):
    path.write_text("\n".join(f"{b[0]:.4f} {b[1]:.4f} {b[2]:.4f} {b[3]:.4f}\t{t}" for b, t in rows) + "\n",
                    encoding="utf-8")


def image_source(reading):
    """(zip, sorted .jp2 names, file name -> index in that list) for the reading's page images."""
    if reading == "vision-boxes":
        def where(stem):
            pdf = int(stem)
            base = reconcile.volume(pdf)
            return base, pdf - base
        zips = {}
        for base, name in ((0, "Vol. I"), (1000, "Vol. II")):
            z = zipfile.ZipFile(reconcile.ORIG / f"Space, Time, and Deity, {name} (1920) - page images.zip")
            zips[base] = (z, sorted(n for n in z.namelist() if n.endswith(".jp2")))
        return zips, where
    name = reading.removeprefix("vision-")
    z = zipfile.ZipFile(reconcile.WIT / f"{name}_jp2.zip")
    return {0: (z, sorted(n for n in z.namelist() if n.endswith(".jp2")))}, lambda stem: (0, int(stem))


def main():
    reading = sys.argv[1]
    folder = READINGS / reading
    zips, where = image_source(reading)
    todo = []
    for f in sorted(folder.glob("*.tsv")):
        rows = reconcile.vision_rows_of(f)
        if f.stem.isdigit() and int(f.stem) in reconcile.NO_MARGIN and reading == "vision-boxes":
            continue
        col, idx = straddlers(rows)
        if idx:
            todo.append((f, rows, col, idx))
    print(f"{reading}: {len(todo)} pages to split", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "vision_words"
        subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(exe)], check=True)
        for n, (f, rows, col, idx) in enumerate(todo, 1):
            base, leaf = where(f.stem)
            z, names = zips[base]
            jp2, png = Path(tmp) / "page.jp2", Path(tmp) / "page.png"
            jp2.write_bytes(z.read(names[leaf]))
            if subprocess.run(["sips", "-s", "format", "png", str(jp2), "--out", str(png)],
                              capture_output=True).returncode != 0:
                subprocess.run(["opj_decompress", "-i", str(jp2), "-o", str(png)], capture_output=True, check=True)
            out = subprocess.run([str(exe), str(png)], capture_output=True, text=True, check=True).stdout.splitlines()
            head = out[0].split()
            W, H = float(head[-2]), float(head[-1])
            words = []
            for l in out[1:]:
                nums, w = l.split("\t", 5)[:5], l.split("\t", 5)[5]
                _, x0, y0, x1, y1 = (float(x) for x in nums)
                words.append(((x0 / W, y0 / H, x1 / W, y1 / H), w))
            new = []
            for i, (b, t) in enumerate(rows):
                if i not in idx:
                    new.append((b, t))
                    continue
                mid = (b[1] + b[3]) / 2
                mine = sorted((wb, w) for wb, w in words if wb[1] < mid < wb[3] and wb[2] > b[0] - 0.01
                              and wb[0] < b[2] + 0.01)
                body = [(wb, w) for wb, w in mine if reconcile.in_column(wb[0], wb[2], col, 1.0)]
                note = [(wb, w) for wb, w in mine if not reconcile.in_column(wb[0], wb[2], col, 1.0)]
                if not body or not note:          # the words don't bear the line out: keep it as it was
                    new.append((b, t))
                    continue
                for part in (body, note):
                    pb = (min(wb[0] for wb, _ in part), min(wb[1] for wb, _ in part),
                          max(wb[2] for wb, _ in part), max(wb[3] for wb, _ in part))
                    new.append((pb, " ".join(w for _, w in part)))
            write(f, new)
            if n % 25 == 0 or n == len(todo):
                print(f"{reading}: {n}/{len(todo)} pages", flush=True)


if __name__ == "__main__":
    main()
