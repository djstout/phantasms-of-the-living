#!/usr/bin/env python3
"""Quotation marks set on the wrong side of their space, turned as Apple Vision reads them (single, and double).

    import quotes; text, n = quotes.singles(text)      # find_italics.py, after turn_quotes

The vote takes the curly mark from readings that turn it the wrong way and set it beside the wrong word, so a quotation
within a letter comes out as  I said,’ We must not . . . that. ‘On  for  I said, ‘We must not . . . that.’ On, and a
plural possessive as  Mrs. Hobbs ‘narrative. Apple Vision's reading of the scan (proofreading/readings/vision/NNNN.txt)
sets a straight mark, but with the spaces where the book has them: a space before it and none after is an opening (as
is a bullet, which is how Vision reads one at times, and a mark spaced on both sides after a comma or colon, where
speech begins), none before and a space after a closing. So each single mark between two words with a space on one
side only is looked for in Vision's reading of its page (and the pages either side, for a paragraph carried over), between the
same two words, and turned to match where Vision reads it one way only. Where Vision does not have the two words, or
reads them both ways, the mark is left as it is.

Then, in each line, the marks are taken in pairs: see pair().

Writes proofreading/quotation-marks.md: every mark turned, for review.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VISION = ROOT / "proofreading" / "readings" / "vision"
LIST = ROOT / "proofreading" / "quotation-marks.md"
WORD = r"[\w’'*\-\[\]^]+"
_cache = {}


def vision(pdf):
    if pdf not in _cache:
        parts = [(VISION / f"{p:04d}.txt").read_text(encoding="utf-8")
                 for p in (pdf - 1, pdf, pdf + 1) if (VISION / f"{p:04d}.txt").exists()]
        s = re.sub(r"-\n(?=[a-z])", "", " ".join(parts))
        _cache[pdf] = re.sub(r"\s+", " ", s)
    return _cache[pdf]


def clean(w):
    return re.sub(r"\[\^\d+\]|[*\[\]^]", "", w)


def way(pdf, before, after):
    """open or close: how Vision sets the mark between the two words, if it sets it one way only."""
    b, a = clean(before), clean(after)[:12]
    if not b or not a:
        return None
    rx = re.compile(re.escape(b) + r"([^\w\s'‘’•]{0,3})( ?)(['‘’•])( ?)" + re.escape(a))
    votes = set()
    for m in rx.finditer(vision(pdf)):
        stops, before_, mark, after_ = m.groups()
        if mark == "•" or (before_ and not after_):     # Vision reads an opening single mark as a bullet at times
            votes.add("open")
        elif before_ and after_ and re.search(r"[,:]", stops):
            votes.add("open")                           # spaced both sides, after a comma or colon: speech begins
        elif after_ and not before_:
            votes.add("close")
    return votes.pop() if len(votes) == 1 else None


def fix_line(pdf, t, log):
    out, k = [], 0
    for m in re.finditer(r"(" + WORD + r")([.,;:!?—]*)(’ | ‘)(?=(" + WORD + r"))", t):
        if m.start(3) < k:
            continue
        mark = m.group(3)
        w = way(pdf, m.group(1), m.group(4))
        if w is None:
            continue
        new = " ‘" if w == "open" else "’ "
        if new != mark:
            if mark == "’ " and not m.group(2) and re.search(r"s$", clean(m.group(1))):
                continue                                  # a plural possessive Vision took for a quotation
            out.append(t[k:m.start(3)] + new)
            k = m.end(3)
            log.append((pdf, t[max(0, m.start(3) - 30):m.end(3) + 20], (t[max(0, m.start(3) - 30):m.start(3)] + new
                                                                       + t[m.end(3):m.end(3) + 20])))
    out.append(t[k:])
    return "".join(out)


LEAD = re.compile(r"(?:[>|+] |\{signature\} |\{center\} |\[\^\d+\]: )*")


def _events(t):
    """The line's single quotation marks, apostrophes left out: (index, kind). open: ‘ before a word; close: ’ after
    a word or a stop; spaced: ‘ with a word or stop, then a space, before it (an opening, or a closing set wrong)."""
    ev = []
    for m in re.finditer(r"[‘’]", t):
        i = m.start()
        prev, nxt = t[i - 1:i], t[i + 1:i + 2]
        if m.group() == "‘":
            if prev == " " and re.match(r"[\w*]", nxt or " ") and re.match(r"[\w.,;:!?—*]", t[i - 2:i - 1] or " "):
                ev.append((i, "spaced"))
            elif re.match(r"\S", nxt or " "):
                ev.append((i, "open"))
        elif re.match(r"\w", prev) and re.match(r"\w", nxt or " "):
            continue
        elif re.match(r"[\w.,;:!?—*]", prev or " "):
            ev.append((i, "close"))
    return ev


def pair(pdf, line, log):
    """Once Vision has settled what it can: in a quotation already open, a ‘ set after a full stop and a space, or
    after a stop and a space before a word in lower case, is the quotation's closing set on the wrong side
    (doing well. ‘When  →  doing well.’ When), unless the next mark closes the quotation itself."""
    lead = LEAD.match(line).group(0)
    t = line[len(lead):]
    # after a verb of saying, ,’ and a capital is always an opening: said,’ We  →  said, ‘We
    def speech(m):
        log.append((pdf, t[max(0, m.start() - 20):m.end() + 15], m.group(1) + ", ‘" + t[m.end():m.end() + 15]))
        return m.group(1) + ", ‘"
    t = re.sub(r"\b(said|says|say|saying|asked|asks|replied|replies|cried|exclaimed|answered|added|remarked|whispered|"
               r"continued|called|out|wrote|writes|thus):?,?’ (?=[A-Z])", speech, t)
    ev, open_, fix = _events(t), False, []
    for n, (i, kind) in enumerate(ev):
        if kind == "open":
            open_ = True
        elif kind == "close":
            open_ = False
        else:
            nxt = ev[n + 1][1] if n + 1 < len(ev) else None
            first = re.sub(r"^\*", "", t[i + 1:i + 3])[:1]
            if open_ and nxt != "close" and (t[i - 2] in ".?!;" or (first.islower() and t[i - 2] in ",;:")):
                fix.append(i)
                open_ = False
            else:
                open_ = True
    for i in reversed(fix):
        log.append((pdf, t[max(0, i - 30):i + 20], t[max(0, i - 30):i - 1] + "’ " + t[i + 1:i + 20]))
        t = t[:i - 1] + "’ " + t[i + 1:]
    return lead + t


def doubles_line(pdf, line, log):
    """The double marks set on the wrong side of their space (I said,” Come in, “but). Only where a verb of saying
    shows it: there ,” and a capital is an opening, and the line's marks are then taken in pairs, a “ after a stop
    and a space in a quotation open being its closing. (Elsewhere a double mark stays as read: every paragraph of a
    letter opens with one, and a signature run on in the line has its own, so the pairs cannot be told apart.)"""
    lead = LEAD.match(line).group(0)
    t = line[len(lead):]
    t2 = re.sub(r"\b(said|says|say|saying|asked|replied|cried|exclaimed|answered|added|remarked|whispered|continued|"
                r"called|out|wrote|writes|thus):?,?” (?=[A-Z])", lambda m: m.group(1) + ", “", t)
    if t2 == t:
        return line
    log.append((pdf, t[:60], "(double, after a verb of saying) " + t2[:60]))
    t = t2
    ev = []
    for m in re.finditer(r"[“”]", t):
        i = m.start()
        if m.group() == "“":
            spaced = t[i - 1:i] == " " and re.match(r"[\w.,;:!?—*]", t[i - 2:i - 1] or " ")
            ev.append((i, "spaced" if spaced and re.match(r"[\w*(\[]", t[i + 1:i + 2] or " ") else "open"))
        else:
            ev.append((i, "close"))
    open_, fix = False, []
    for n, (i, kind) in enumerate(ev):
        nxt = ev[n + 1][1] if n + 1 < len(ev) else None
        if kind == "open":
            open_ = True
        elif kind == "close":
            open_ = False
        else:
            first = re.sub(r"^\*", "", t[i + 1:i + 3])[:1]
            if open_ and nxt != "close" and (t[i - 2] in ".?!;" or (first.islower() and t[i - 2] in ",;:")):
                fix.append(i)
                open_ = False
            else:
                open_ = True
    for i in reversed(fix):                    # a note's mark keeps to its stop: dead.”[^714]
        t = t[:i - 1] + ("”" if t[i + 1:i + 3] == "[^" else "” ") + t[i + 1:]
    return lead + t


def singles(text):
    log, out, pdf = [], [], None
    for line in text.split("\n"):
        m = re.match(r"<!-- Page (\d+) -->", line)
        if m:
            pdf = int(m.group(1))
        elif pdf is not None and ("’ " in line or " ‘" in line):
            line = pair(pdf, fix_line(pdf, line, log), log)
        if pdf is not None and not m and ("” " in line or " “" in line):
            line = doubles_line(pdf, line, log)
        out.append(line)
    text = "\n".join(out)
    # a mark just before a note's mark closes: dead. “[^714] → dead.”[^714]
    for rx, close in ((r"([.?!,;]) “(?=\[\^\d)", "”"), (r"([.?!,;]) ‘(?=\[\^\d)", "’")):
        for m in re.finditer(rx, text):
            log.append((0, text[max(0, m.start() - 30):m.end() + 8], m.group(1) + close))
        text = re.sub(rx, lambda m, c=close: m.group(1) + c, text)
    out = text.split("\n")
    LIST.write_text("# Quotation marks turned\n\nBy scripts/quotes.py.\n\n"
                    "| PDF | as read | as set |\n|---|---|---|\n"
                    + "\n".join(f"| {p} | {a.replace('|', '/')} | {b.replace('|', '/')} |" for p, a, b in log) + "\n",
                    encoding="utf-8")
    return "\n".join(out), len(log)
