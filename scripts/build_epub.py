#!/usr/bin/env python3
"""Build the Anamnesis Edition EPUB of *Phantasms of the Living* (Edmund Gurney, Frederic W. H. Myers and Frank
Podmore; London: Rooms of the Society for Psychical Research; Trübner and Co., 1886, in two volumes).

    python3 scripts/build_epub.py      # writes build/Phantasms of the Living.epub

Sources, all made from free readings of the scans and settled on the scans themselves (docs/plan.md):
  proofreading/text-final.md      the text of both volumes, page by page (scripts/layout.py, notes.py, find_italics.py);
                                  its markup is described in scripts/layout.py
  proofreading/index.md           the index, an entry to a line (scripts/index_build.py)
  proofreading/about.html         the note on the text
  artwork/figure-N.jpg            the drawings of the thought-transference experiments (scripts/figures.py)

Page numbers: the `<!-- Page N -->` markers are pages of the scan PDFs, Volume II's with 1000 added. A page is
labelled with its volume, as the book and its index cite it: i.185, ii.143; the preliminary pages i.xxxv. Volume I's
printed page is N - 88 (its roman page N - 4); Volume II's is N - 1034 to p. 316 and N - 1032 from the Supplement's
half-title (p. 319: no copy has a leaf for pp. 317-318), its roman page N - 1006. The Society's list of officers,
members and rules (Vol. I, pp. vii-x) is not part of the work and is left out.

The book's own system of reference is made live: each case (1) to (702) and each chapter's numbered sections (§ 1,
§ 2 ...) are anchors; a reference to a case ("case 25", "No. 194"), to a section ("§ 4", "Chap. V., § 3"), each Synopsis
entry and each row of the Table of Numbered Cases a link.
"""
import html
import re
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figures  # noqa: E402
import layout  # noqa: E402
import text as page_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / "proofreading" / "text-final.md"
INDEX_MD = ROOT / "proofreading" / "index.md"
ABOUT = ROOT / "proofreading" / "about.html"
COVER = ROOT / "artwork" / "cover.jpg"
CSS = Path(__file__).resolve().parent / "book.css"
TITLE = "Phantasms of the Living"
OUT = ROOT / "build" / f"{TITLE}.epub"
BOOK_ID = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "reader-edition/phantasms-of-the-living/1886"))

# The Anamnesis Edition: its number (raise it for each release) and who prepared it
EDITION, EDITION_YEAR, EDITOR = "1.0", "2026", "Daniel Stout II"
REPO = "https://github.com/djstout/phantasms-of-the-living"
SCANS = ["https://archive.org/details/phantasmsoflivin01gurn",
         "https://archive.org/details/phantasmsoflivin02gurniala"]

VOL1 = [*range(5, 11), *range(15, 662)]          # i.i to i.vi, i.xi to i.573 (vii-x: the Society's lists)
VOL2 = [*range(1007, 1351), *range(1351, 1766)]  # ii.i to ii.316, ii.319 to ii.733, the last page of the index
INDEX_PAGES = range(1756, 1766)                  # a blank (p. 724) and the index (pp. 725-733)
FIGURES = ROOT / "artwork"


def roman(n):
    out = ""
    for v, s in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out += s
            n -= v
    return out


def page_label(pdf):
    if pdf < 1000:
        return "i." + (roman(pdf - 4) if pdf < 89 else str(pdf - 88))
    if pdf < 1035:
        return "ii." + roman(pdf - 1006)
    return "ii." + str(pdf - 1034 if pdf < 1351 else pdf - 1032)


def page_order(label):
    vol, p = label.split(".")
    return (len(vol), 0 if not p.isdigit() else 1, int(p) if p.isdigit() else ROMAN_VALUE(p))


def ROMAN_VALUE(r):
    return next(n for n in range(1, 200) if roman(n) == r)


# Each figure's width as a share of the text's (the column is about 1,690 pixels of the scan)
COLUMN = 1690
FIGURE_WIDTH = {int(k): min(100, round(100 * (v[1][0][1][2] - v[1][0][1][0]) / COLUMN))
                for k, v in figures.FIGURES.items()}
PAIR = ("Two line drawings side by side: the original the agent looked at (left) and the percipient’s "
        "reproduction (right)")


def figure_alt(n, caption):
    if "(left) and Reproduction (right)" in caption or n >= 23:
        return PAIR + "; the caption below gives the experiment."
    if "Original Drawing" in caption:
        return "A line drawing: the original the agent looked at; the percipient’s reproduction follows."
    return "A line drawing: the percipient’s reproduction of the original above."


# ---------------------------------------------------------------------------------------------------------------
# Typesetting
# ---------------------------------------------------------------------------------------------------------------

PB_OPEN, PB_CLOSE = "\x03", "\x04"
NOTE_LINE = layout.NOTE_LINE
ANCHORS = {}          # "s223", "s223A", "syl223" -> the file it is in


def pb(label):
    return (f'<span class="pb" id="p{label}" epub:type="pagebreak" role="doc-pagebreak" '
            f'aria-label="Page {label}" title="Page {label}"></span>')


def small_caps(s):
    """Words the book sets in capitals as small capitals; a numeral (XI, LXX) and S.P.R. stay as they are."""
    def sc(m):
        w = m.group(0)
        if re.fullmatch(r"[IVXLC]+", w):
            return w
        return f'<span class="sc">{w[0] + w[1:].lower()}</span>'
    return re.sub(r"(?<![\w&;.])[A-ZÀ-Ý][A-ZÀ-Ý’]*[A-ZÀ-Ý](?![\w’.])", sc, s)


CHAPTER_FILE = {}    # "XIII" -> "ch13.xhtml"; the Supplement's "S.III" -> "supp03.xhtml"
NUMS = r"\d{1,3}(?:(?:, | and | or | to |-|–)\d{1,3}(?![\d·]))*"


