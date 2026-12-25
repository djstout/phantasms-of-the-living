#!/usr/bin/env python3
"""Find the book's italics from the slant of each word on the scan, and mark them in the text.

    python3 scripts/find_italics.py

read_slant.py scores every hOCR word on the scan by how much it leans. A word is italic when it scores HIGH, or LOW
next to an italic word; words the text has in capitals are not (small capitals lean a little). The hOCR's words are
aligned with the settled text of the page (scripts/text.py) so the flags fall on its words, and each run of italic
words becomes a phrase. The phrases are then found, in order, in the page as proofreading/text-notes.md has it, and set
between asterisks.

Writes proofreading/italics.md (| PDF | phrase | found | mark |): a proofreading list. Put `drop` in the last column
of a wrong row, or add a missed phrase with `keep`; a rerun remembers both. And writes proofreading/text-final.md, the
text with its italics: the source of the build.
"""
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import french  # noqa: E402
import quotes  # noqa: E402
import text as page_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SLANT = ROOT / "proofreading" / "readings" / "slant"
SOURCE = ROOT / "proofreading" / "text-notes.md"
LIST = ROOT / "proofreading" / "italics.md"
OUT = ROOT / "proofreading" / "text-final.md"

HIGH, LOW = 1.05, 1.0
LEANING = 1.25
LOW_CAPITAL = 0.93   # italic capitals (W, M, V) lean less: 0.94-1.01 beside italics, upright names 0.83-0.91
GREEK = re.compile(r"[α-ωΑ-Ωἀ-ῼ]")     # the Greek is upright: its letters lean as they are drawn
TOKEN = re.compile(r"[A-Za-zÀ-žĀ-ſḀ-ỿœæ0-9α-ωἀ-ῼ]+")


def norm(w):
    """For aligning the hOCR's words with the text's: lower case, without accents (ā, š, ū, ö)."""
    return "".join(c for c in unicodedata.normalize("NFKD", w.lower()) if not unicodedata.combining(c))


def slant(pdf):
    f = SLANT / f"{pdf:04d}.tsv"
    if not f.exists():
        return []
    out = []
    for row in f.read_text(encoding="utf-8").splitlines():
        sc, x0, y0, x1, y1, w = row.split("\t", 5)
        out.append((None if sc == "-" else float(sc), w))
    return out


def flags(words):
    """Italic flags on (score, token) pairs: high scorers, then fairly high neighbours."""
    n = len(words)
    # capitals are small capitals; "Cf" leans because the note's figure stands in its box; figures are never italic
    # (but a word in capitals that leans far is italic: A.S.P. read as one word, a note's figure read as X before XP.)
    caps = [(t.lstrip("0123456789").isupper() and len(t.lstrip("0123456789")) > 1 and (sc is None or sc < 1.2))
            or t == "Cf" or t.isdigit() or GREEK.search(t) is not None for sc, t in words]
    # a short word in A or W (A, As, We, Awe) leans by its diagonal strokes, and so does a lone a or we: they seed a
    # phrase only when they lean far more
    f = [sc is not None and sc >= (LEANING if t[:1] in "AW" and len(t) <= 3 or t in ("a", "we") else HIGH) and not caps[i]
         for i, (sc, t) in enumerate(words)]
    changed = True
    while changed:
        changed = False
        for i in range(n):
            sc = words[i][0]
            low = LOW_CAPITAL if words[i][1][:1].isupper() else LOW
            if f[i] or sc is None or sc < low or caps[i]:
                continue
            if (i and f[i - 1]) or (i + 1 < n and f[i + 1]):
                f[i] = changed = True
    return f


