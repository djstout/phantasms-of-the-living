#!/usr/bin/env python3
"""Set the index (Vol. II, pp. 725–733; PDF 1757–1765) from the scan, an entry to a line.

    python3 scripts/index_build.py      # writes proofreading/index-draft.md and proofreading/index-check.md

The draft only: proofreading/index.md, which build_epub.py sets, was read against the scan line by line from this
draft, every page number's type (roman or italic) included, and is the text of record.

The index is one column: an entry's words, leaders, and its pages at the right; a turnover indented; a sub-entry
after a long rule (———). "The page-numbers of the second volume are printed in italics": each page number's volume
is its type, measured by the slant of its letters (proofreading/readings/slant/NNNN.tsv, by read_slant.py, on the
Archive's word boxes), as are the italics of the entries' titles.

Two readings: the Archive's words, with their boxes, give the lines, the pages and the slant; Apple Vision's reading of
the page (proofreading/readings/vision/NNNN.txt), which reads words better, gives an entry's words where its line
lines up with one of the Archive's. The pages of each page of the index are checked between the two: where they
differ, or a number's slant is near the line between roman and italic, the line is listed in
proofreading/index-check.md to be read on the scan, and LINE_FIXES record what the scan shows.

The format, as in proofreading/index.md: `<!-- Page N -->` markers; an entry to a line, its pages after " . . . "; a sub-entry after
"- "; a page of Volume II in italics (*186-7*).
"""
import difflib
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLANT = ROOT / "proofreading" / "readings" / "slant"
VISION = ROOT / "proofreading" / "readings" / "vision"
OUT = ROOT / "proofreading" / "index-draft.md"
CHECK = ROOT / "proofreading" / "index-check.md"
PAGES = range(1757, 1766)
ITALIC = 1.0            # a word's slant score: roman about 0.86, italic about 1.2
DOUBT = (0.95, 1.06)    # near the line: read on the scan
REF = re.compile(r"^(?:\d{1,3}(?:-\d{1,3})?|[ivxlc]+(?:-[ivxlc]+)?)[,.]?$")

# What the scan shows, where the readings go wrong: (PDF page, the line as assembled) -> the line as printed
LINE_FIXES = {}


def words(p):
    out = []
    for row in (SLANT / f"{p:04d}.tsv").read_text(encoding="utf-8").splitlines():
        sc, x0, y0, x1, y1, w = row.split("\t")
        sc = float(sc) if sc != "-" else None
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        parts = w.split(",")
        if len(parts) > 1 and all(re.fullmatch(r"\d{1,3}(?:[-—–]\d{1,3})?|", q) for q in parts):
            # pages the reading ran together (390,400-1,473-4): one word each, sharing the box
            step = (x1 - x0) / len([q for q in parts if q]) if any(parts) else 0
            k = 0
            for q in parts:
                if q:
                    out.append((sc, int(x0 + k * step), y0, int(x0 + (k + 1) * step), y1, q + ","))
                    k += 1
            continue
        out.append((sc, x0, y0, x1, y1, w))
    return out


def lines(p):
    """The page's words grouped into printed lines by their height."""
    ws = sorted(words(p), key=lambda w: (w[2] + w[4]) / 2)
    out = []
    for w in ws:
        mid = (w[2] + w[4]) / 2
        if out and abs(mid - out[-1][0]) < 18:
            out[-1][1].append(w)
            out[-1][0] = (out[-1][0] * (len(out[-1][1]) - 1) + mid) / len(out[-1][1])
        else:
            out.append([mid, [w]])
    return [sorted(ws, key=lambda w: w[1]) for _, ws in out]


def is_leader(w):
    return re.fullmatch(r"[.•·,:;'‘’]+", w) is not None


def is_rule(w):
    return re.fullmatch(r"[—–\-_]{2,}", w) is not None


def roman_fix(w):
    return w.replace("I", "l").lower() if re.fullmatch(r"[IVXLClvxi]+(?:-[IVXLClvxi]+)?[,.]?", w) else w


def ref_token(w):
    return REF.match(roman_fix(w).replace("—", "-").replace("–", "-")) is not None


def assemble(p):
    """[sub, indent, words, refs, doubts] for each printed line of the page."""
    out = []
    left = None
    for ln in lines(p):
        if ln[0][2] < 330 or [w[5] for w in ln] == ["PAGE"]:     # the running head, and PAGE
            continue
        if left is None or ln[0][1] < left + 40:
            left = ln[0][1] if left is None or ln[0][1] < left + 40 else left
        k = len(ln)
        while k > 0 and (ref_token(ln[k - 1][5]) or is_leader(ln[k - 1][5])):
            k -= 1
        body, tail = ln[:k], [w for w in ln[k:] if not is_leader(w[5])]
        while body and re.fullmatch(r"[—–\-_•·.]+", body[0][5]):      # the rule a sub-entry begins with
            body = body[1:]
        indent = (body[0][1] if body else ln[0][1]) - left
        # a sub-entry's words begin after the rule (50 to 200 in); a turnover further in; a line of pages alone
        sub = bool(body) and 50 <= indent < 200
        if not body:
            indent = 999
        refs, doubts = [], []
        for sc, x0, y0, x1, y1, w in tail:
            w = roman_fix(w.rstrip(",.").replace("—", "-").replace("–", "-"))
            italic = sc is not None and sc > ITALIC
            if sc is not None and DOUBT[0] <= sc <= DOUBT[1]:
                doubts.append(w)
            refs.append(f"*{w}*" if italic else w)
        text = " ".join((f"*{w[5]}*" if w[0] and w[0] > ITALIC + 0.1 and len(w[5]) > 2 else w[5]) for w in body)
        text = re.sub(r"\* \*", " ", text)
        out.append([sub, indent, text, refs, doubts])
    return out