def xrefs(s, here=""):
    """Link the book's references to its cases and its chapters' sections, where such a case or section exists:
    "case 25", "cases 25 and 30", "No. 194" (not a drawing's number in a chapter of drawings, nor odds, "51 to 1");
    "§ 4" in the chapter it stands in, "Chap. V., § 3" in the chapter named."""
    def link(key, text, file=None):
        f = ANCHORS.get(key) if file is None else (file if key in FILE_ANCHORS.get(file, ()) else None)
        if f is None:
            return text
        return f'<a class="xref" href="{"" if f == here else f}#{key}">{text}</a>'

    def cases(m):
        if re.match(r" ?(?:to 1|per cent)", s_[m.end():m.end() + 9]):
            return m.group(0)
        if m.group(1).startswith("No") and here in DRAWING_FILES:
            return m.group(0)
        return m.group(1) + re.sub(r"\d{1,3}", lambda k: link(f"case-{k.group(0)}", k.group(0)), m.group(2))

    def sections(m):
        chap, sign, nums = m.group("chap"), m.group("sign"), m.group("nums")
        file = CHAPTER_FILE.get(chap) if chap else here
        if file is None:
            return m.group(0)
        return (m.group("pre") or "") + sign + re.sub(r"\d{1,3}", lambda k: link(f"s{k.group(0)}", k.group(0), file), nums)

    s_ = s
    s = re.sub(r"(?<![\w.])((?:[Cc]ases?|Nos?\.) )(" + NUMS + r")(?![\d·])", cases, s)
    s = re.sub(r"(?P<pre>(?:[Cc]hap(?:ter|\.)) (?P<chap>[IVXL]+)\.?,? )?(?P<sign>§§? ?)(?P<nums>" + NUMS + ")",
               sections, s)
    return s


def typeset(s, refs=None, here=None):
    """Escape, then italics (*...*), capitals, the book's references, page markers and note references ([^n])."""
    if s.count("*") % 2:
        sys.exit(f"unbalanced italics: {s[:120]!r}")
    s = html.escape(s, quote=False)
    s = re.sub(r'&lt;(span lang="[\w-]+"|/span|i|/i)&gt;', r"<\1>", s)       # the few spans and italics set by hand
    s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", s)
    s = small_caps(s)
    if here is not None:
        s = xrefs(s, here)
    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    s = re.sub(PB_OPEN + r"([^" + PB_CLOSE + r"]+)" + PB_CLOSE, lambda m: pb(m.group(1)), s)
    s = re.sub(r"\[\^(\d+)\]", (lambda m: refs(int(m.group(1)))) if refs else (lambda m: ""), s)
    s = re.sub(CASE_OPEN + r"(\d+)" + CASE_CLOSE + CASE_PAIR + r"(\d+)" + CASE_CLOSE,
               r'<span class="case-no" id="case-\1">(\1 <span id="case-\2">and \2</span>)</span>', s)
    s = re.sub(CASE_OPEN + r"(\d+)" + CASE_CLOSE, r'<span class="case-no" id="case-\1">(\1)</span>', s)
    return s


def raw_html(s, refs, here):
    """A table set by hand: its markup kept, its page markers and note references set."""
    s = re.sub(PB_OPEN + r"([^" + PB_CLOSE + r"]+)" + PB_CLOSE, lambda m: pb(m.group(1)), s)
    s = re.sub(r"\*([^*<>]+)\*", r"<i>\1</i>", s)
    while True:                                # italics the slant found inside italics set by hand
        t = re.sub(r"<i>([^<]*)<i>([^<]*)</i>([^<]*)</i>", r"<i>\1\2\3</i>", s)
        if t == s:
            break
        s = t
    return re.sub(r"\[\^(\d+)\]", lambda m: refs(int(m.group(1))), s)


def unmarked(s):
    s = re.sub(CASE_OPEN + r"(\d+)" + CASE_CLOSE + CASE_PAIR + r"(\d+)" + CASE_CLOSE, r"(\1 and \2)", s)
    s = re.sub(CASE_OPEN + r"(\d+)" + CASE_CLOSE, r"(\1)", s)
    return re.sub(r"\[\^\d+\]|" + PB_OPEN + "[^" + PB_CLOSE + "]*" + PB_CLOSE, "", s)


def plain(s):
    return unmarked(s).replace("*", "")


# ---------------------------------------------------------------------------------------------------------------
# The text: sections and their blocks
# ---------------------------------------------------------------------------------------------------------------

class Section:
    def __init__(self, kind, first, number=None, title="", file="", volume=None):
        self.kind, self.first, self.number, self.title, self.file, self.volume = kind, first, number, title, file, volume
        self.marks = ""
        self.blocks = []          # [kind, text] or [kind, [lines]]
        self.seen = set()


ALL_NOTES = {}    # n: (text, page label)
USED = []
FILE_ANCHORS = {}     # file -> its anchors
DRAWING_FILES = {"ch02.xhtml", "additional.xhtml"}
FRONT = {("Preface", "I"): "preface.xhtml", ("Synopsis of Volume I", "I"): "synopsis1.xhtml",
         ("Introduction", "I"): "introduction.xhtml", ("Additions and Corrections", "I"): "corrections1.xhtml",
         ("Further Additions and Corrections", "II"): "further-corrections.xhtml",
         ("Synopsis of Volume II", "II"): "synopsis2.xhtml", ("Additions and Corrections", "II"): "corrections2.xhtml",
         ("Supplement", "II"): "supplement.xhtml"}
OTHER = {"Conclusion": "conclusion.xhtml",
         "Note, by Mr. Myers, on a Suggested Mode of Psychical Interaction": "myers-note.xhtml",
         "Supplement: Introduction": "supp-intro.xhtml",
         "Additional Chapter of Cases Received Too Late for Insertion in Their Proper Places": "additional.xhtml",
         "Table of Numbered Cases": "table.xhtml"}
ROMAN = [roman(n).upper() for n in range(1, 19)]


def synopsis_file(title):
    """The file a heading of the Synopsis stands for."""
    m = re.match(r"(Supplement, )?Chapter ([IVXL]+)", title)
    if m:
        return f"{'supp' if m.group(1) else 'ch'}{ROMAN.index(m.group(2)) + 1:02d}.xhtml"
    if title.startswith("Note (by Mr. Myers)"):
        return "myers-note.xhtml"
    if title == "Additions and Corrections":
        return "corrections1.xhtml"
    return OTHER.get(title) or {"Introduction": "introduction.xhtml"}.get(title) or \
        next((v for k, v in OTHER.items() if k.startswith(title[:30])), None)