def page_phrases(pdf, text):
    """The italic phrases of a page, in order, as runs of the settled text's tokens."""
    sw = []
    for sc, w in slant(pdf):
        for t in TOKEN.findall(w):
            sw.append((sc, t))
    if not sw:
        return []
    fl = flags(sw)
    # the settled text's tokens, with the words broken at line ends joined
    joined = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    toks = [(m.group(), m.start(), m.end()) for m in TOKEN.finditer(joined)]
    a = [norm(t) for _, t in sw]
    b = [norm(t) for t, _, _ in toks]
    # a hyphenated word is one token in the text but two in the hOCR: let either half carry the flag
    tf = [False] * len(toks)
    sm = SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                tf[j1 + k] = fl[i1 + k]
        elif tag == "replace" and i2 - i1 == j2 - j1:       # misread words, one for one ("Hw" for "Hu")
            for k in range(i2 - i1):
                tf[j1 + k] = fl[i1 + k]
        elif tag == "replace":
            for j in range(j1, j2):
                tf[j] = any(fl[i1:i2]) and all(fl[i1:i2]) and len(b[j]) > 0 and any(
                    b[j].startswith(a[i]) or b[j].endswith(a[i]) for i in range(i1, i2))
    tf = [f and not GREEK.search(t) for f, (t, _, _) in zip(tf, toks)]
    phrases, run = [], []
    for (t, s, e), f in zip(toks, tf):
        if f and not (t.isupper() and len(t) > 1) and not re.fullmatch(r"[IVX]+\.?", t.strip()):   # V's strokes lean
            if run and re.search(r"[.;:!?—)(\"“”]|\n\n", joined[run[-1][2]:s]):   # an italic run stops at a sentence
                phrases.append(run)
                run = []
            run.append((t, s, e))
        elif run:
            phrases.append(run)
            run = []
    if run:
        phrases.append(run)
    # each phrase with the words beside it on the page, to place a short one (as, is, not) where the scan has it
    out = []
    for r in phrases:
        k0 = next(k for k, t in enumerate(toks) if t[1] == r[0][1])
        k1 = k0 + len(r) - 1
        # a note's figure stands against its first word in the settled text (1Note sur …): it is not part of the phrase
        out.append((re.sub(r"^\d+(?=[^\d\s])", "", re.sub(r"\s+", " ", joined[r[0][1]:r[-1][2]])),
                    toks[k0 - 1][0] if k0 else "", toks[k1 + 1][0] if k1 + 1 < len(toks) else ""))
    return out


def phrase_rx(phrase):
    # a word the hOCR reads whole may be hyphenated in the text (Table-Talk)
    parts = ["-?".join(re.escape(c) for c in p) if "-" not in p else re.escape(p) for p in phrase.split(" ")]
    return re.compile(r"(?<![\w*])" + r"(?:\s+|\s*\[\^\d+\]\s*)".join(parts) + r"(?![\w*])")


class _Span:
    """A match's group as a match: start(), end(), group()."""
    def __init__(self, m, g):
        self.m, self.g = m, g

    def start(self):
        return self.m.start(self.g)

    def end(self):
        return self.m.end(self.g)

    def group(self):
        return self.m.group(self.g)


def read_marks():
    marks = {}
    if LIST.exists():
        for row in LIST.read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in row.strip("|").split("|")]
            if len(c) == 4 and c[0].isdigit() and c[3] in ("drop", "keep"):
                marks[int(c[0]), c[1]] = c[3]
    return marks


# the journals' abbreviations, which the book sets wholly in italic; the slant often misses their first capitals
JOURNAL = re.compile(r"(?<![\w*])\*?(?:(?:Proc|Amer|Am|J|P|A)\*?\.\*? \*?)?S\*?\.\*? \*?P\*?\.\*?(?: \*?R\*?\.\*?)?(?!\w)")


def table_heads(text):
    """A table's headings are italic as set by hand (proofreading/hand.md): no phrase starred within them."""
    def cell(c):
        c = c.strip()
        return f"*{c.replace('*', '')}*" if c.startswith("*") else c.replace("*", "")
    return re.sub(r"(?m)^\{th\} (.*)$", lambda m: "{th} " + " | ".join(cell(c) for c in m.group(1).split("|")), text)


def journals(text):
    out = []
    for line in text.split("\n"):
        def whole(m):
            if "*" not in m.group() or line[:m.start()].count("*") % 2:     # all upright, or within a longer span
                return m.group()
            inner = m.group().replace("*", "")
            if m.group().count("*") % 2:            # a longer span opens here and runs on: it opens with the abbreviation
                return "*" + inner
            return "*" + inner + "*"
        out.append(JOURNAL.sub(whole, line))
    return "\n".join(out)


# pages whose text the layout moved (none here)
MOVED = {}


def pair_quotes(t):
    """In a paragraph whose marks alternate wrongly (was” mesmerised “once), take them as pairs in order and set
    each against its word: was “mesmerised” once."""
    out, opening = [], True
    k = 0
    while k < len(t):
        ch = t[k]
        if ch in "“”":
            if opening:
                if out and out[-1] != " " and out[-1] not in "(—[":
                    out.append(" ")
                out.append("“")
                if k + 1 < len(t) and t[k + 1] == " ":
                    k += 1
            else:
                while out and out[-1] == " ":
                    out.pop()
                out.append("”")
                if k + 1 < len(t) and t[k + 1].isalnum():
                    out.append(" ")
            opening = not opening
        else:
            out.append(ch)
        k += 1
    return "".join(out)