def vision_lines(p):
    out = []
    for l in (VISION / f"{p:04d}.txt").read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if l and not re.fullmatch(r"[\d\s,.\-–]+|[ivxlcI\s,.\-]+", l):
            out.append(l)
    return out


def vision_refs(p):
    t = (VISION / f"{p:04d}.txt").read_text(encoding="utf-8")
    t = re.sub(r"^\s*\d{3}\s*$", "", t, count=1, flags=re.M)        # the page's own number
    t = re.sub(rf"\b{p - 1032}\b", "", t, count=1)
    return Counter(re.findall(r"(?<![\w-])\d{1,3}(?:-\d{1,3})?(?![\w])", t))


def best_vision(text, vis):
    """Vision's line for an assembled line's words, if one lines up."""
    plain = re.sub(r"[*]", "", text)
    best, score = None, 0
    for v in vis:
        v2 = re.sub(r"[ .]*\.?$", "", v).strip()
        r = difflib.SequenceMatcher(None, plain.lower(), v2.lower()).ratio()
        if r > score:
            best, score = v2, r
    return best if score >= 0.75 else None


def main():
    out, check, entries = [], [], 0
    for p in PAGES:
        out.append(f"<!-- Page {p} -->")
        vis = vision_lines(p)
        ours = Counter()
        for sub, indent, text, refs, doubts in assemble(p):
            if text:
                v = best_vision(text, vis)
                if v:
                    tw, vw = text.split(), v.split()
                    if len(tw) == len(vw):          # the slant's italics on Vision's letters, word for word
                        text = " ".join(f"*{b}*" if a.startswith("*") and a.endswith("*") else b for a, b in zip(tw, vw))
                        text = re.sub(r"\* \*", " ", text)
                    elif "*" not in text:
                        text = v
            text = re.sub(r"^[—–\-•·\s]+|[\s.•·]+$", "", text)          # the rule, and leaders the readings kept
            text = re.sub(r"\s*[•·]\s*$", "", text)
            # pages the readings left among the words, where no leaders came between: the end of the words
            m = re.search(r"(?:\s+\*?(?:\d{1,3}(?:-\d{1,3})?|[ivxl]+-[ivxl]+)\*?,?)+$", text)
            if m and not re.search(r"\b(?:p|pp|No|Vol|case)\.?\s*\*?\d", text[max(0, m.start() - 6):m.start() + 4]):
                found = re.findall(r"\*?[\divxl-]+\*?", text[m.start():])
                if not refs:
                    refs = found
                elif [r.strip("*") for r in found] == [r.strip("*") for r in refs[:len(found)]]:
                    pass
                else:
                    refs = found + refs
                text = text[:m.start()].rstrip(" ,")
            for r in refs:
                ours[r.strip("*")] += 1
            line = (text + (" . . . " + ", ".join(refs) if refs else "")).strip()
            line = LINE_FIXES.get((p, line), line)
            if sub:
                out.append("- " + line)
                entries += 1
            elif indent >= 200 and out and not out[-1].startswith("<!--"):
                prev = out[-1]
                if text:
                    head, _, pages = prev.partition(" . . . ")
                    prev = head + " " + text + (" . . . " + pages if pages else "")
                if refs:
                    prev += (", " if " . . . " in prev else " . . . ") + ", ".join(refs)
                out[-1] = prev
            else:
                out.append(line)
                entries += 1
            if doubts:
                check.append(f"| {p} | {line} | slant near the line: {', '.join(doubts)} |")
        theirs = vision_refs(p)
        nums = Counter(x for x in ours.elements() if re.fullmatch(r"\d{1,3}(?:-\d{1,3})?", x))
        for x in sorted(nums - theirs):
            check.append(f"| {p} | {x} | the Archive reads it, Vision does not |")
        for x in sorted(theirs - nums):
            check.append(f"| {p} | {x} | Vision reads it, the Archive does not |")
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    CHECK.write_text("# Index lines to read on the scan\n\n| PDF | line | why |\n|---|---|---|\n" + "\n".join(check) + "\n",
                     encoding="utf-8")
    print(f"{entries} entries; {len(check)} lines to check")


if __name__ == "__main__":
    main()
