"""The reconciled text, page by page, with the corrections in scripts/proofreading.py applied.

    import text; pages = text.load()      # {PDF page: text, one printed line to a line}
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from proofreading import PROOFREADING, CORRECTIONS_1927, DATES_ON_PAGE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RECONCILED = ROOT / "proofreading" / "reconciled.md"


THOUSANDS = re.compile(r"(?<![\d.])(\d{1,3})((?:, \d{3})+)(?![\d-])")
READINGS = ROOT / "proofreading" / "readings"


def readings(p):
    """The page as Apple Vision and the Archive read it (the scan and the witnesses)."""
    out = []
    for d in sorted(READINGS.iterdir()):
        f = d / f"{p:04d}.txt"
        if d.name != "vision-boxes" and f.exists():
            out.append(f.read_text(encoding="utf-8"))
    return out
DECIMAL = re.compile(r"(?<![\d.])(\d{1,3})\. (\d{2})(?![\d,-])")


def numbers(t, p=None):
    """The readings set a space after the comma of a number in thousands (1, 132) and after the point of a decimal or
    a time (108. 42, 10. 30): the book sets none. A number is joined only where a reading of the page has it whole
    (1,132): the book's many lists of cases and pages (Nos. 30, 190, 198) are left as they are. A figure of one digit
    after a point is a note mark, left alone (the few such decimals are in proofreading.py)."""
    rs = readings(p) if p is not None and THOUSANDS.search(t) else []

    def join(m):
        whole = m.group(1) + m.group(2).replace(", ", ",")
        return whole if any(whole in r for r in rs) else m.group(0)
    t = THOUSANDS.sub(join, t)
    t = DECIMAL.sub(r"\1.\2", t)
    t = re.sub(r"\b(\d{1,3})\. (\d\d)\b(?=[,;])", r"\1.\2", t)        # a time or a decimal: 10. 30, 108. 42
    t = re.sub(r"(?<=\d) / (?=\d)", "/", t)                   # a date written 9/5/1865
    return re.sub(r"(?<=\d) ?: ?(?=\d)", " : ", t)          # a ratio, set 1 : 6 as the book sets it


CONTRACTION = re.compile(r"(?<=[A-Za-z.])’ (?=(?:s|t|ll|re|ve|d|m|clock)\b)")
ELISION = re.compile(r"\b([dlLDjJnNsScCmMtTO]|[Qq]u|aujourd|[Jj]usqu|[Ll]orsqu|[Pp]uisqu)’ (?=[A-Za-zÀ-ÿ])")
# the readings also take the apostrophe of a French elision for an opening quotation mark, often with a space before
ELISION_OPEN = re.compile(r"\b([dlLDjJnNcC]|[Qq]u) ?‘ ?(?=[A-Za-zÀ-ÿœŒæÆ])")
FRENCH = re.compile(r"\b(?:je|il|elle|nous|vous|est|une|les|des|qui|que|dans|avec|pour|pas|mais|était|avait)\b")
# m’, s’, t’ before a vowel (m’avait, s’endormir), and l’ read as 1’ (qui l’envahissait)
ELISION_VOWEL = re.compile(r"(?<![’‘])\b([mst]|1) ?[‘’] ?(?=[aeiouyhéèêàâîôû])")

# a possessive after an initial: the readings set A. ‘s, the book A.’s
INITIAL_S = re.compile(r"\b([A-Z][a-z]?\.) ?[‘’] ?s\b")


def apostrophes(t):
    """The readings set a space after an apostrophe: o’ clock, G.’ s, d’ Arc. The book sets none, after an English
    contraction or a French elision. A closing quotation mark keeps its space."""
    t = CLOCK.sub("o’clock", OER.sub("o’er", t))                    # o ‘clock, ơ ‘clock, ơ’ clock; ơ ‘er
    t = INITIAL_S.sub(r"\1’s", t)                                  # A. ‘s vision: A.’s
    t = ELISION_OPEN.sub(r"\1’", ELISION.sub(r"\1’", CONTRACTION.sub("’", t)))
    def elide(m):
        if m.group(1) == "1" and not FRENCH.search(t[max(0, m.start() - 80):m.end() + 80]):
            return m.group(0)                    # a note's figure in English (so carefully 1 asked)
        return ("l" if m.group(1) == "1" else m.group(1)) + "’"
    return ELISION_VOWEL.sub(elide, t)


OER = re.compile(r"ơ ?‘er\b")
CLOCK = re.compile(r"[oơ] ?[‘’] ?clock")


ROMAN = re.compile(r"\b[I1](?=[xvi]*[xv])([xvi]+)\b")


def roman(t):
    """The book's case numbers are small roman numerals (case lxxvii); the readings take the l for I or 1."""
    return ROMAN.sub(r"l\1", t)