APOSTROPHE = re.compile(r"(?<=[A-Za-zÀ-ÿ])’(?=[A-Za-zÀ-ÿ])|(?<=s)’(?= [a-z])|(?<=\d)’|’(?=\d\d\b)|(?<=\.)’(?=s\b)")


def sitting(t):
    """How many single marks (apostrophes apart) sit as they should: an opening one after a space and before a word,
    a closing one after a word and before a space or a stop."""
    n = 0
    for m in re.finditer(r"[‘’]", t):
        i = m.start()
        if APOSTROPHE.match(t, i):
            continue
        before, after = t[i - 1:i] or " ", t[i + 1:i + 2] or " "
        if t[i] == "‘":
            n += before in " (—[“" and after not in " "
        else:
            n += before not in " " and (after in " ”)—;:,.!?" )
    return n


def pair_singles(t):
    """The single marks the same way (heard him call me by name,’ Maggie, ‘a slight pause): the marks that are not
    apostrophes (don’t, l’oncle, the parents’ house), when there is an even number of them out of order, are taken
    as pairs in order and set against their words."""
    spots = [m.start() for m in re.finditer(r"[‘’]", t) if not APOSTROPHE.match(t, m.start())]
    marks = "".join(t[i] for i in spots)
    if not spots or len(spots) % 2 or marks == "‘’" * (len(spots) // 2):
        return t
    out, opening, last = [], True, 0
    for i in spots:
        out.append(t[last:i])
        if opening:
            if out and out[-1].endswith(" ") and i + 1 < len(t) and t[i + 1] == " ":
                pass
            seg = "".join(out).rstrip(" ")
            out = [seg + (" " if seg and seg[-1] not in "(—[“" else "")]
            out.append("‘")
            last = i + 1
            while last < len(t) and t[last] == " ":
                last += 1
        else:
            seg = "".join(out).rstrip(" ")
            out = [seg, "’"]
            last = i + 1
            if last < len(t) and t[last].isalnum():
                out.append(" ")
        opening = not opening
    out.append(t[last:])
    return "".join(out)


def turn_quotes(text):
    """Quotation marks the reading turned the wrong way, with a space on the wrong side: ” On . . . 72. “"""
    lines = []
    for line in text.split("\n"):
        lead = re.match(r"(?:[>|+] |\{signature\} |\[\^\d+\]: )*", line).group(0)
        t = line[len(lead):]
        t = re.sub(r"^(\(\d{1,3}\))” ?(?=[\w‘*(])", r"\1 “", t)          # a case's number, then its opening quote
        t = re.sub(r"(^|(?<=[\s(\[—]))” ?(?=[\w‘*(])", "“", t)
        t = re.sub(r"(?<=[\w.,!?;:’*)—-]) ?“(?=\s|$|[,.;:)—])", "”", t)
        t = re.sub(r"(?<=[?!]) “(?=[a-z])", "” ", t)
        marks = re.sub(r"[^“”]", "", t)
        if len(marks) % 2 == 0 and marks != "“”" * (len(marks) // 2) and " | " not in t and "\u2028" not in t:
            t = pair_quotes(t)                   # not opening, closing, opening . . . : take them in order
        t = re.sub(r"(^|(?<=[“(\[—]))’ ?(?=[A-Z])", "‘", t)                  # an opening single read as closing
        t = re.sub(r"(?<=[.,!?;:]) ‘(?=”|$)", "’", t)                       # a closing single read as opening
        if " | " not in t and "\u2028" not in t:
            paired = pair_singles(t)
            if sitting(paired) > sitting(t):     # only where the marks sit better taken in pairs
                t = paired
        t = re.sub(r"”(?=\[[A-Z])", "” ", t)
        lines.append(lead + t)
    return "\n".join(lines)


def main():
    marks = read_marks()
    pages = page_text.load()
    src = SOURCE.read_text(encoding="utf-8")
    parts = re.split(r"(<!-- Page \d+ -->)", src)
    found_by = {int(re.search(r"\d+", parts[k]).group()): None for k in range(1, len(parts), 2)}
    for pdf in found_by:
        found_by[pdf] = page_phrases(pdf, pages.get(pdf, ""))
    for a, b in MOVED.items():
        found_by[b] = found_by[a] + found_by[b]
        found_by[a] = []
    rows, out, found_n, missed = [], [parts[0]], 0, 0
    for k in range(1, len(parts), 2):
        pdf = int(re.search(r"\d+", parts[k]).group())
        body = parts[k + 1]
        found = found_by[pdf]
        phrases = [ph for ph, _, _ in found]
        context = [(prev, nxt) for _, prev, nxt in found]
        phrases += [ph for (p, ph), m in marks.items() if p == pdf and m == "keep" and ph not in phrases]
        context += [("", "")] * (len(phrases) - len(context))
        pos = 0
        for ph, (prev, nxt) in zip(phrases, context):
            mark = marks.get((pdf, ph), "")
            if mark == "drop":
                rows.append((pdf, ph, "", "drop"))
                continue
            if "⟨" in ph:          # a keep with context: only the part in ⟨⟩ is italic
                before, inner, after = re.match(r"(.*)⟨(.*)⟩(.*)", ph).groups()
                hits = [h for h in re.finditer(re.escape(before) + "(" + re.escape(inner) + ")" + re.escape(after), body)]
                if len(hits) != 1:
                    rows.append((pdf, ph, f"{len(hits)} found", mark))
                    missed += 1
                    continue
                a, b = hits[0].span(1)
                body = body[:a] + "*" + body[a:b] + "*" + body[b:]
                found_n += 1
                rows.append((pdf, ph, "", mark))
                continue
            m = None
            if prev or nxt:         # first where the words beside it on the scan stand beside it here
                rx = re.compile((re.escape(prev) + r"\W{1,12}" if prev else "") + "(" + phrase_rx(ph).pattern + ")"
                                + (r"\W{1,12}" + re.escape(nxt) if nxt else ""))
                hits = [h for h in rx.finditer(body)]
                hits = [h for h in hits if h.start(1) >= pos] or hits
                if hits:
                    m = _Span(hits[0], 1)
            if not m:
                m = phrase_rx(ph).search(body, pos)
            if not m:
                m = phrase_rx(ph).search(body)
            if not m and out[-1].count("\n[^") and phrase_rx(ph).search(out[-1]):
                # in a note carried over from the page before: its end is joined to that page
                prev_body = out[-1]
                mm = list(phrase_rx(ph).finditer(prev_body))[-1]
                out[-1] = prev_body[:mm.start()] + "*" + mm.group() + "*" + prev_body[mm.end():]
                found_n += 1
                rows.append((pdf, ph, "", mark))
                continue
            if not m and len(ph.split()) >= 4:
                # a long phrase in a note carried over from a page before: its end is joined to that page's note
                # (a word of it may already stand in asterisks of its own)
                loose = re.compile(r"\*?" + r"\*?\s+\*?".join(re.escape(w) for w in ph.split(" ")) + r"\*?")
                for j in range(len(out) - 1, max(0, len(out) - 6), -2):
                    hits = list(loose.finditer(out[j]))
                    if len(hits) == 1:
                        mm = hits[0]
                        out[j] = out[j][:mm.start()] + "*" + mm.group().replace("*", "") + "*" + out[j][mm.end():]
                        break
                else:
                    hits = []
                if hits:
                    found_n += 1
                    rows.append((pdf, ph, "", mark))
                    continue
            if not m:
                rows.append((pdf, ph, "not found", mark))
                missed += 1
                continue
            body = body[:m.start()] + "*" + m.group() + "*" + body[m.end():]
            pos = m.end() + 2
            found_n += 1
            rows.append((pdf, ph, "", mark))
        out += [parts[k], body]
    text = "".join(out)
    text = re.sub(r"\* +\*", " ", text)              # two phrases side by side: one
    # an abbreviation in italic capitals, which the stop after each letter breaks into phrases: *A. S. P.*, *Proc. S. P. R.*
    text = re.sub(r"\*([A-Z][a-z]{0,6})\*\. (?=\*[A-Z])", r"*\1. *", text)
    while re.search(r"\. \*\*", text):
        text = re.sub(r"\. \*\*", ". ", text)
    text = re.sub(r"\*([^*\n]*?\b[A-Z][a-z]{0,6})\*\.(?=[,;:)])", r"*\1.*", text)
    text = re.sub(r"\*\. \*", ". ", text)       # two italic phrases a stop parts: one (the stop is italic too)
    text = table_heads(journals(text))
    text = re.sub(r"\*\*", "", text)
    # a lone capital initial: upright (W. H. Myers, Mrs. A. V. B.); its strokes lean, and it stands beside italics
    text = re.sub(r"(?<![\w*])\*([A-Z])\*(?=\.)", r"\1", text)
    text = re.sub(r"\b(\w{1,4})\*\. \*(?=[a-z])", r"\1. ", text)     # an abbreviation in italic: op. cit.
    # "a priori" and "a posteriori" are always italic but where they are quoted as words ('a priori'); the slant finds
    # the priori and misses the a
    text = re.sub(r"(?<![‘*\w])a \*(priori|posteriori)\*", r"*a \1*", text)
    text = re.sub(r"(?<![‘*\w])a (priori|posteriori)(?![’*\w])", r"*a \1*", text)
    # an italic phrase that opens a quotation closes after its closing quote: *The Analysis of ‘Tremendum’*
    text = re.sub(r"\*([^*\n]*‘[^’*\n]*)\*’", r"*\1’*", text)
    text = re.sub(r"\*(op\. cit|loc\. cit)\*\.", r"*\1.*", text)      # the stop of op. cit. is italic too
    # a point-instant: its point italic, its instant upright (aA, a₁A)
    text = re.sub(r"(?<![\w*])\*([a-z][₀-₉]?)([A-Z][₀-₉]?)\*(?![\w*])", r"*\1*\2", text)
    # an Appendix's number (714 A.) is set in bold: the slant takes its letter for the italic that follows it
    text = re.sub(r"(?m)^((?:> )?\d{3,4}) \*([A-H])\.\*? ?", lambda m: f"{m.group(1)} {m.group(2)}. " +
                  ("" if m.group(0).rstrip().endswith(".*") else "*"), text)
    text = re.sub(r"(?m)^((?:> )?\d{3,4} [A-H]\. )\*\*", r"\1", text)
    text = re.sub(r"(?m)^((?:> )?\d{3,4} [A-H]\. )\*From\* ", r"\1From ", text)     # "From" is roman: the slant again
    text = re.sub(r"(?m)^((?:> )?\d{3,4} [A-H]\. )\*From ", r"\1From *", text)
    text = text.replace("*From Proceedings S*.P.*R.*", "From *Proceedings* S.P.R.")
    text = text.replace("From *Phantasms of the* Living", "From *Phantasms of the Living*")
    # the journal's elided article splits the slant's reading of its title: set it whole, its month in roman
    def revue(m):
        whole = m.group(0)
        if whole.count("*") % 2:
            return whole
        return f"*Revue de l’Hypnotisme*{m.group('comma') or ''}{(' ' + m.group('month')) if m.group('month') else ''}"
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    text = re.sub(r"\*?Revue de\*? \*?(?:l\*?’\*?|C|r |/ ‘)\*?Hypnotism[est]\*?(?P<comma>,?)\*?"
                  rf"(?: \*?(?P<month>{months})\*?)?", revue, text)
    text = (text.replace("De *Jong, Revue de l’Hypnotisme*", "De Jong, *Revue de l’Hypnotisme*")
            .replace("*See Revue de l’Hypnotisme*", "See *Revue de l’Hypnotisme*")
            .replace("*Revue de l’Hypnotisme, e*.*g*.", "*Revue de l’Hypnotisme*, *e.g.*")
            .replace("*e*.*g*.", "*e.g.*").replace("*i*.*e*.", "*i.e.*"))
    text = turn_quotes(text)
    text, nsingles = quotes.singles(text)
    text, nfrench = french.accents(text)
    # a tag set by hand in a table that an italic phrase ran into (<*i*>i.*e*.</*i*>): the tag whole again, and no
    # slant italics inside italics set by hand
    text = re.sub(r"<(/?)\*(i|b|sup|sub)\*>", r"<\1\2>", text)
    text = re.sub(r"<i>[^<]*</i>", lambda m: m.group(0).replace("*", ""), text)
    text = text.replace("MITCHAM, SURREY, “10th", "MITCHAM, SURREY, 10th")    # a speck read as a mark
    text = text.replace("Hollandsch voor” to wit “?’", "Hollandsch voor “*to wit*”?’")   # nested quotes the pairing turns
    OUT.write_text(text, encoding="utf-8")
    LIST.write_text("# Italics found on the scan\n\nBy scripts/find_italics.py from the slant of each word. Mark a wrong "
                    "row `drop`, add a missed phrase as `keep`.\n\n| PDF | phrase | found | mark |\n|---|---|---|---|\n"
                    + "\n".join(f"| {p} | {ph} | {f} | {m} |" for p, ph, f, m in rows) + "\n", encoding="utf-8")
    print(f"{found_n} italic phrases set; {missed} not found in the text; {nsingles} quotation marks turned; "
          f"{nfrench} accents set in French passages")


if __name__ == "__main__":
    main()