def load_pages():
    t = TEXT.read_text(encoding="utf-8")
    pages = {int(n): [x for x in b.split("\n") if x.strip()]
             for n, b in re.findall(r"<!-- Page (\d+) -->\n(.*?)(?=<!-- Page |\Z)", t, re.S)}
    for p in [*VOL1, *VOL2]:
        if 9 <= p and p not in INDEX_PAGES:
            pages.setdefault(p, [])
    return pages


def sections_from_text(pages, words):
    secs = []
    sec = None
    pending = []
    volume = "I"

    def mark():
        nonlocal pending
        s = "".join(f"{PB_OPEN}{l}{PB_CLOSE}" for l in pending)
        pending = []
        return s

    def new(s):
        nonlocal sec
        sec = s
        sec.marks = mark()
        secs.append(sec)

    def add_lines(kind, line):
        if sec.blocks and sec.blocks[-1][0] == kind:
            sec.blocks[-1][1].append(mark() + line)
        else:
            sec.blocks.append([kind, [mark() + line]])

    for pdf in sorted(pages):
        if pdf in VOL1 and pdf < 9:
            continue                                 # the half-title and title page: the edition's own title page
        if pdf >= 1000 and volume == "I":
            volume = "II"
            pending.extend(page_label(p) for p in (1007, 1008))         # Volume II's title page and its verso
            new(Section("volume", pdf, "II", "Volume II", "volume2.xhtml", "II"))
        if pdf in (1007, 1008):
            continue
        pending.append(page_label(pdf))
        for line in pages[pdf]:
            if line.startswith("#"):
                line = line.replace("*", "")       # a heading is set in its own type, not the slant's italics
            m = re.match(r"# (.+)", line)
            if m:
                title = m.group(1)
                if title in ("Volume I", "Volume II"):
                    continue
                kind = "part" if title == "Supplement" else "front"
                new(Section(kind, pdf, None, title, FRONT[(title, volume)], volume))
                continue
            m = re.match(r"## (Supplement, )?Chapter ([IVXL]+): (.+)", line)
            if m:
                n = ROMAN.index(m.group(2)) + 1
                kind = "supp" if m.group(1) else "chapter"
                file = f"{'supp' if m.group(1) else 'ch'}{n:02d}.xhtml"
                CHAPTER_FILE[("S." if m.group(1) else "") + m.group(2)] = file
                new(Section(kind, pdf, m.group(2), m.group(3), file, volume))
                continue
            m = re.match(r"## (.+)", line)
            if m:
                new(Section("other", pdf, None, m.group(1), OTHER[m.group(1)], volume))
                continue
            m = re.match(r"### (.+)", line)
            if m:
                sec.blocks.append(["section", mark() + m.group(1)])
                continue
            m = re.match(r"\{figure (\d+)\}\s?(.*)", line)
            if m:
                sec.blocks.append(["figure", mark(), int(m.group(1)), m.group(2)])
                continue
            m = re.match(r"\[\^(\d+)\]: (.+)", line)
            if m:
                n = int(m.group(1))
                if n in ALL_NOTES:
                    sys.exit(f"note {n} twice")
                ALL_NOTES[n] = (m.group(2), page_label(pdf))
                continue
            if line == "{break}":
                sec.blocks.append(["break", mark()])
                continue
            m = re.match(r"\{(signature|epigraph)\} (.+)", line)
            if m:
                add_lines(m.group(1), m.group(2))
                continue
            m = re.match(r"\{center\} (.+)", line)
            if m:
                sec.blocks.append(["centre", mark() + m.group(1)])
                continue
            m = re.match(r"\{html\} (.+)", line)
            if m:
                sec.blocks.append(["html", mark() + m.group(1)])
                continue
            small = line.startswith("> ")
            if small:
                line = line[2:]
            if line.startswith("| ") or line == "|":
                add_lines("small-poem" if small else "poem", line[2:])
                continue
            if line.startswith("+ "):
                prev = next((b for b in reversed(sec.blocks) if b[0] in ("p", "small")), None)
                if prev is None or sec.blocks[-1] is not prev:
                    # a page's first line carries on what the page before ended with: a centred line, a verse
                    sec.blocks.append(["small" if small else "p", mark() + line[2:]])
                    continue
                rest = line[2:]
                joined = layout.join_lines(prev[1], rest, words)
                cut = len(joined) - len(rest)
                if joined.endswith(rest) and prev[1].endswith("-") and cut == len(prev[1]) - 1:
                    cut += re.match(r"[^\s]*", rest).end()
                prev[1] = joined[:cut] + mark() + joined[cut:]
                continue
            if re.match(r"[{#]", line) or re.match(r"\[\^\d", line):
                sys.exit(f"page {pdf}: markup not understood: {line[:60]!r}")
            prev = sec.blocks[-1] if sec.blocks else None
            if (prev and prev[0] in ("p", "small") and prev[0] != ("small" if small else "p")
                    and not re.search(r"[.?!:;”’)\]—*]$", prev[1].rstrip())
                    and not SECTION_NO.match(line)):
                # a sentence runs on where the reading took a line for the other size of type
                prev[1] = layout.join_lines(prev[1], mark() + line, words)
                continue
            sec.blocks.append(["small" if small else "p", mark() + line])
    if pending:
        sys.exit(f"page markers with nowhere to go: {pending}")
    return secs


SECTION_NO = re.compile(r"^((?:\x03[^\x04]*\x04)*)§ (\d{1,3})\. ")
CASE_OPEN, CASE_CLOSE, CASE_PAIR = "\x05", "\x06", "\x07"
CASE_FILES = ("chapter", "supp", "other")


class Parts:
    """A chapter whose Parts number their sections afresh (Chapter VIII: Part I, § 1-5; Part II, § 1 . . .): a
    section's id names its Part after the first (s3, then p2-s1)."""

    def __init__(self):
        self.last, self.part = {}, {}

    def key(self, scope, n):
        n = int(n)
        if n <= self.last.get(scope, 0):
            self.part[scope] = self.part.get(scope, 1) + 1
        self.last[scope] = n
        p = self.part.get(scope, 1)
        return f"s{n}" if p == 1 else f"p{p}-s{n}"


