"""Draft of the index (PDF 1451–1457, Volume II) in reading order, column by column.

The Archive's hOCR now and then runs a line of the left column on into the right one, so its lines (and the vote's
text, which follows them) can interleave the columns. Here the hOCR's words are placed by their boxes: each page is
split at the gutter, the words of each column are grouped into lines by height, and the columns are read left then
right. Each word is then replaced by the vote's reading where the two line up (the vote corrects the Archive's
misreadings). Output: proofreading/index-draft.md, one printed line to a line, with page markers.
"""
import difflib
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconcile  # noqa: E402
import text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INDEX_PAGES = sorted(reconcile.INDEX)


def hocr_words(pdf):
    base = reconcile.volume(pdf)
    page = reconcile.HOCR[base].read_text(encoding="utf-8").split('<div class="ocr_page"')[1:][pdf - base - reconcile.LEAF_SHIFT[base]]
    out = []
    for m in re.finditer(r'class="ocrx_word"[^>]*title="bbox (\d+) (\d+) (\d+) (\d+)[^"]*"[^>]*>([^<]*)<', page):
        w = html.unescape(m.group(5)).strip()
        if w:
            out.append((tuple(int(x) for x in m.groups()[:4]), w))
    return out


def gutter(words):
    """The x between the columns: the widest band in the middle third that no word covers."""
    xs = [b for b, _ in words]
    lo, hi = min(b[0] for b in xs), max(b[2] for b in xs)
    best, at = 0, (lo + hi) // 2
    for x in range(lo + (hi - lo) // 3, hi - (hi - lo) // 3, 4):
        if not any(b[0] <= x <= b[2] for b in xs):
            run = 0
            while x + run < hi and not any(b[0] <= x + run <= b[2] for b in xs):
                run += 4
            if run > best:
                best, at = run, x + run // 2
    return at


def column_lines(words):
    lines = []
    for b, w in sorted(words, key=lambda t: ((t[0][1] + t[0][3]) / 2, t[0][0])):
        mid = (b[1] + b[3]) / 2
        if lines and abs(mid - lines[-1]["mid"]) < 0.5 * (b[3] - b[1]):
            lines[-1]["words"].append((b, w))
        else:
            lines.append({"mid": mid, "words": [(b, w)]})
    return [" ".join(w for _, w in sorted(l["words"], key=lambda t: t[0][0])) for l in lines]


def k(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def main():
    pages = text.load()
    out = []
    for pdf in INDEX_PAGES:
        words = hocr_words(pdf)
        g = gutter(words)
        cols = [[t for t in words if (t[0][0] + t[0][2]) / 2 < g], [t for t in words if (t[0][0] + t[0][2]) / 2 >= g]]
        lines = column_lines(cols[0]) + column_lines(cols[1])
        voted = pages[pdf].split()
        ia = [(i, w) for i, l in enumerate(lines) for w in l.split()]
        sm = difflib.SequenceMatcher(None, [k(w) for _, w in ia], [k(w) for w in voted], autojunk=False)
        new = [[] for _ in lines]
        for op, a1, a2, b1, b2 in sm.get_opcodes():
            if op == "equal" or (op == "replace" and a2 - a1 == b2 - b1):
                for a, b in zip(range(a1, a2), range(b1, b2)):
                    new[ia[a][0]].append(voted[b])
            elif op != "insert":
                for a in range(a1, a2):
                    new[ia[a][0]].append(ia[a][1])
        out.append(f"<!-- Page {pdf} -->\n")
        out += [" ".join(ws) for ws in new if ws]
        out.append("")
    (ROOT / "proofreading" / "index-draft.md").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
