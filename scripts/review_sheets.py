#!/usr/bin/env python3
"""Make sheets of scan crops for the passages the vote leaves open (proofreading/open.md), to settle them by eye.

    python3 scripts/review_sheets.py OUTDIR [--per 10] [--text | --notes]

Each open passage gets a number, the crop of its printed line (and the next, if the passage runs over a line end)
and the leading readings under it. Writes OUTDIR/sheet-NN.png and OUTDIR/passages.json (number -> page, base
reading, readings), so a decision can be written to scripts/settled.py. Pages transcribed by eye (MANUAL) and the
index are left out.
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crops  # noqa: E402
import reconcile  # noqa: E402

MANUAL = reconcile.CONTENTS                     # set by hand from the scan, in contents.py
FONT = ImageFont.load_default(size=24)


def rows():
    for line in (reconcile.ROOT / "proofreading" / "open.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (\d+)(n?):(\d+) \| -?\d+ \| `(.*?)` \| `(.*?)` \| (.*) \|$", line)
        if not m:
            continue
        pdf, part, ln = int(m.group(1)), "margin" if m.group(2) else "body", int(m.group(3))
        if pdf in MANUAL or pdf in reconcile.INDEX:   # the index is read column by column, as in index_draft.py
            continue
        if "--text" in sys.argv and m.group(2) or "--notes" in sys.argv and not m.group(2):
            continue                                   # only the text's passages, or only the notes
        votes = re.findall(r"`(.*?)` (\d+)", m.group(6))
        yield (pdf, part), ln, m.group(4).replace("\\|", "|"), m.group(5), \
            [(k.replace("\\|", "|"), int(n)) for k, n in votes]


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    per = int(sys.argv[sys.argv.index("--per") + 1]) if "--per" in sys.argv else 10
    items, passages = [], {}
    for n, ((pdf, part), ln, bk, vis, votes) in enumerate(rows(), 1):
        lines = reconcile.page(pdf, part=part)
        ln = max(0, min(ln, len(lines) - 1))
        span = [ln] + ([ln + 1] if "⏎" in bk.strip(" ⏎") and ln + 1 < len(lines) else [])
        ims = []
        for i in span:
            try:
                ims.append(crops.crop(pdf, i, part)[0])
            except SystemExit:
                pass
        passages[n] = {"pdf": pdf, "part": part, "base": bk, "vision": vis, "votes": votes}
        items.append((n, (pdf, part), ims, votes))
    for s in range(0, len(items), per):
        chunk = items[s:s + per]
        w = max([im.width for _, _, ims, _ in chunk for im in ims] + [1200])
        h = sum(sum(im.height for im in ims) + 30 * (1 + len(v)) + 20 for _, _, ims, v in chunk)
        sheet = Image.new("L", (w, h), 255)
        d, y = ImageDraw.Draw(sheet), 0
        for n, (pdf, part), ims, votes in chunk:
            where = "marginal note, " if part == "margin" else ""
            d.text((4, y), f"#{n}  ({where}page {pdf}, p. {reconcile.printed_page(pdf)})", fill=0, font=FONT)
            y += 30
            for im in ims:
                sheet.paste(im, (0, y))
                y += im.height
            for k, c in votes:
                d.text((20, y), f"{c}:  {k[:110]}", fill=0, font=FONT)
                y += 30
            y += 20
            d.line((0, y - 10, w, y - 10), fill=0, width=3)
        sheet.save(out / f"sheet-{s // per + 1:02d}.png")
    (out / "passages.json").write_text(json.dumps(passages, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(items), "passages,", (len(items) + per - 1) // per, "sheets in", out)


if __name__ == "__main__":
    main()