ANCHOR_PARTS, RENDER_PARTS = Parts(), Parts()


def anchor(key, file):
    ANCHORS.setdefault(key, file)
    FILE_ANCHORS.setdefault(file, set()).add(key)


def synopsis_targets(sec):
    """For each paragraph of a Synopsis, the file its heading stands for."""
    target, out = None, []
    for b in sec.blocks:
        if b[0] == "section":
            target = synopsis_file(plain(b[1]))
        out.append(target)
    return out


def mark_cases(secs):
    """Each case's number where the case begins, taken in order: a paragraph that opens with the next number or one
    a little beyond it (a case's numbered answers, (1), (2) . . ., come out of order and are passed over), or else the
    next number within a paragraph ("The remaining auditory specimen (266) is from . . ."). A case run on into the
    paragraph before it (". . . foundered.] (538) From Miss Ann Hunt") is set as a paragraph of its own."""
    last, found = 0, []
    for sec in secs:
        if sec.kind not in CASE_FILES or sec.file == "table.xhtml":
            continue
        k = 0
        while k < len(sec.blocks):
            b = sec.blocks[k]
            k += 1
            if b[0] not in ("p", "small"):
                continue
            m = re.match(r"((?:\x03[^\x04]*\x04)*(?:\+ )?)\((\d{1,3})(?: and (\d{1,3}))?\)(?=[ \[“‘]|$)", b[1])
            if m and last < int(m.group(2)) <= last + 6:
                n = int(m.group(2))
                if m.group(3):                       # two cases told as one: (364 and 365)
                    p = int(m.group(3))
                    b[1] = m.group(1) + f"{CASE_OPEN}{n}{CASE_CLOSE}{CASE_PAIR}{p}{CASE_CLOSE}" + b[1][m.end():]
                    anchor(f"case-{p}", sec.file)
                    found.append(p)
                else:
                    b[1] = m.group(1) + f"{CASE_OPEN}{n}{CASE_CLOSE}" + b[1][m.end():]
                anchor(f"case-{n}", sec.file)
                found.append(n)
                last = max(n, int(m.group(3) or 0))
            n = last + 1
            at = b[1].find(f"({n})")
            if at > 0 and n > 6:
                rest = b[1][at + len(f"({n})"):]
                if re.match(r" (?:From|“)", rest) and re.search(r"[.\]”] $", b[1][:at]):
                    b[1] = b[1][:at].rstrip()
                    sec.blocks.insert(k, [b[0], f"({n})" + rest])        # taken as an opening on the next round
                    continue
                b[1] = b[1][:at] + f"{CASE_OPEN}{n}{CASE_CLOSE}" + rest
                anchor(f"case-{n}", sec.file)
                found.append(n)
                last = n
    lost = [n for n in range(1, 703) if n not in found and n != 209]     # "The number 209 has been accidentally
    if lost:                                                                # omitted" (the Table's note)
        sys.exit(f"cases with no opening found: {lost}")


def find_anchors(secs):
    """Each section's number where its text begins (§ 4.), each Synopsis entry, each case."""
    for s in secs:
        targets = synopsis_targets(s) if s.file.startswith("synopsis") else None
        for k, b in enumerate(s.blocks):
            if b[0] not in ("p", "small"):
                continue
            m = SECTION_NO.match(b[1])
            if not m:
                continue
            if targets:
                if targets[k]:
                    key = ANCHOR_PARTS.key(("syn", targets[k]), m.group(2))
                    anchor(f"syn-{Path(targets[k]).stem}-{key}", s.file)
            elif s.kind in ("chapter", "supp", "other", "front"):
                FILE_ANCHORS.setdefault(s.file, set()).add(ANCHOR_PARTS.key(s.file, m.group(2)))
    mark_cases(secs)


# ---------------------------------------------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------------------------------------------

def page_doc(title, body):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
{body}
</body>
</html>
"""


def header(h, kicker=None, marks=""):
    out = '<div class="chapter-header">'
    if kicker:
        out += f'<p class="chapter-kicker">{marks}{kicker}</p>'
    out += f'<h1 class="chapter-title">{"" if kicker else marks}{h}</h1>'
    return out + '<p class="chapter-fleuron" aria-hidden="true">❦</p></div>'


class Notes:
    """A section's notes, numbered through it (the book numbers them afresh on each page), each with its page."""

    def __init__(self, here):
        self.notes, self.used, self.here = ALL_NOTES, [], here

    def ref(self, n):
        if n not in self.notes:
            sys.exit(f"reference {n} but no such note")
        if n in self.used:                       # the book marks one note at two places (notes.SAME_NOTE)
            k = self.used.index(n) + 1
            return (f'<a class="fn-ref" href="#fn-{k}" epub:type="noteref" role="doc-noteref">'
                    f'<sup>{k}</sup></a>')
        self.used.append(n)
        k = len(self.used)
        return (f'<a class="fn-ref" id="fnref-{k}" href="#fn-{k}" epub:type="noteref" role="doc-noteref">'
                f'<sup>{k}</sup></a>')

    def body(self, t):
        """A note's text; a new paragraph or a line of verse after each line separator."""
        out = []
        for k, p in enumerate(t.split(NOTE_LINE)):
            if p.startswith("| ") and len(p) < 72:
                out.append(f'<span class="note-line">{typeset(p[2:], self.ref, self.here)}</span>')
            elif k:
                out.append(f'<span class="note-prose">{typeset(p.removeprefix("| "), self.ref, self.here)}</span>')
            else:
                out.append(typeset(p, self.ref, self.here))
        return "".join(out)

    def html(self):
        if not self.used:
            return ""
        rows = []
        for k, n in enumerate(self.used, 1):
            t, label = self.notes[n]
            back = f'<a class="fn-back" href="#fnref-{k}" title="Back to the text">{k}</a> '
            rows.append(f'<aside class="footnote" epub:type="footnote" role="doc-footnote" id="fn-{k}"><p>'
                        f'{back}{self.body(t)} <span class="fn-page">(p. {label})</span></p></aside>')
        return ('<section class="footnotes" epub:type="footnotes" role="doc-endnotes">'
                '<h2 class="footnotes-heading">Notes</h2>' + "\n".join(rows) + "</section>")