# Cyrillic letters the readings put for their Latin look-alikes (S. Р., p. м.): the book prints no Cyrillic
CYRILLIC = str.maketrans("АВЕКМНОРСТХаеорсхумı", "ABEKMHOPCTXaeopcxymi")   # and the dotless ı the readings sometimes give


LOOKALIKE = str.maketrans("iIloOgz", "1110092")
ORDINAL = re.compile(r"(?<![\w’'])([0-9iIloOgz]*\d[0-9iIloOgz]*?)(ist|st|nd|rd|th|M|tA|tk|tt|fh|t/i)(?![\w’])")
FIGURE = re.compile(r"(?<![\w’'.])(?=[0-9iIlo]*\d)(?=[0-9iIlo]*[iIlo])[0-9iIlo]{2,}(?![\w’])")


def figures(t):
    """The book's old-style figures: the readings take 1 for i or I, 0 for o, and an italic th for M (i8M, 2oth,
    2ist). A word of figures and look-alikes with at least one real figure is a number; an ordinal takes the suffix
    its last figure calls for."""
    def ordinal(m):
        n, suffix = m.group(1).translate(LOOKALIKE), m.group(2)
        if suffix == "ist":
            n += "1"
        last = "th" if n[-2:-1] == "1" else {"1": "st", "2": "nd", "3": "rd"}.get(n[-1], "th")
        return n + last
    for old, new in DATES:
        t = re.sub(rf"(?<![\w’']){re.escape(old)}(?![\w’])", new, t)
    t = re.sub(r"\bi([QS])th\b", lambda m: "1" + {"Q": "9", "S": "8"}[m.group(1)] + "th", t)     # iQth, iSth
    t = re.sub(r"\b[iI1][S8]g([0-9oOiIlg])\b", lambda m: "189" + m.group(1).translate(LOOKALIKE), t)   # iSgo: 1890
    t = re.sub(rf"\b({MONTHS}) (?:nth|uth)\b", r"\1 11th", t)                   # September nth
    t = re.sub(rf"\b({MONTHS}) lo(?:th|M)\b", r"\1 10th", t)                    # November loM
    t = re.sub(r"\bthe lo(?:th|M)\b(?! to [a-z])", "the 10th", t)                # the loth inst. (not "loth to go")
    t = re.sub(r"\bthe nth\b", "the 11th", t)
    t = re.sub(r"\b(that|this) loth of\b", r"\1 10th of", t)
    t = re.sub(r"(?<=, )nth(?=\.—)", "11th", t)                                   # a diary's entry: 11th.—
    t = ORDINAL.sub(ordinal, t)
    # a date's italic ordinal read all in letters (May gth, April zoth, August roth): g is 9, z 2, r 1
    t = re.sub(rf"\b({MONTHS}) ([iIlozgr]{{1,2}})(st|nd|rd|th)\b",
               lambda m: f"{m.group(1)} {m.group(2).translate(str.maketrans('iIlozgr', '1110921'))}{m.group(3)}", t)
    t = FIGURE.sub(lambda m: m.group().translate(LOOKALIKE), t)
    t = re.sub(r"\bM[1lI]?[UIl1][Il1]?e\b(?= [“A-Z])", "Mlle", t)   # M1Ie, MUe: the book’s Mlle
    return re.sub(r"(?<=[a-z]{2})([1-4])(?=[ ),.;:]|$)", r" \1", t, flags=re.M)   # case1: a note mark


MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
# italic ordinals of the letters' dates that every reading took the same wrong way
DATES = [("2yd", "23rd"), ("3U /", "31st"), ("9rt", "9th"), ("2istt", "21st,"), ("2isft", "21st,"),
         ("22tut", "22nd"), ("18gI", "1891")]


TITLES = r"(?:Mr|Mrs|Dr|Rev|Mlle|Mme|M|St)"
TITLE_WORDS = r"(?:Herr|Lieutenant|Colonel|Captain|Miss|Lord|Lady|Professor|Madame|Mrs|Mr)"


def blanks(t):
    """The book's blank for a name or a place is a two-em rule (Mr. ——, L——, S——t’s). The readings give it as two
    hyphens, or as a one-em rule after an initial. It takes a space after a title or a word, and before a word,
    but none between it and the letters of a name it stands in (S——t, Herr ——n, P——ll)."""
    t = re.sub(r"-{4}", "—— ——", t)                               # Z.’s father, —— ——,
    t = re.sub(r"-{2,3}|———+", "——", t)
    t = re.sub(r"(?<=\b[A-Z])—(?=[ ,.;:?!)’”]|$)", "——", t, flags=re.M)
    t = re.sub(r"(?<=——)‘(?=s\b)", "’", t)                       # Mr. ——’s, not ——‘s
    t = re.sub(rf"\b({TITLES}\.|{TITLE_WORDS}) ?——", r"\1 ——", t)
    t = re.sub(r"\b([a-z]+)——", r"\1 ——", t)                    # of ——, at ——, a ——
    t = re.sub(r"——(?=[A-Z]——|I\b)", "—— ", t)                     # C—— C——, —— I did not
    t = re.sub(r",——", ", ——", t)
    t = re.sub(r"——(?=(?!ll\b|LL\b)[A-Za-z]{2,}|[\[“(‘\d])", "—— ", t)
    return t


CLOSED = ["S. P. R.", "e. g.", "i. e.", "A. M.", "P. M.", "M. D.", "U. S. A.", "U. S.", "N. Y.", "F. R. S.", "LL. D.",
          "D. D.", "Ph. D.", "Q. C.", "F. R. C. S.", "M. R. C. S.", "L. R. C. P.", "F. R. C. P.", "W. C.", "S. W.", "N. W.", "E. C."]


def abbreviations(t):
    """The book sets these abbreviations close (S.P.R., e.g., 11 P.M., M.D.); the readings space them. Initials of a
    name keep their spaces (F. W. H. Myers), and so does a degree that could be initials, save after a comma (, M.A.)."""
    for a in sorted(CLOSED, key=len, reverse=True):
        t = re.sub(r"(?<![A-Za-z])" + re.escape(a).replace(r"\ ", " ?"), a.replace(" ", ""), t)
    return re.sub(r"(?<=, )([MB])\. A\.", r"\1.A.", t)


WORD_FIXES = ROOT / "proofreading" / "word-fixes.tsv"


def word_fixes():
    """Words no reading got right, each checked on the scan: (misreading, word), wherever the misreading stands."""
    out = []
    for row in WORD_FIXES.read_text(encoding="utf-8").splitlines():
        if row.strip() and not row.startswith("#"):
            wrong, right = row.split("\t")
            out.append((re.compile(r"(?<![\w’])" + r"\s+".join(map(re.escape, wrong.split())) + r"(?![\w’])"), right))
    return out


SYNOPSIS = set(range(15, 38)) | set(range(1011, 1027))   # the analytical contents of the two volumes
PAGE_REF = re.compile(r"^(?P<body>.*?)[ .•«‘’:■~]*(?:^| )(?P<ref>(?:\d{1,3}|[lIxvi][lxvi]*)(?: ?[-–—~^] ?(?:\d{1,3}|[lxvi]+))?) *$", re.M)