def numbered(text, sec, refs, target=None):
    """A paragraph that opens a section (§ 4.): its number bold, an anchor, and a link to its entry in the Synopsis;
    a Synopsis entry's number links to its section."""
    m = SECTION_NO.match(text)
    if not m:
        return None, None
    n = m.group(2)
    if sec.file.startswith("synopsis"):
        if not target:
            return None, None
        sk = RENDER_PARTS.key(("syn", target), n)
        key, href = f"syn-{Path(target).stem}-{sk}", f"{target}#{sk}" if sk in FILE_ANCHORS.get(target, ()) else None
    else:
        key = RENDER_PARTS.key(sec.file, n)
        syn = f"syn-{sec.file[:-6]}-{key}"
        href = f"{ANCHORS[syn]}#{syn}" if syn in ANCHORS else None
        if key in sec.seen:
            return None, None
        sec.seen.add(key)
    num = f'<a class="secno-link" href="{href}">§ {n}.</a>' if href else f"§ {n}."
    return key, typeset(m.group(1), refs) + f'<b class="secno">{num}</b> ' + typeset(text[m.end():], refs, sec.file)


def page_link(vol, p):
    """A link to a printed page, settled when every page's file is known (see resolve_pages)."""
    return f'<a class="xref" href="@@page:{vol}.{p}@@">{p}</a>'


def synopsis_pages(body, vol):
    """A Synopsis entry's pages (. . . xxxv–xxxvi, . . . 8–10): the first of each range linked."""
    return re.sub(r"(\. \. \. )([0-9]+|[ivxlc]+)(?=[–-]|$|\s|<)", lambda m: m.group(1) + page_link(vol, m.group(2)), body)


def table_links(s, vol_default):
    """The Table of Numbered Cases: each case's number linked to the case, its page to the page."""
    def table(m):
        t = m.group(0)
        vol = "ii" if "Vol. II" in t else ("i" if "Vol. I" in t else vol_default)
        def row(r):
            n, p = r.group(2), r.group(4)
            num = f'<a class="xref" href="{ANCHORS["case-" + n]}#case-{n}">{n}</a>' if f"case-{n}" in ANCHORS else n
            return r.group(1) + num + r.group(3) + (page_link(vol, p) if p.isdigit() else p) + r.group(5)
        return re.sub(r'(<td class="caseno" id="table-case-(\d+)">)\d+(</td><td>)([^<]*)(</td>)', row, t)
    return re.sub(r"<table class=\"data cases\">.*?</table>", table, s, flags=re.S)


def body_html(sec, notes):
    out = []
    opening = True
    targets = synopsis_targets(sec) if sec.file.startswith("synopsis") else [None] * len(sec.blocks)
    vol = "i" if sec.volume == "I" else "ii"
    prev_kind = None
    for b, target in zip(sec.blocks, targets):
        kind = b[0]
        if kind == "section":
            out.append(f'<h2 class="section-heading">{typeset(b[1], notes.ref)}</h2>')
        elif kind in ("p", "small"):
            key, done = numbered(b[1], sec, notes.ref, target)
            cls = "small-print" if kind == "small" else ("first" if opening else "")
            if prev_kind == "centre" and re.match(r"(?:\x03[^\x04]*\x04)*[a-z]", b[1]):
                cls = (cls + " cont").strip()           # the sentence a display stood in goes on: no indent
            if key:
                if sec.file.startswith("synopsis"):
                    done = synopsis_pages(done, vol)
                out.append(f'<p id="{key}" class="{(cls + " numbered").strip()}">{done}</p>')
                opening = False
                continue
            body = typeset(b[1], notes.ref, sec.file)
            if sec.file.startswith("synopsis"):
                body = synopsis_pages(body, vol)
            out.append(f'<p class="{cls}">{body}</p>' if cls else f"<p>{body}</p>")
        elif kind == "centre":
            out.append(f'<p class="centre">{typeset(b[1], notes.ref, sec.file)}</p>')
        elif kind == "figure":
            n, cap = b[2], re.sub(r"</?i>", "*", b[3])
            capt = f'<p class="figure-caption">{typeset(cap, notes.ref)}</p>' if cap else ""
            out.append(f'<div class="figure line-drawing" id="figure-{n}">{typeset(b[1])}<p class="figure-img"><img '
                       f'src="images/figure-{n}.jpg" style="width: {FIGURE_WIDTH[n]}%" '
                       f'alt="{html.escape(figure_alt(n, cap))}"/></p>{capt}</div>')
            FIGS.add(n)
        elif kind == "html":
            out.append(f'<div class="table-wrap">{table_links(raw_html(b[1], notes.ref, sec.file), vol)}</div>')
        elif kind in ("poem", "small-poem"):
            lines = []
            for l in b[1]:
                if l == "" or l.endswith(PB_CLOSE) and not l.rstrip(PB_CLOSE).split(PB_CLOSE)[-1:]:
                    continue
                lines.append(f'<p class="line">{typeset(l, notes.ref, sec.file)}</p>')
            extra = " small-print" if kind == "small-poem" else ""
            out.append(f'<div class="poem{extra}">' + "".join(lines) + "</div>")
        elif kind == "epigraph":
            ls = []
            for l in b[1]:
                cls = "epigraph-attr" if re.match(r"(?:\x03[^\x04]*\x04)*—", l) else ""
                ls.append(f'<p class="{cls}">{typeset(l, notes.ref)}</p>' if cls else f"<p>{typeset(l, notes.ref)}</p>")
            out.append('<div class="epigraph">' + "".join(ls) + "</div>")
        elif kind == "break":
            out.append(f'<p class="scene-break">{typeset(b[1])}*   *   *</p>')
        elif kind == "signature":
            out.append('<div class="signature">' + "".join(f"<p>{typeset(l, notes.ref)}</p>" for l in b[1]) + "</div>")
        opening = kind in ("section", "break", "figure", "html", "epigraph")
        prev_kind = kind
    return out


FIGS = set()


def doc_title(sec):
    if sec.kind == "chapter":
        return f"Chapter {sec.number}: {plain(sec.title)}"
    if sec.kind == "supp":
        return f"Supplement, Chapter {sec.number}: {plain(sec.title)}"
    return plain(sec.title)


def section_doc(sec, secs):
    notes = Notes(sec.file)
    kicker = {"chapter": f"Volume {sec.volume} · Chapter {sec.number}",
              "supp": f"Supplement · Chapter {sec.number}"}.get(sec.kind)
    if sec.kind == "volume":
        body = [f'<p class="centre">{typeset(sec.marks)}By Edmund Gurney, Frederic W. H. Myers and Frank Podmore</p>',
                '<ul class="toc-list">' + "".join(
                    f'<li><a href="{s.file}">{toc_name(s)}</a></li>' for s in secs
                    if s.volume == "II" and s.kind != "volume") + "</ul>"]
        return page_doc("Volume II", header("Volume II") + "\n".join(body))
    title = sec.title
    if sec.kind == "other" and title.startswith("Supplement: "):
        kicker, title = "Supplement", title.removeprefix("Supplement: ")
    head = header(typeset(title, notes.ref), kicker, typeset(sec.marks))
    body = body_html(sec, notes)
    foot = notes.html()
    USED.extend(notes.used)
    return page_doc(doc_title(sec), head + "\n".join(body) + foot)


def toc_name(s):
    if s.kind in ("chapter", "supp"):
        return f"{s.number}. {typeset(unmarked(s.title))}"
    return html.escape(s.title)


def index_doc(page_file):
    """The index as printed, each page linked. The book prints the second volume's pages in italics: so here."""
    linked = 0
    rows, letters, letter = [], [], None
    marks = PB_OPEN + page_label(INDEX_PAGES[0]) + PB_CLOSE
    for line in INDEX_MD.read_text(encoding="utf-8").splitlines():
        m = re.match(r"<!-- Page (\d+) -->", line)
        if m:
            marks += PB_OPEN + page_label(int(m.group(1))) + PB_CLOSE
            continue
        if not line.strip():
            continue
        sub = 2 if line.startswith("-- ") else 1 if line.startswith("- ") else 0
        line = line[(0, 2, 3)[sub]:]
        words, _, pages = line.partition(" . . . ")
        body = typeset(words)
        c = re.sub(r"^[‘“’”\s*]+", "", words)[:1].upper()
        if not sub and c != letter:
            letter = c
            letters.append(c)
            rows.append(f'<h2 class="idx-letter" id="idx-{c}">{c}</h2>')
            body = re.sub(r"^((?:[‘“]|<i>)?)([^\s,]+)", r'\1<span class="sc">\2</span>', body, count=1)
        refs = []
        for ref in (pages.split(", ") if pages else []):
            vol = "ii" if ref.startswith("*") else "i"
            ref = ref.strip("*")
            first = ref.split("-")[0]
            shown = ref.replace("-", "–")
            label = f"{vol}.{first}"
            if label in page_file:
                linked += 1
                shown = f'<a class="idx-link" href="{page_file[label]}#p{label}">{shown}</a>'
            refs.append(f"<i>{shown}</i>" if vol == "ii" else shown)
        cls = ("idx-entry", "idx-entry idx-sub", "idx-entry idx-sub idx-subsub")[sub]
        tail = ("\u2002" + ", ".join(refs)) if refs else ""
        rows.append(f'<p class="{cls}">{typeset(marks)}{body}{tail}</p>')
        marks = ""
    out = [header("Index"),
           '<p class="readers-note first">The book’s index. As in the book, the pages of the second volume are in '
           'italics. Tap a page number to go to that page.</p>',
           '<p class="az-bar">' + " ".join(f'<a href="#idx-{c}">{c}</a>' for c in letters) + "</p>", *rows]
    return page_doc("Index", "\n".join(out)), linked


def anagram(doc):
    """The name guessed in Richet's experiment (i. 78), set as printed: the guessed letters spaced out, and above three
    of them the letters to put in their place (HNYES → HENRY, ROSAT → PRATT), each in its own column."""
    old = re.search(r'<p class="centre">R\s+<span class="sc">Pt</span></p>\s*'
                    r'<p class="centre"><span class="sc">Jon</span> <span class="sc">Hnyes</span> '
                    r'<span class="sc">Rosat</span></p>', doc)
    if not old:
        sys.exit("ch02.xhtml: the anagram of i. 78 not found")
    below = "JON HNYES ROSAT"
    above = {8: "R", 11: "P", 12: "T"}
    def row(letters):
        return "".join(f'<span class="ana-cell">{c if c.strip() else "\u00a0"}</span>' for c in letters)
    new = ('<div class="anagram" role="img" aria-label="JON HNYES ROSAT, with R above the S of HNYES, and P and T above '
           'the O and S of ROSAT">'
           f'<p class="ana-row" aria-hidden="true">{row(above.get(k, " ") for k in range(len(below)))}</p>'
           f'<p class="ana-row" aria-hidden="true">{row(below)}</p></div>')
    return doc[:old.start()] + new + doc[old.end():]


def title_page():
    marks = "".join(pb(page_label(p)) for p in range(5, 9))
    return page_doc(TITLE, f"""<div class="title-page" epub:type="titlepage">
  <p class="edition-tag">{marks}1886 · Anamnesis Edition</p>
  <h1 class="book-title">Phantasms of the Living</h1>
  <hr class="ornament-rule"/>
  <p class="book-by">By</p>
  <p class="book-author">Edmund Gurney, M.A.</p>
  <p class="book-author-sub">Late Fellow of Trinity College, Cambridge</p>
  <p class="book-author">Frederic W. H. Myers, M.A.</p>
  <p class="book-author-sub">Late Fellow of Trinity College, Cambridge</p>
  <p class="book-and">and</p>
  <p class="book-author">Frank Podmore, M.A.</p>
  <p class="colophon-small">In Two Volumes</p>
  <p class="colophon-small">London: Rooms of the Society for Psychical Research, 14, Dean’s Yard, S.W.
  · Trübner and Co., Ludgate Hill, E.C. · 1886</p>
  <p class="colophon-small">*<sub>*</sub>* In the later copies of this edition, a few mistakes which occurred in the
  earlier copies have been corrected, and some additions have been made. Of these, by far the most important is the
  record which appears on <a href="corrections1.xhtml">pp. lxxxi–iv</a> of this Volume.</p>
  <p class="colophon-small">Anamnesis Edition {EDITION} · Prepared by {EDITOR}</p>
</div>""")