def contents_line(t):
    """The contents' page references, set as the book sets them: after spaced leaders (which the readings give as any
    run of dots, bullets and stray marks, or drop), a range with an en dash, and a roman l that they take for I."""
    def one(m):
        if re.fullmatch(r"[a-zA-Z]", m.group("body").strip()):    # a gathering mark (b 2), not a reference
            return m.group(0)
        ref = re.sub(r" ?[-–—~^] ?", "–", m.group("ref"))
        ref = re.sub(r"^I", "l", ref)
        body = m.group("body").rstrip()
        return (body + " " if body else "") + ". . . " + ref
    return PAGE_REF.sub(one, t)

def load():
    pages = {int(n): x for n, x in re.findall(r"<!-- Page (\d+) -->\n\n(.*?)\n\n---\n",
                                               RECONCILED.read_text(encoding="utf-8"), re.S)}
    pages = {p: abbreviations(blanks(apostrophes(numbers(figures(x.translate(CYRILLIC)), p)))) for p, x in pages.items()}
    for p, old, new in PROOFREADING + CORRECTIONS_1927:
        n = pages.get(p, "").count(old)
        if n != 1:
            sys.exit(f"proofreading.py: page {p}: {old!r} found {n} times")
        if old.count("\n") != new.count("\n"):      # the lines' geometry and STRUCTURE go by their place on the page
            sys.exit(f"proofreading.py: page {p}: {old!r} changes the page's count of lines")
        pages[p] = pages[p].replace(old, new)
    missing = [f"page {p}: {old!r}" for p, old, new in DATES_ON_PAGE if old not in pages.get(p, "")]
    if missing:
        sys.exit("proofreading.py DATES_ON_PAGE, not found:\n  " + "\n  ".join(missing))
    for p, old, new in DATES_ON_PAGE:
        pages[p] = pages[p].replace(old, new)
    fixes = word_fixes()
    for p in pages:
        for rx, right in fixes:
            pages[p] = rx.sub(right, pages[p])
    for p in pages:
        # 10th, which the readings take for "loth": before a month, "day" or a closing mark, or after a month
        pages[p] = re.sub(rf"\bloth\b(?=,|\)| (?:{MONTHS}|day)\b)", "10th", pages[p])
        pages[p] = re.sub(rf"\b({MONTHS})([ \n])loth\b", r"\1\g<2>10th", pages[p])
        pages[p] = pages[p].replace("‘‘", "“")       # the book's opening double quote, which every reading split
        pages[p] = pages[p].replace("& c.", "&c.")    # the book sets &c. close
        pages[p] = re.sub(r"[“”] ?‹ ?", "“‘", pages[p])   # a double and a single opening mark, read as one sign
        pages[p] = re.sub(r"\bwilier\b", "willer", pages[p])   # the agent who wills (the readings' "wilier")
        # the æ of -æsthesia, -æsthetic, which the readings take for a, c or cc (anasthesia, telcesthesia)
        pages[p] = re.sub(r"\b(an|hyper|heter|pan|syn|tel|tcl|dys|par)(?:cce|ce|a|cc|c|œ)(sthe(?:si|ti))",
                          lambda m: m.group(1).replace("tcl", "tel") + "æ" + m.group(2), pages[p], flags=re.I)
        pages[p] = pages[p].replace("heteræsthesicc", "heteræsthesiæ")
        # a bullet left standing before a word is an opening single mark the readings could not make out
        if p not in SYNOPSIS:
            pages[p] = re.sub(r"(?<![^\s(—“])• ?(?=[\w*(])", "‘", pages[p])
        if p in SYNOPSIS:
            pages[p] = contents_line(pages[p])
        pages[p] = re.sub(r"\bde (?:r|[FT] ?)Hypno", "de l’Hypno", pages[p]).replace("rHypnotismt", "l’Hypnotisme")
    return pages