def contents_page(secs, has_index):
    rows = []
    for vol in ("I", "II"):
        rows.append(f'<p class="toc-volume">Volume {vol}</p><ul class="toc-list">')
        for s in secs:
            if s.volume != vol or s.kind == "volume":
                continue
            pg = f' <span class="toc-pg">p. {page_label(s.first)}</span>'
            name = toc_name(s)
            if s.kind == "supp":
                name = "Supplement, Chapter " + name
            rows.append(f'<li><a href="{s.file}">{name}</a>{pg}</li>')
        if vol == "II" and has_index:
            rows.append('<li><a href="index.xhtml">Index</a> <span class="toc-pg">p. ii.725</span></li>')
        rows.append("</ul>")
    rows.append('<h2 class="toc-group">Anamnesis Edition</h2><ul class="toc-list">'
                '<li><a href="about.xhtml">About This Edition</a></li></ul>')
    return page_doc("Contents", header("Contents") + "\n".join(rows))


def nav_doc(secs, page_targets, has_index):
    toc = ['<li><a href="title.xhtml">Title Page</a></li>', '<li><a href="contents.xhtml">Contents</a></li>']
    for vol in ("I", "II"):
        items = "".join(f'<li><a href="{s.file}">{html.escape(plain(re.sub(r"<[^>]+>", "", doc_title(s))))}</a></li>'
                        for s in secs if s.volume == vol and s.kind != "volume")
        if vol == "II" and has_index:
            items += '<li><a href="index.xhtml">Index</a></li>'
        first = "preface.xhtml" if vol == "I" else "volume2.xhtml"
        toc.append(f'<li><a href="{first}">Volume {vol}</a><ol>{items}</ol></li>')
    toc.append('<li><a href="about.xhtml">About This Edition</a></li>')
    plist = "\n".join(f'<li><a href="{f}#p{l}">{l}</a></li>' for l, f in page_targets)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head><meta charset="UTF-8"/><title>Contents</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body>
<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>
{chr(10).join(toc)}
</ol></nav>
<nav epub:type="page-list" id="page-list" hidden="hidden"><h1>Pages</h1><ol>
{plist}
</ol></nav>
<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h1>Landmarks</h1><ol>
<li><a epub:type="titlepage" href="title.xhtml">Title Page</a></li>
<li><a epub:type="toc" href="contents.xhtml">Contents</a></li>
<li><a epub:type="bodymatter" href="ch01.xhtml">Chapter I</a></li>
{'<li><a epub:type="index" href="index.xhtml">Index</a></li>' if has_index else ""}
</ol></nav>
</body>
</html>
"""


def edition_credit():
    return (f'<h2 class="section-heading">This Edition</h2>'
            f'<p class="first">Anamnesis Edition {EDITION}, {EDITION_YEAR}. Prepared by {EDITOR}.</p>'
            f'<p>The latest version, the scans it was made from and the scripts that build it are at '
            f'<a href="{REPO}">{REPO.removeprefix("https://")}</a>, where you can also report a mistake.</p>')


def about_page():
    body = ABOUT.read_text(encoding="utf-8") if ABOUT.exists() else ""
    return page_doc("About This Edition", header("About This Edition") + body + edition_credit())


def opf(files, images):
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
             '<item id="css" href="style.css" media-type="text/css"/>']
    for f in files:
        items.append(f'<item id="x-{Path(f).stem}" href="{f}" media-type="application/xhtml+xml"/>')
    for img in images:
        props = ' properties="cover-image"' if img == "cover.jpg" else ""
        items.append(f'<item id="img-{Path(img).stem}" href="images/{img}" media-type="image/jpeg"{props}/>')
    spine = "\n".join(f'<itemref idref="x-{Path(f).stem}"/>' for f in files)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{BOOK_ID}</dc:identifier>
<dc:title>{TITLE}</dc:title>
<dc:creator id="author1">Edmund Gurney</dc:creator>
<dc:creator id="author2">Frederic W. H. Myers</dc:creator>
<dc:creator id="author3">Frank Podmore</dc:creator>
<dc:contributor id="editor">{EDITOR}</dc:contributor>
<meta refines="#editor" property="role" scheme="marc:relators">edt</meta>
<dc:language>en</dc:language>
<dc:date>1886</dc:date>
<dc:publisher>Anamnesis Edition</dc:publisher>
<dc:description>The Society for Psychical Research's first great work: some seven hundred numbered cases of apparitions, voices and impressions coinciding with a death or crisis at a distance, with the experiments in thought-transference, Gurney's argument for telepathy and his theory of chance-coincidence, Myers's Introduction and his Note on a Suggested Mode of Psychical Interaction, and the Supplement of further cases. The full first edition of 1886 in both volumes, not the abridgment of 1918. Rebuilt from scans, keeping the page numbers of both volumes, the drawings, the Table of Numbered Cases and the index, with the footnotes linked and every case, section and Synopsis entry cross-linked.</dc:description>
<dc:source>{SCANS[0]}</dc:source>
<dc:source>{SCANS[1]}</dc:source>
<meta property="dcterms:modified">{modified}</meta>
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">printPageNumbers</meta>
<meta property="schema:accessibilityFeature">alternativeText</meta>
<meta property="schema:accessibilityFeature">table</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Headings, linked notes and cross-references, the printed page numbers of both volumes, tables set as text, and a text description of each drawing.</meta>
<meta property="pageBreakSource">Phantasms of the Living, Society for Psychical Research and Trübner and Co., London, 1886, 2 vols.</meta>
</metadata>
<manifest>
{chr(10).join(items)}
</manifest>
<spine>
{spine}
</spine>
</package>
"""


def check_structure(secs):
    bad = []
    chs = [s.number for s in secs if s.kind == "chapter"]
    if chs != ROMAN:
        bad.append(f"chapters {chs}")
    if [s.number for s in secs if s.kind == "supp"] != ROMAN[:9]:
        bad.append("not the Supplement's Chapters I to IX")
    first = {s.number: page_label(s.first) for s in secs if s.kind == "chapter"}
    for n, p in {"I": "i.1", "II": "i.10", "VIII": "i.295", "XII": "i.519", "XIII": "ii.1", "XVIII": "ii.168"}.items():
        if first.get(n) != p:
            bad.append(f"Chapter {n} begins {first.get(n)}, the Synopsis says {p}")
    if bad:
        sys.exit("the text is not the book's structure:\n  " + "\n  ".join(bad))


def resolve_pages(doc, page_file):
    """The links to printed pages (page_link), now that every page's file is known."""
    index = {page_label(p) for p in INDEX_PAGES}
    doc = re.sub(r'<a class="xref" href="@@page:([^@]+)@@">([^<]*)</a>',
                 lambda m: m.group(2) if m.group(1) in index and m.group(1) not in page_file else m.group(0), doc)

    def one(m):
        label = m.group(1)
        return f"{page_file[label]}#p{label}" if label in page_file else "MISSING"
    return re.sub(r"@@page:([^@]+)@@", one, doc)


def with_dimensions(doc):
    def add(m):
        tag = m.group(0)
        src = re.search(r'src="images/([^"]+)"', tag)
        if " width=" in tag or not src:
            return tag
        name = src.group(1)
        with Image.open(COVER if name == "cover.jpg" else FIGURES / name) as im:
            w, h = im.size
        return tag.replace("<img ", f'<img width="{w}" height="{h}" ', 1)
    return re.sub(r"<img [^>]*>", add, doc)


def main():
    raw = page_text.load()
    words = layout.unbroken_words(raw)
    secs = sections_from_text(load_pages(), words)
    check_structure(secs)
    find_anchors(secs)
    has_index = INDEX_MD.exists()

    docs = {}
    if COVER.exists():
        with Image.open(COVER) as im:
            cw, ch = im.size
        docs["cover.xhtml"] = page_doc("Cover", f'<div class="cover"><img src="images/cover.jpg" alt="Cover" '
                                       f'width="{cw}" height="{ch}"/></div>')
    docs["title.xhtml"] = title_page()
    docs["contents.xhtml"] = contents_page(secs, has_index)
    for s in secs:
        docs[s.file] = section_doc(s, secs)
    docs["ch02.xhtml"] = anagram(docs["ch02.xhtml"])
    nnotes = len(USED)
    if sorted(USED) != sorted(ALL_NOTES):
        sys.exit(f"notes without a reference: {sorted(set(ALL_NOTES) - set(USED))}")
    page_file = {}
    for f, x in docs.items():
        for l in re.findall(r'<span class="pb" id="p([^"]+)"', x):
            page_file[l] = f
    if has_index:
        idx_marks = {page_label(p): "index.xhtml" for p in INDEX_PAGES}
        docs["index.xhtml"], nlinks = index_doc({**page_file, **idx_marks})
    else:
        nlinks = 0
    docs["about.xhtml"] = about_page()
    for f, x in docs.items():
        for l in re.findall(r'<span class="pb" id="p([^"]+)"', x):
            page_file[l] = f
    docs = {f: resolve_pages(d, page_file) for f, d in docs.items()}
    broken = sorted({f for f, d in docs.items() if 'href="MISSING"' in d})
    if broken:
        sys.exit(f"links to pages the book does not have, in {broken}")

    page_targets = []
    for f, x in docs.items():
        page_targets += [(l, f) for l in re.findall(r'<span class="pb" id="p([^"]+)"', x)]
    page_targets.sort(key=lambda t: page_order(t[0]))
    labels = [l for l, _ in page_targets]
    if len(set(labels)) != len(labels):
        sys.exit(f"page markers in the book twice: {sorted({l for l in labels if labels.count(l) > 1})}")
    expected = [page_label(p) for p in [*VOL1, *VOL2] if has_index or p not in INDEX_PAGES]
    lost = [l for l in expected if l not in set(labels)]
    if lost:
        sys.exit(f"pages with no marker: {lost}")
    extra = [l for l in labels if l not in set(expected)]
    if extra:
        sys.exit(f"page markers for no page: {extra}")
    xlinks = sum(x.count('class="xref"') for x in docs.values())

    files = list(docs)
    images = (["cover.jpg"] if COVER.exists() else []) + [f"figure-{n}.jpg" for n in sorted(FIGS)]
    if sorted(FIGS) != sorted(FIGURE_WIDTH):
        sys.exit(f"figures not in the text: {sorted(set(FIGURE_WIDTH) - FIGS)}")
    OUT.parent.mkdir(exist_ok=True)
    tmp = OUT.with_suffix(".tmp.epub")
    docs = {f: with_dimensions(d) for f, d in docs.items()}
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/package.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
""", compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/package.opf", opf(files, images), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav_doc(secs, page_targets, has_index), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS.read_text(encoding="utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for f, d in docs.items():
            z.writestr(f"OEBPS/{f}", d, compress_type=zipfile.ZIP_DEFLATED)
        for img in images:
            src = COVER if img == "cover.jpg" else FIGURES / img
            if not src.exists():
                sys.exit(f"no {src.relative_to(ROOT)}")
            z.write(src, f"OEBPS/images/{img}", compress_type=zipfile.ZIP_STORED)
    tmp.replace(OUT)
    ncases = sum(1 for k in ANCHORS if k.startswith("case-"))
    print(f"Built {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB): {len(secs)} sections, "
          f"{nnotes} notes, {len(page_targets)} page markers, {ncases} cases, {xlinks} cross-references, "
          f"{nlinks} index links")


if __name__ == "__main__":
    main()
